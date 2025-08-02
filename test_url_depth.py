#!/usr/bin/env python3
"""Test URL depth limits with Firecrawl API"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv('FIRECRAWL_API_KEY')

headers = {
    'Authorization': f'Bearer {api_key}',
    'Content-Type': 'application/json'
}

# Test different URLs
test_cases = [
    ('https://www.adidas-group.com/', 0),
    ('https://www.adidas-group.com/en/', 0),
    ('https://www.adidas-group.com/en/sustainability/', 0),
    ('https://blog.adobe.com/', 0),
    ('https://blog.adobe.com/en/', 0),
    ('https://blog.adobe.com/en/topics/', 0),
]

print("Testing URL depth limits with Firecrawl API\n")
print("=" * 80)

for url, max_depth in test_cases:
    response = requests.post(
        'https://api.firecrawl.dev/v1/crawl',
        headers=headers,
        json={
            'url': url,
            'limit': 1,
            'maxDepth': max_depth
        }
    )
    
    path_depth = len(url.rstrip('/').split('/')) - 3
    print(f'URL: {url}')
    print(f'  Path depth: {path_depth}, maxDepth: {max_depth}')
    print(f'  Status: {response.status_code}')
    if response.status_code != 200:
        error_data = response.json()
        print(f'  Error: {error_data.get("error")}')
        if 'details' in error_data:
            print(f'  Details: {error_data["details"]}')
    else:
        print(f'  Success: {response.json().get("success")}')
        print(f'  Crawl ID: {response.json().get("id")}')
    print()