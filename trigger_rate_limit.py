#!/usr/bin/env python3
"""Try to trigger rate limits"""

import requests
import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv('FIRECRAWL_API_KEY')

headers = {
    'Authorization': f'Bearer {api_key}',
    'Content-Type': 'application/json'
}

# Try to start many crawls quickly
print('Trying to trigger rate limits...')
for i in range(10):
    response = requests.post(
        'https://api.firecrawl.dev/v1/crawl',
        headers=headers,
        json={
            'url': f'https://example.com/test{i}',
            'limit': 50,
            'maxDepth': 3
        }
    )
    print(f'Request {i+1}: Status {response.status_code}')
    if response.status_code != 200:
        print(f'Response: {response.text[:200]}')
        break