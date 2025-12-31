"""
Twitter/X Data Scraper for One Piece Spoiler Detection
Collects tweets related to One Piece
"""

import tweepy
import pandas as pd
import json
from datetime import datetime, timedelta
import time
import re

# Twitter API Configuration
# Get credentials from: https://developer.twitter.com/
TWITTER_CONFIG = {
    'bearer_token': 'YOUR_BEARER_TOKEN',
    'api_key': 'YOUR_API_KEY',
    'api_secret': 'YOUR_API_SECRET',
    'access_token': 'YOUR_ACCESS_TOKEN',
    'access_secret': 'YOUR_ACCESS_SECRET'
}

# Search queries for One Piece content
# Note: newworldartur posts AFTER officials, so NOT a leaker
SEARCH_QUERIES = [
    '#OnePieceSpoilers',
    '#OnePieceLeaks',
    '#ワンピース',  # One Piece in Japanese
    'One Piece chapter leak',
    'One Piece hints',
    'One Piece raws',
    '@Mugiwara_23',     # Posts chapter hints (Monday) - LEAKER
    '@PewPiece',        # Known leaker - LEAKER
    '@WorstGenHQ',      # Known leaker - LEAKER
    'from:Mugiwara_23', # Get all tweets from this account
    'from:PewPiece',
    'from:WorstGenHQ',
]

# Leak schedule (for context, not used in scraping):
# Monday: Chapter hints (Mugiwara_23)
# Tuesday: Text leaks (full spoilers)
# Thursday: Raw scans leak
# Sunday: Official release

# Spoiler indicator keywords
SPOILER_KEYWORDS = [
    'spoiler', 'leak', 'leaked', 'raw', 'scans', 'raws',
    'chapter', 'upcoming', 'next chapter', 'spoilers',
    'hint', 'hints',  # Chapter hints are spoilers
    'text spoiler', 'full spoiler',
    '月曜日', '火曜日', '木曜日'  # Monday, Tuesday, Thursday in Japanese (leak days)
]

class TwitterScraper:
    def __init__(self, config):
        # Initialize Twitter API v2 client
        self.client = tweepy.Client(
            bearer_token=config['bearer_token'],
            consumer_key=config['api_key'],
            consumer_secret=config['api_secret'],
            access_token=config['access_token'],
            access_token_secret=config['access_secret'],
            wait_on_rate_limit=True
        )
        self.data = []
    
    def clean_text(self, text):
        """Clean and normalize tweet text"""
        if not text:
            return ""
        
        # Remove URLs
        text = re.sub(r'http\S+|www.\S+', '', text)
        
        # Keep hashtags but remove the # symbol for analysis
        # But preserve them in the text for context
        
        # Remove excessive whitespace
        text = ' '.join(text.split())
        
        return text
    
    def has_spoiler_indicator(self, text):
        """Check if tweet likely contains spoilers"""
        text_lower = text.lower()
        
        # Check for spoiler keywords
        for keyword in SPOILER_KEYWORDS:
            if keyword in text_lower:
                return True
        
        # Check for chapter numbers (likely spoilers)
        if re.search(r'chapter\s+\d{3,4}', text_lower):
            return True
        
        return False
    
    def search_tweets(self, query, max_results=100, days_back=7):
        """Search for tweets matching a query"""
        print(f"Searching for: {query}")
        
        # Calculate start time (X days back)
        start_time = datetime.utcnow() - timedelta(days=days_back)
        
        try:
            # Search recent tweets
            tweets = self.client.search_recent_tweets(
                query=query,
                max_results=max_results,
                tweet_fields=['created_at', 'public_metrics', 'author_id', 'lang'],
                expansions=['author_id'],
                start_time=start_time
            )
            
            if not tweets.data:
                print(f"No tweets found for query: {query}")
                return
            
            # Process tweets
            users = {user.id: user for user in tweets.includes.get('users', [])}
            
            for tweet in tweets.data:
                try:
                    author = users.get(tweet.author_id)
                    
                    tweet_data = {
                        'id': tweet.id,
                        'text': self.clean_text(tweet.text),
                        'author_id': tweet.author_id,
                        'author_username': author.username if author else 'unknown',
                        'created_at': tweet.created_at,
                        'likes': tweet.public_metrics['like_count'],
                        'retweets': tweet.public_metrics['retweet_count'],
                        'replies': tweet.public_metrics['reply_count'],
                        'lang': tweet.lang,
                        'query': query,
                        'full_text': tweet.text,
                        'suggested_label': 1 if self.has_spoiler_indicator(tweet.text) else 0
                    }
                    
                    self.data.append(tweet_data)
                
                except Exception as e:
                    print(f"Error processing tweet: {e}")
                    continue
            
            print(f"Collected {len(tweets.data)} tweets for query: {query}")
            time.sleep(2)  # Rate limiting
            
        except Exception as e:
            print(f"Error searching tweets for '{query}': {e}")
    
    def scrape_all(self, max_per_query=100, days_back=7):
        """Scrape tweets for all queries"""
        for query in SEARCH_QUERIES:
            self.search_tweets(query, max_results=max_per_query, days_back=days_back)
            time.sleep(2)
    
    def save_data(self, output_path='data/raw/twitter_data.csv'):
        """Save collected data to CSV"""
        if not self.data:
            print("No data to save!")
            return None
        
        df = pd.DataFrame(self.data)
        
        # Remove duplicates
        df = df.drop_duplicates(subset=['id'])
        
        # Filter to English and Japanese tweets primarily
        df = df[df['lang'].isin(['en', 'ja', 'und'])]
        
        df.to_csv(output_path, index=False)
        print(f"\nSaved {len(df)} unique tweets to {output_path}")
        
        # Print statistics
        print("\n=== Statistics ===")
        print(f"Total tweets: {len(df)}")
        print(f"Suggested spoilers: {df['suggested_label'].sum()}")
        print(f"Suggested non-spoilers: {len(df) - df['suggested_label'].sum()}")
        print(f"Languages: {df['lang'].value_counts().to_dict()}")
        
        return df

def main():
    """Main execution function"""
    print("=== One Piece Twitter Data Scraper ===\n")
    
    # Initialize scraper
    scraper = TwitterScraper(TWITTER_CONFIG)
    
    # Scrape data
    scraper.scrape_all(max_per_query=100, days_back=14)
    
    # Save results
    df = scraper.save_data()
    
    if df is not None:
        # Save a sample for manual labeling
        sample = df.sample(min(300, len(df)))
        sample[['full_text', 'suggested_label']].to_csv(
            'data/raw/twitter_labeling_sample.csv',
            index=False
        )
        print("\nCreated twitter_labeling_sample.csv for manual review")
    
    print("\n=== Next Steps ===")
    print("1. Review twitter_labeling_sample.csv")
    print("2. Manually verify and correct 'suggested_label' column")
    print("3. Combine with Reddit data")
    print("4. Run preprocess.py to prepare data for training")

if __name__ == "__main__":
    main()