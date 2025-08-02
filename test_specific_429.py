#!/usr/bin/env python3
"""Test specific sources that should trigger 429"""

import os
import requests
import time
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv('FIRECRAWL_API_KEY')

headers = {
    'Authorization': f'Bearer {api_key}',
    'Content-Type': 'application/json'
}

# Sources that typically have strict rate limits
strict_sources = [
    {'id': 'google_scholar', 'url': 'https://scholar.google.com/'},
    {'id': 'papers_with_code', 'url': 'https://paperswithcode.com/'},
    {'id': 'yandex_ai', 'url': 'https://yandex.com/company/blog/ai'},
    {'id': 'yandex_research', 'url': 'https://research.yandex.com/'},
    {'id': 'zapier', 'url': 'https://zapier.com/blog/ai-automation/'},
    {'id': 'zendesk_ai', 'url': 'https://www.zendesk.com/blog/ai-customer-service/'},
    {'id': 'zillow_ai', 'url': 'https://www.zillow.com/tech/ai-ml/'},
    {'id': 'ziprecruiter_ai', 'url': 'https://www.ziprecruiter.com/blog/ai-recruiting/'},
    {'id': 'zwift_ai', 'url': 'https://www.zwift.com/news/tag/ai'},
]

print("Testing sources known for strict rate limiting:")
print("="*80)

# Test with both scrape and crawl
for source in strict_sources:
    print(f"\n{source['id']}: {source['url']}")
    
    # Test 1: Scrape
    print("  Scrape: ", end='')
    try:
        response = requests.post(
            'https://api.firecrawl.dev/v1/scrape',
            headers=headers,
            json={'url': source['url'], 'formats': ['markdown']},
            timeout=20
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                metadata = data['data'].get('metadata', {})
                status = metadata.get('statusCode', 'N/A')
                print(f"Status {status}", end='')
                if status == 429:
                    print(" ❌ RATE LIMITED!")
                elif status == 200:
                    print(" ✅")
                else:
                    print(f" ⚠️")
            else:
                print(f"Error: {data.get('error')[:50]}")
        else:
            print(f"API {response.status_code}")
    except Exception as e:
        print(f"Exception: {str(e)[:50]}")
    
    # Test 2: Crawl (for some sources)
    if source['id'] in ['google_scholar', 'papers_with_code']:
        print("  Crawl: ", end='')
        try:
            response = requests.post(
                'https://api.firecrawl.dev/v1/crawl',
                headers=headers,
                json={'url': source['url'], 'limit': 3, 'maxDepth': 1},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    crawl_id = data.get('id')
                    print(f"Started {crawl_id[:8]}...")
                    
                    # Quick check after 5 seconds
                    time.sleep(5)
                    status_resp = requests.get(
                        f'https://api.firecrawl.dev/v1/crawl/{crawl_id}',
                        headers=headers
                    )
                    if status_resp.status_code == 200:
                        status_data = status_resp.json()
                        print(f"    Status: {status_data.get('status')}")
                else:
                    print(f"Failed: {data.get('error')[:50]}")
            else:
                print(f"API {response.status_code}")
        except Exception as e:
            print(f"Exception: {str(e)[:50]}")
    
    time.sleep(0.5)

print("\n" + "="*80)
print("CONCLUSION:")
print("If no 429 errors were found, the original issue was likely:")
print("1. Temporary rate limiting that has since been lifted")
print("2. Different crawl patterns triggering limits")
print("3. Time-based rate limits that reset")