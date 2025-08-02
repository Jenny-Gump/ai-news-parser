#!/usr/bin/env python3
"""Test remaining 429 sources, focusing on big tech domains"""

import json
import os
import requests
import time
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()
api_key = os.getenv('FIRECRAWL_API_KEY')

headers = {
    'Authorization': f'Bearer {api_key}',
    'Content-Type': 'application/json'
}

# Load error analysis
with open('detailed_error_analysis.json', 'r') as f:
    error_data = json.load(f)

# Get sources 20-40 and specifically big tech domains
all_429_sources = error_data['errors_by_type']['429']

# Focus on specific domains that might have rate limiting
big_tech_sources = [s for s in all_429_sources if any(domain in s['url'] for domain in [
    'meta.com', 'microsoft.com', 'openai.com', 'nvidia.com', 
    'stability.ai', 'mistral.ai', 'anthropic.com'
])]

test_sources = all_429_sources[20:40] + big_tech_sources

# Remove duplicates
seen = set()
unique_sources = []
for s in test_sources:
    if s['source_id'] not in seen:
        seen.add(s['source_id'])
        unique_sources.append(s)

print(f"Testing {len(unique_sources)} sources including big tech domains")
print(f"Test started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("="*80)

results = {
    'success': 0,
    'failed_429': 0,
    'failed_404': 0,
    'failed_other': 0,
    'details': []
}

# Test each source
for i, source_info in enumerate(unique_sources):
    source_id = source_info['source_id']
    source_url = source_info['url']
    
    print(f"\n[{i+1}/{len(unique_sources)}] {source_id}: ", end='')
    
    try:
        # Try crawl endpoint for some to see if it triggers 429
        if 'meta.com' in source_url or 'openai.com' in source_url:
            # Test with crawl
            response = requests.post(
                'https://api.firecrawl.dev/v1/crawl',
                headers=headers,
                json={
                    'url': source_url,
                    'limit': 5,
                    'maxDepth': 2
                },
                timeout=15
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    crawl_id = data.get('id')
                    print(f"Crawl started: {crawl_id[:8]}...", end='')
                    
                    # Wait and check
                    time.sleep(10)
                    status_resp = requests.get(
                        f'https://api.firecrawl.dev/v1/crawl/{crawl_id}',
                        headers=headers
                    )
                    
                    if status_resp.status_code == 200:
                        status_data = status_resp.json()
                        print(f" Status: {status_data.get('status')}")
                        
                        # Check crawl data for 429s
                        if status_data.get('data'):
                            has_429 = False
                            for item in status_data['data']:
                                metadata = item.get('metadata', {})
                                if metadata.get('statusCode') == 429:
                                    has_429 = True
                                    break
                            
                            if has_429:
                                print(f"  ❌ Found 429 in crawl data!")
                                results['failed_429'] += 1
                            else:
                                print(f"  ✅ No 429 found")
                                results['success'] += 1
                else:
                    print(f"❌ Crawl start failed")
                    results['failed_other'] += 1
        else:
            # Regular scrape test
            response = requests.post(
                'https://api.firecrawl.dev/v1/scrape',
                headers=headers,
                json={
                    'url': source_url,
                    'formats': ['markdown'],
                    'onlyMainContent': True
                },
                timeout=15
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    metadata = data['data'].get('metadata', {})
                    page_status = metadata.get('statusCode', 0)
                    
                    if page_status == 429:
                        print("❌ 429")
                        results['failed_429'] += 1
                    elif page_status == 404:
                        print("⚠️  404")
                        results['failed_404'] += 1
                    elif page_status == 200:
                        print("✅ 200")
                        results['success'] += 1
                    else:
                        print(f"⚠️  {page_status}")
                        results['failed_other'] += 1
                    
                    results['details'].append({
                        'source_id': source_id,
                        'url': source_url,
                        'status': page_status,
                        'test_type': 'scrape'
                    })
                else:
                    print(f"❌ Error")
                    results['failed_other'] += 1
            else:
                print(f"❌ API {response.status_code}")
                results['failed_other'] += 1
    
    except Exception as e:
        print(f"❌ Exception: {str(e)[:30]}")
        results['failed_other'] += 1
    
    time.sleep(0.5)

# Print summary
print("\n" + "="*80)
print("SUMMARY:")
print(f"  ✅ Success (200): {results['success']}")
print(f"  ❌ Still 429: {results['failed_429']}")
print(f"  ⚠️  404 errors: {results['failed_404']}")
print(f"  ⚠️  Other errors: {results['failed_other']}")

# Save results
with open('test_429_remaining_results.json', 'w') as f:
    json.dump(results, f, indent=2)
    
print("\nResults saved to: test_429_remaining_results.json")

# Show 429 sources if any
if results['failed_429'] > 0:
    print("\nSources that still return 429:")
    for detail in results['details']:
        if detail.get('status') == 429:
            print(f"  - {detail['source_id']}: {detail['url']}")