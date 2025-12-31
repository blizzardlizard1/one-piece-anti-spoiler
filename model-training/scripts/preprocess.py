"""
Data Preprocessing for Spoiler Detection Model
Combines and prepares data for training
"""

import pandas as pd
import numpy as np
import re
import json
from sklearn.model_selection import train_test_split
from sklearn.utils import shuffle
import pickle

class DataPreprocessor:
    def __init__(self):
        self.vocab = {}
        self.vocab_size = 0
        self.max_length = 100  # Maximum sequence length
    
    def clean_text(self, text):
        """Advanced text cleaning"""
        if pd.isna(text) or text == '':
            return ""
        
        text = str(text).lower()
        
        # Remove URLs
        text = re.sub(r'http\S+|www.\S+', ' url ', text)
        
        # Remove user mentions but keep context
        text = re.sub(r'@\w+', ' mention ', text)
        
        # Handle hashtags - keep the word
        text = re.sub(r'#(\w+)', r'\1', text)
        
        # Remove special characters but keep some punctuation
        text = re.sub(r'[^a-z0-9\s!?.,]', ' ', text)
        
        # Remove numbers (chapter numbers are important but in different context)
        # Keep them for now as they might be features
        
        # Remove excessive whitespace
        text = ' '.join(text.split())
        
        return text
    
    def load_data(self, reddit_path='data/raw/reddit_data.csv', 
                  twitter_path='data/raw/twitter_data.csv'):
        """Load and combine data from multiple sources"""
        
        datasets = []
        
        # Load Reddit data
        try:
            reddit_df = pd.read_csv(reddit_path)
            reddit_df['source'] = 'reddit'
            reddit_df['text'] = reddit_df['full_text']
            datasets.append(reddit_df[['text', 'suggested_label', 'source']])
            print(f"Loaded {len(reddit_df)} Reddit entries")
        except FileNotFoundError:
            print("Reddit data not found, skipping...")
        
        # Load Twitter data
        try:
            twitter_df = pd.read_csv(twitter_path)
            twitter_df['source'] = 'twitter'
            twitter_df['text'] = twitter_df['full_text']
            datasets.append(twitter_df[['text', 'suggested_label', 'source']])
            print(f"Loaded {len(twitter_df)} Twitter entries")
        except FileNotFoundError:
            print("Twitter data not found, skipping...")
        
        if not datasets:
            raise ValueError("No data files found!")
        
        # Combine datasets
        df = pd.concat(datasets, ignore_index=True)
        
        # Remove duplicates
        df = df.drop_duplicates(subset=['text'])
        
        # Remove empty texts
        df = df[df['text'].notna() & (df['text'] != '')]
        
        print(f"\nCombined dataset: {len(df)} entries")
        return df
    
    def manual_label_review(self, df, sample_size=100):
        """Helper function to manually review and correct labels"""
        print("\n=== Manual Labeling Required ===")
        print("Please review the following samples and update labels in:")
        print("data/processed/manual_labels.csv")
        print("\nLabel as:")
        print("  1 = Spoiler (reveals plot points, chapter content, character fates)")
        print("  0 = Not a spoiler (theories, general discussion, reactions)")
        
        sample = df.sample(min(sample_size, len(df)))
        sample[['text', 'suggested_label']].to_csv(
            'data/processed/manual_labels.csv',
            index=False
        )
        
        print(f"\nSaved {len(sample)} samples for manual labeling")
        print("Update the 'suggested_label' column and save the file")
        input("\nPress Enter after completing manual labeling...")
        
        # Load corrected labels
        corrected = pd.read_csv('data/processed/manual_labels.csv')
        
        # Update original dataframe
        for idx, row in corrected.iterrows():
            mask = df['text'] == row['text']
            df.loc[mask, 'suggested_label'] = row['suggested_label']
        
        return df
    
    def build_vocabulary(self, texts, vocab_size=10000):
        """Build vocabulary from texts"""
        word_freq = {}
        
        for text in texts:
            words = text.split()
            for word in words:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        # Sort by frequency
        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        
        # Build vocabulary (reserve 0 for padding, 1 for unknown)
        self.vocab = {'<PAD>': 0, '<UNK>': 1}
        for idx, (word, freq) in enumerate(sorted_words[:vocab_size-2], start=2):
            self.vocab[word] = idx
        
        self.vocab_size = len(self.vocab)
        print(f"Built vocabulary with {self.vocab_size} words")
        
        # Save vocabulary
        with open('data/processed/vocabulary.json', 'w') as f:
            json.dump(self.vocab, f)
    
    def texts_to_sequences(self, texts):
        """Convert texts to sequences of integers"""
        sequences = []
        
        for text in texts:
            words = text.split()
            sequence = [self.vocab.get(word, 1) for word in words]  # 1 is <UNK>
            
            # Pad or truncate to max_length
            if len(sequence) < self.max_length:
                sequence = sequence + [0] * (self.max_length - len(sequence))
            else:
                sequence = sequence[:self.max_length]
            
            sequences.append(sequence)
        
        return np.array(sequences)
    
    def process(self, do_manual_review=False):
        """Complete preprocessing pipeline"""
        print("=== Starting Data Preprocessing ===\n")
        
        # Load data
        df = self.load_data()
        
        # Clean texts
        print("\nCleaning texts...")
        df['cleaned_text'] = df['text'].apply(self.clean_text)
        
        # Remove very short texts (likely not meaningful)
        df = df[df['cleaned_text'].str.split().str.len() >= 5]
        
        # Optional manual review
        if do_manual_review:
            df = self.manual_label_review(df)
        
        # Rename label column
        df['label'] = df['suggested_label']
        
        # Check class balance
        print("\n=== Class Distribution ===")
        print(df['label'].value_counts())
        spoiler_ratio = df['label'].sum() / len(df)
        print(f"Spoiler ratio: {spoiler_ratio:.2%}")
        
        # Balance classes if needed
        if spoiler_ratio < 0.3 or spoiler_ratio > 0.7:
            print("\nBalancing classes...")
            df = self.balance_classes(df)
            print("New distribution:")
            print(df['label'].value_counts())
        
        # Build vocabulary
        print("\nBuilding vocabulary...")
        self.build_vocabulary(df['cleaned_text'].tolist())
        
        # Convert to sequences
        print("Converting texts to sequences...")
        sequences = self.texts_to_sequences(df['cleaned_text'].tolist())
        labels = df['label'].values
        
        # Shuffle data
        sequences, labels = shuffle(sequences, labels, random_state=42)
        
        # Split into train/test
        X_train, X_test, y_train, y_test = train_test_split(
            sequences, labels, test_size=0.2, random_state=42, stratify=labels
        )
        
        print(f"\nTrain set: {len(X_train)} samples")
        print(f"Test set: {len(X_test)} samples")
        
        # Save processed data
        np.save('data/processed/X_train.npy', X_train)
        np.save('data/processed/X_test.npy', X_test)
        np.save('data/processed/y_train.npy', y_train)
        np.save('data/processed/y_test.npy', y_test)
        
        # Save preprocessing config
        config = {
            'vocab_size': self.vocab_size,
            'max_length': self.max_length
        }
        with open('data/processed/config.json', 'w') as f:
            json.dump(config, f)
        
        print("\n=== Preprocessing Complete ===")
        print("Saved files:")
        print("  - X_train.npy, X_test.npy")
        print("  - y_train.npy, y_test.npy")
        print("  - vocabulary.json")
        print("  - config.json")
        
        return X_train, X_test, y_train, y_test
    
    def balance_classes(self, df):
        """Balance classes by undersampling majority class"""
        spoilers = df[df['label'] == 1]
        non_spoilers = df[df['label'] == 0]
        
        min_count = min(len(spoilers), len(non_spoilers))
        
        spoilers_balanced = spoilers.sample(min_count, random_state=42)
        non_spoilers_balanced = non_spoilers.sample(min_count, random_state=42)
        
        balanced_df = pd.concat([spoilers_balanced, non_spoilers_balanced])
        balanced_df = shuffle(balanced_df, random_state=42)
        
        return balanced_df

def main():
    preprocessor = DataPreprocessor()
    
    # Process data (set do_manual_review=True if you want to manually review labels)
    X_train, X_test, y_train, y_test = preprocessor.process(do_manual_review=False)
    
    print("\n=== Next Step ===")
    print("Run train_model.py to train the spoiler detection model")

if __name__ == "__main__":
    main()