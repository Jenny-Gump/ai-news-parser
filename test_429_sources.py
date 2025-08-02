#!/usr/bin/env python3
"""Test 429 rate-limited sources to understand the problem"""

import os
import requests
import asyncio
import time
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv('FIRECRAWL_API_KEY')

headers = {
    'Authorization': f'Bearer {api_key}',
    'Content-Type': 'application/json'
}

# Test various 429 sources
test_sources = [
    {'id': 'google_ai', 'url': 'https://blog.google/technology/ai/'},
    {'id': 'openai', 'url': 'https://openai.com/news/'},
    {'id': 'meta_ai', 'url': 'https://ai.meta.com/blog/'},
    {'id': 'google_cloud_ai', 'url': 'https://cloud.google.com/blog/products/ai-machine-learning'},
    {'id': 'hacker_news', 'url': 'https://news.ycombinator.com/'},
    {'id': 'google_scholar', 'url': 'https://scholar.google.com/'},
]

print("Testing 429 sources with different approaches:")
print("="*80)

async def test_crawl_endpoint():
    """Test with crawl endpoint (which reportedly gives 429)"""
    print("\n1. Testing with CRAWL endpoint:")
    print("-"*50)
    
    for source in test_sources[:3]:  # Test first 3
        print(f"\n{source['id']}: {source['url']}")
        
        # Start crawl
        response = requests.post(
            'https://api.firecrawl.dev/v1/crawl',
            headers=headers,
            json={
                'url': source['url'],
                'limit': 5,
                'maxDepth': 2
            }
        )
        
        print(f"  Start status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                crawl_id = data.get('id')
                print(f"  Crawl ID: {crawl_id}")
                
                # Wait a bit
                await asyncio.sleep(10)
                
                # Check status
                status_resp = requests.get(
                    f'https://api.firecrawl.dev/v1/crawl/{crawl_id}',
                    headers=headers
                )
                
                if status_resp.status_code == 200:
                    status_data = status_resp.json()
                    print(f"  Status: {status_data.get('status')}")
                    print(f"  Total: {status_data.get('total', 0)}")
                    
                    # Check if we got 429 in the crawl data
                    if status_data.get('data'):
                        for item in status_data['data'][:2]:  # Check first 2 items
                            metadata = item.get('metadata', {})
                            if metadata.get('statusCode') == 429:
                                print(f"  ⚠️  Got 429 in crawl data!")
                                print(f"     URL: {metadata.get('sourceURL')}")
            else:
                print(f"  Error: {data.get('error')}")
        else:
            print(f"  API Error: {response.status_code}")
            print(f"  Details: {response.text[:200]}")

def test_scrape_endpoint():
    """Test with scrape endpoint (which seems to work)"""
    print("\n\n2. Testing with SCRAPE endpoint:")
    print("-"*50)
    
    for source in test_sources[:3]:
        print(f"\n{source['id']}: {source['url']}")
        
        response = requests.post(
            'https://api.firecrawl.dev/v1/scrape',
            headers=headers,
            json={
                'url': source['url'],
                'formats': ['markdown']
            }
        )
        
        print(f"  Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                metadata = data['data'].get('metadata', {})
                print(f"  Page status: {metadata.get('statusCode')}")
                print(f"  Content length: {len(data['data'].get('markdown', ''))} chars")
            else:
                print(f"  Error: {data.get('error')}")

def test_batch_crawl():
    """Test multiple crawls at once"""
    print("\n\n3. Testing BATCH crawls (might trigger rate limits):")
    print("-"*50)
    
    # Start multiple crawls quickly
    crawl_ids = []
    for source in test_sources[:4]:  # 4 sources
        response = requests.post(
            'https://api.firecrawl.dev/v1/crawl',
            headers=headers,
            json={
                'url': source['url'],
                'limit': 10,
                'maxDepth': 2
            }
        )
        
        if response.status_code == 200 and response.json().get('success'):
            crawl_id = response.json().get('id')
            crawl_ids.append((source['id'], crawl_id))
            print(f"  Started: {source['id']} - {crawl_id}")
        else:
            print(f"  Failed to start: {source['id']}")
        
        time.sleep(0.5)  # Small delay between starts
    
    # Wait and check
    print("\n  Waiting 15 seconds...")
    time.sleep(15)
    
    print("\n  Checking results:")
    for source_id, crawl_id in crawl_ids:
        resp = requests.get(
            f'https://api.firecrawl.dev/v1/crawl/{crawl_id}',
            headers=headers
        )
        if resp.status_code == 200:
            data = resp.json()
            print(f"  {source_id}: status={data.get('status')}, total={data.get('total', 0)}")

if __name__ == "__main__":
    # Test scrape first
    test_scrape_endpoint()
    
    # Test crawl
    asyncio.run(test_crawl_endpoint())
    
    # Test batch
    test_batch_crawl()