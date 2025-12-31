"""
TensorFlow Model Training for Spoiler Detection
"""

import numpy as np
import json
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt

class SpoilerDetectionModel:
    def __init__(self, vocab_size, max_length):
        self.vocab_size = vocab_size
        self.max_length = max_length
        self.model = None
        self.history = None
    
    def build_dense_model(self, embedding_dim=128):
        """
        Build a simple Dense network model
        Fast inference, good baseline
        """
        model = keras.Sequential([
            # Embedding layer
            layers.Embedding(
                input_dim=self.vocab_size,
                output_dim=embedding_dim,
                input_length=self.max_length,
                name='embedding'
            ),
            
            # Global average pooling
            layers.GlobalAveragePooling1D(name='pooling'),
            
            # Dense layers with dropout
            layers.Dense(64, activation='relu', name='dense1'),
            layers.Dropout(0.5, name='dropout1'),
            
            layers.Dense(32, activation='relu', name='dense2'),
            layers.Dropout(0.3, name='dropout2'),
            
            # Output layer
            layers.Dense(1, activation='sigmoid', name='output')
        ])
        
        return model
    
    def build_cnn_model(self, embedding_dim=128):
        """
        Build a CNN model for text classification
        Better feature extraction
        """
        model = keras.Sequential([
            # Embedding layer
            layers.Embedding(
                input_dim=self.vocab_size,
                output_dim=embedding_dim,
                input_length=self.max_length,
                name='embedding'
            ),
            
            # 1D Convolution layers
            layers.Conv1D(128, 5, activation='relu', name='conv1'),
            layers.MaxPooling1D(2, name='pool1'),
            layers.Dropout(0.3, name='dropout1'),
            
            layers.Conv1D(64, 5, activation='relu', name='conv2'),
            layers.GlobalMaxPooling1D(name='global_pool'),
            
            # Dense layers
            layers.Dense(64, activation='relu', name='dense1'),
            layers.Dropout(0.5, name='dropout2'),
            
            # Output layer
            layers.Dense(1, activation='sigmoid', name='output')
        ])
        
        return model
    
    def build_lstm_model(self, embedding_dim=128):
        """
        Build an LSTM model
        Captures sequential patterns
        """
        model = keras.Sequential([
            # Embedding layer
            layers.Embedding(
                input_dim=self.vocab_size,
                output_dim=embedding_dim,
                input_length=self.max_length,
                name='embedding'
            ),
            
            # Bidirectional LSTM
            layers.Bidirectional(
                layers.LSTM(64, return_sequences=True),
                name='bilstm1'
            ),
            layers.Dropout(0.3, name='dropout1'),
            
            layers.Bidirectional(
                layers.LSTM(32),
                name='bilstm2'
            ),
            layers.Dropout(0.5, name='dropout2'),
            
            # Dense layer
            layers.Dense(32, activation='relu', name='dense'),
            
            # Output layer
            layers.Dense(1, activation='sigmoid', name='output')
        ])
        
        return model
    
    def train(self, X_train, y_train, X_val, y_val, 
              model_type='cnn', epochs=20, batch_size=32):
        """
        Train the model
        
        Args:
            model_type: 'dense', 'cnn', or 'lstm'
        """
        print(f"\n=== Building {model_type.upper()} Model ===")
        
        # Build model
        if model_type == 'dense':
            self.model = self.build_dense_model()
        elif model_type == 'cnn':
            self.model = self.build_cnn_model()
        elif model_type == 'lstm':
            self.model = self.build_lstm_model()
        else:
            raise ValueError(f"Unknown model type: {model_type}")
        
        # Compile model
        self.model.compile(
            optimizer='adam',
            loss='binary_crossentropy',
            metrics=[
                'accuracy',
                tf.keras.metrics.Precision(name='precision'),
                tf.keras.metrics.Recall(name='recall')
            ]
        )
        
        # Print model summary
        self.model.summary()
        
        # Callbacks
        callbacks = [
            keras.callbacks.EarlyStopping(
                monitor='val_loss',
                patience=3,
                restore_best_weights=True,
                verbose=1
            ),
            keras.callbacks.ReduceLROnPlateau(
                monitor='val_loss',
                factor=0.5,
                patience=2,
                verbose=1
            ),
            keras.callbacks.ModelCheckpoint(
                'models/best_model.h5',
                monitor='val_loss',
                save_best_only=True,
                verbose=1
            )
        ]
        
        # Train model
        print("\n=== Training Model ===")
        self.history = self.model.fit(
            X_train, y_train,
            validation_data=(X_val, y_val),
            epochs=epochs,
            batch_size=batch_size,
            callbacks=callbacks,
            verbose=1
        )
        
        print("\n=== Training Complete ===")
    
    def evaluate(self, X_test, y_test):
        """Evaluate model on test set"""
        print("\n=== Evaluating Model ===")
        
        # Get predictions
        y_pred_prob = self.model.predict(X_test)
        y_pred = (y_pred_prob > 0.5).astype(int).flatten()
        
        # Metrics
        test_loss, test_acc, test_prec, test_recall = self.model.evaluate(
            X_test, y_test, verbose=0
        )
        
        print(f"\nTest Results:")
        print(f"  Loss: {test_loss:.4f}")
        print(f"  Accuracy: {test_acc:.4f}")
        print(f"  Precision: {test_prec:.4f}")
        print(f"  Recall: {test_recall:.4f}")
        print(f"  F1 Score: {2 * (test_prec * test_recall) / (test_prec + test_recall):.4f}")
        
        # Classification report
        print("\nClassification Report:")
        print(classification_report(
            y_test, y_pred,
            target_names=['Not Spoiler', 'Spoiler']
        ))
        
        # Confusion matrix
        print("\nConfusion Matrix:")
        cm = confusion_matrix(y_test, y_pred)
        print(cm)
        print(f"TN: {cm[0,0]}, FP: {cm[0,1]}")
        print(f"FN: {cm[1,0]}, TP: {cm[1,1]}")
        
        return {
            'loss': test_loss,
            'accuracy': test_acc,
            'precision': test_prec,
            'recall': test_recall
        }
    
    def plot_training_history(self):
        """Plot training history"""
        if self.history is None:
            print("No training history available")
            return
        
        fig, axes = plt.subplots(2, 2, figsize=(12, 10))
        
        # Accuracy
        axes[0, 0].plot(self.history.history['accuracy'], label='Train')
        axes[0, 0].plot(self.history.history['val_accuracy'], label='Validation')
        axes[0, 0].set_title('Model Accuracy')
        axes[0, 0].set_xlabel('Epoch')
        axes[0, 0].set_ylabel('Accuracy')
        axes[0, 0].legend()
        axes[0, 0].grid(True)
        
        # Loss
        axes[0, 1].plot(self.history.history['loss'], label='Train')
        axes[0, 1].plot(self.history.history['val_loss'], label='Validation')
        axes[0, 1].set_title('Model Loss')
        axes[0, 1].set_xlabel('Epoch')
        axes[0, 1].set_ylabel('Loss')
        axes[0, 1].legend()
        axes[0, 1].grid(True)
        
        # Precision
        axes[1, 0].plot(self.history.history['precision'], label='Train')
        axes[1, 0].plot(self.history.history['val_precision'], label='Validation')
        axes[1, 0].set_title('Model Precision')
        axes[1, 0].set_xlabel('Epoch')
        axes[1, 0].set_ylabel('Precision')
        axes[1, 0].legend()
        axes[1, 0].grid(True)
        
        # Recall
        axes[1, 1].plot(self.history.history['recall'], label='Train')
        axes[1, 1].plot(self.history.history['val_recall'], label='Validation')
        axes[1, 1].set_title('Model Recall')
        axes[1, 1].set_xlabel('Epoch')
        axes[1, 1].set_ylabel('Recall')
        axes[1, 1].legend()
        axes[1, 1].grid(True)
        
        plt.tight_layout()
        plt.savefig('models/training_history.png')
        print("\nSaved training history plot to models/training_history.png")
    
    def save_model(self, path='models/saved_model'):
        """Save model in TensorFlow SavedModel format"""
        self.model.save(path)
        print(f"\nModel saved to {path}")
    
    def convert_to_tfjs(self, output_path='../extension/models'):
        """
        Convert model to TensorFlow.js format
        Run this command in terminal after training:
        
        tensorflowjs_converter \
            --input_format=tf_saved_model \
            --output_format=tfjs_graph_model \
            models/saved_model \
            ../extension/models/
        """
        print("\n=== Converting to TensorFlow.js ===")
        print("Run this command in your terminal:")
        print(f"\ntensorflowjs_converter \\")
        print(f"    --input_format=tf_saved_model \\")
        print(f"    --output_format=tfjs_graph_model \\")
        print(f"    models/saved_model \\")
        print(f"    {output_path}/")

def main():
    print("=== One Piece Spoiler Detection - Model Training ===\n")
    
    # Load configuration
    with open('data/processed/config.json', 'r') as f:
        config = json.load(f)
    
    vocab_size = config['vocab_size']
    max_length = config['max_length']
    
    print(f"Vocabulary size: {vocab_size}")
    print(f"Max sequence length: {max_length}")
    
    # Load preprocessed data
    print("\nLoading data...")
    X_train = np.load('data/processed/X_train.npy')
    X_test = np.load('data/processed/X_test.npy')
    y_train = np.load('data/processed/y_train.npy')
    y_test = np.load('data/processed/y_test.npy')
    
    print(f"Training samples: {len(X_train)}")
    print(f"Test samples: {len(X_test)}")
    
    # Create model
    model_trainer = SpoilerDetectionModel(vocab_size, max_length)
    
    # Train model (try different model types: 'dense', 'cnn', 'lstm')
    model_trainer.train(
        X_train, y_train,
        X_test, y_test,
        model_type='cnn',  # Change this to try different architectures
        epochs=20,
        batch_size=32
    )
    
    # Evaluate
    results = model_trainer.evaluate(X_test, y_test)
    
    # Plot training history
    model_trainer.plot_training_history()
    
    # Save model
    model_trainer.save_model()
    
    # Instructions for TensorFlow.js conversion
    model_trainer.convert_to_tfjs()
    
    print("\n=== Training Complete ===")
    print("\nNext steps:")
    print("1. Review training_history.png")
    print("2. If satisfied, run the tensorflowjs_converter command above")
    print("3. The converted model will be in ../extension/models/")
    print("4. Copy vocabulary.json and config.json to ../extension/models/")
    print("5. Start building the browser extension!")

if __name__ == "__main__":
    main()