"""
Reddit Data Scraper WITHOUT API
Uses PRAW in read-only mode (no authentication needed)
OR uses requests + BeautifulSoup as backup
"""

import pandas as pd
from datetime import datetime
import time
import re

# Try PRAW first (read-only mode doesn't need authentication)
try:
    import praw
    USE_PRAW = True
    print("Using PRAW in read-only mode (no API key needed)")
except ImportError:
    USE_PRAW = False
    print("PRAW not available, using requests instead")
    import requests
    from bs4 import BeautifulSoup

# Subreddits to scrape
SUBREDDITS = ['OnePiece', 'MemePiece', 'OnePieceSpoilers']

# Keywords that often indicate spoilers
SPOILER_INDICATORS = [
    'spoiler', 'leak', 'chapter', 'spoilers', 
    'leaked', 'raw', 'scans', 'upcoming', 'hint', 'hints'
]

class RedditScraperNoAPI:
    def __init__(self):
        self.data = []
        
        if USE_PRAW:
            # PRAW read-only mode - NO AUTHENTICATION NEEDED!
            self.reddit = praw.Reddit(
                client_id='dummy',  # Not needed for read-only
                client_secret='dummy',  # Not needed for read-only
                user_agent='Mozilla/5.0 (compatible; OnePieceScraper/1.0)'
            )
            self.reddit.read_only = True
    
    def clean_text(self, text):
        """Clean and normalize text"""
        if not text:
            return ""
        
        # Remove URLs
        text = re.sub(r'http\S+|www.\S+', '', text)
        
        # Remove excessive whitespace
        text = ' '.join(text.split())
        
        return text
    
    def has_spoiler_indicator(self, text, title, flair):
        """Check if post has spoiler indicators"""
        text_lower = (text + " " + title).lower()
        
        # Check for spoiler flair
        if flair and 'spoiler' in flair.lower():
            return True
        
        # Check for spoiler keywords
        for indicator in SPOILER_INDICATORS:
            if indicator in text_lower:
                return True
        
        return False
    
    def scrape_with_praw(self, subreddit_name, limit=500):
        """Scrape using PRAW (read-only, no auth needed)"""
        print(f"Scraping r/{subreddit_name} with PRAW...")
        
        try:
            subreddit = self.reddit.subreddit(subreddit_name)
            
            # Get hot posts
            for post in subreddit.hot(limit=limit//2):
                self.process_post(post, subreddit_name, 'hot')
            
            time.sleep(2)
            
            # Get new posts
            for post in subreddit.new(limit=limit//2):
                self.process_post(post, subreddit_name, 'new')
            
        except Exception as e:
            print(f"Error scraping r/{subreddit_name}: {e}")
    
    def process_post(self, post, subreddit_name, source_type):
        """Process a single Reddit post"""
        try:
            post_data = {
                'id': post.id,
                'subreddit': subreddit_name,
                'title': post.title,
                'text': self.clean_text(post.selftext),
                'author': str(post.author) if post.author else '[deleted]',
                'score': post.score,
                'num_comments': post.num_comments,
                'created_utc': datetime.fromtimestamp(post.created_utc),
                'flair': post.link_flair_text,
                'url': post.url,
                'is_spoiler_tagged': post.spoiler,
                'source_type': source_type,
                'content_type': 'post',
                'full_text': f"{post.title} {post.selftext}".strip(),
            }
            
            # Suggest label
            post_data['suggested_label'] = 1 if (
                self.has_spoiler_indicator(
                    post_data['text'], 
                    post_data['title'], 
                    post_data['flair']
                ) or post_data['is_spoiler_tagged']
            ) else 0
            
            self.data.append(post_data)
            
            # Get top comments
            try:
                post.comments.replace_more(limit=0)
                for comment in post.comments.list()[:5]:  # Top 5 comments
                    if hasattr(comment, 'body'):
                        comment_data = {
                            'id': comment.id,
                            'subreddit': subreddit_name,
                            'title': '',
                            'text': self.clean_text(comment.body),
                            'author': str(comment.author) if comment.author else '[deleted]',
                            'score': comment.score,
                            'num_comments': 0,
                            'created_utc': datetime.fromtimestamp(comment.created_utc),
                            'flair': None,
                            'url': f"https://reddit.com{comment.permalink}",
                            'is_spoiler_tagged': False,
                            'source_type': source_type,
                            'content_type': 'comment',
                            'full_text': comment.body,
                            'suggested_label': 1 if self.has_spoiler_indicator(
                                comment.body, '', None
                            ) else 0
                        }
                        self.data.append(comment_data)
            except:
                pass  # Skip comments if error
            
        except Exception as e:
            print(f"Error processing post: {e}")
    
    def scrape_with_requests(self, subreddit_name, limit=500):
        """Scrape using requests (backup method)"""
        print(f"Scraping r/{subreddit_name} with requests...")
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        # Reddit JSON endpoint (doesn't require auth!)
        url = f"https://www.reddit.com/r/{subreddit_name}/hot.json?limit=100"
        
        try:
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()
            
            for post in data['data']['children']:
                post_data = post['data']
                
                processed = {
                    'id': post_data.get('id', ''),
                    'subreddit': subreddit_name,
                    'title': post_data.get('title', ''),
                    'text': self.clean_text(post_data.get('selftext', '')),
                    'author': post_data.get('author', '[deleted]'),
                    'score': post_data.get('score', 0),
                    'num_comments': post_data.get('num_comments', 0),
                    'created_utc': datetime.fromtimestamp(post_data.get('created_utc', 0)),
                    'flair': post_data.get('link_flair_text'),
                    'url': post_data.get('url', ''),
                    'is_spoiler_tagged': post_data.get('spoiler', False),
                    'source_type': 'hot',
                    'content_type': 'post',
                    'full_text': f"{post_data.get('title', '')} {post_data.get('selftext', '')}".strip(),
                }
                
                processed['suggested_label'] = 1 if (
                    self.has_spoiler_indicator(
                        processed['text'],
                        processed['title'],
                        processed['flair']
                    ) or processed['is_spoiler_tagged']
                ) else 0
                
                self.data.append(processed)
            
            print(f"Collected {len(data['data']['children'])} posts")
            
        except Exception as e:
            print(f"Error with requests method: {e}")
    
    def scrape_all(self, limit_per_subreddit=500):
        """Scrape all configured subreddits"""
        for subreddit in SUBREDDITS:
            if USE_PRAW:
                self.scrape_with_praw(subreddit, limit=limit_per_subreddit)
            else:
                self.scrape_with_requests(subreddit, limit=limit_per_subreddit)
            
            time.sleep(2)  # Be respectful
    
    def save_data(self, output_path='data/raw/reddit_data.csv'):
        """Save collected data to CSV"""
        if not self.data:
            print("No data collected!")
            return None
        
        df = pd.DataFrame(self.data)
        
        # Remove duplicates
        df = df.drop_duplicates(subset=['id'])
        
        df.to_csv(output_path, index=False)
        print(f"Saved {len(df)} items to {output_path}")
        
        # Print statistics
        print("\n=== Statistics ===")
        print(f"Total items: {len(df)}")
        print(f"Posts: {len(df[df['content_type'] == 'post'])}")
        print(f"Comments: {len(df[df['content_type'] == 'comment'])}")
        print(f"Suggested spoilers: {df['suggested_label'].sum()}")
        print(f"Suggested non-spoilers: {len(df) - df['suggested_label'].sum()}")
        print(f"\nBy subreddit:")
        print(df['subreddit'].value_counts())
        
        return df

def main():
    """Main execution function"""
    print("=== One Piece Reddit Scraper (No API Auth Required!) ===\n")
    
    if USE_PRAW:
        print("✓ Using PRAW in read-only mode")
        print("✓ No API credentials needed!")
    else:
        print("✓ Using requests + Reddit's JSON API")
        print("✓ No authentication required!")
    
    print()
    
    # Initialize scraper
    scraper = RedditScraperNoAPI()
    
    # Scrape data
    scraper.scrape_all(limit_per_subreddit=500)
    
    # Save results
    df = scraper.save_data()
    
    if df is not None:
        # Save a sample for manual labeling
        sample = df.sample(min(500, len(df)))
        sample[['full_text', 'suggested_label']].to_csv(
            'data/raw/labeling_sample.csv', 
            index=False
        )
        print("\nCreated labeling_sample.csv for manual review")
    
    print("\n=== Next Steps ===")
    print("1. Review data/raw/labeling_sample.csv")
    print("2. Manually verify and correct 'suggested_label' column")
    print("3. Run preprocess.py to prepare data for training")

if __name__ == "__main__":
    main()