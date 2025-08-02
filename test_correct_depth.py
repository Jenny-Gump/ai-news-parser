#!/usr/bin/env python3
"""Test URL depth with correct maxDepth settings"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv('FIRECRAWL_API_KEY')

headers = {
    'Authorization': f'Bearer {api_key}',
    'Content-Type': 'application/json'
}

# Test problematic URLs with correct depth
test_cases = [
    # URL, expected path depth, correct maxDepth
    ('https://www.adidas-group.com/en/sustainability/managing-sustainability/general-approach/artificial-intelligence/', 6, 6),
    ('https://aws.amazon.com/blogs/machine-learning/category/artificial-intelligence/amazon-lex/', 6, 6),
    ('https://blog.adobe.com/en/topics/digital-marketing/ai', 4, 4),
]

print("Testing problematic URLs with correct maxDepth\n")
print("=" * 80)

for url, path_depth, max_depth in test_cases:
    response = requests.post(
        'https://api.firecrawl.dev/v1/crawl',
        headers=headers,
        json={
            'url': url,
            'limit': 1,
            'maxDepth': max_depth
        }
    )
    
    print(f'URL: {url}')
    print(f'  Path depth: {path_depth}, maxDepth: {max_depth}')
    print(f'  Status: {response.status_code}')
    if response.status_code != 200:
        error_data = response.json()
        print(f'  Error: {error_data}')
    else:
        print(f'  Success: {response.json().get("success")}')
        print(f'  Crawl ID: {response.json().get("id")}')
    print()