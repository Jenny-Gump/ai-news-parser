#!/usr/bin/env python3
"""Test all 71 sources that reported 429 errors"""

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

# Get all 429 error sources
error_429_sources = error_data['errors_by_type']['429']

print(f"Testing {len(error_429_sources)} sources with 429 errors")
print(f"Test started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("="*80)

results = {
    'success': [],
    'failed_429': [],
    'failed_other': [],
    'test_date': datetime.now().isoformat()
}

# Test each source
for i, source_info in enumerate(error_429_sources):
    source_id = source_info['source_id']
    source_url = source_info['url']
    
    print(f"\n[{i+1}/{len(error_429_sources)}] Testing {source_id}")
    print(f"  URL: {source_url}")
    
    try:
        # Try scrape endpoint first (faster)
        response = requests.post(
            'https://api.firecrawl.dev/v1/scrape',
            headers=headers,
            json={
                'url': source_url,
                'formats': ['markdown'],
                'onlyMainContent': True
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                metadata = data['data'].get('metadata', {})
                page_status = metadata.get('statusCode', 0)
                
                if page_status == 429:
                    print(f"  ❌ Still getting 429 from website")
                    results['failed_429'].append({
                        'source_id': source_id,
                        'url': source_url,
                        'test_type': 'scrape',
                        'website_status': 429
                    })
                elif page_status == 200:
                    print(f"  ✅ Success! Website returned 200")
                    results['success'].append({
                        'source_id': source_id,
                        'url': source_url,
                        'test_type': 'scrape',
                        'website_status': 200,
                        'content_length': len(data['data'].get('markdown', ''))
                    })
                else:
                    print(f"  ⚠️  Website returned status: {page_status}")
                    results['failed_other'].append({
                        'source_id': source_id,
                        'url': source_url,
                        'test_type': 'scrape',
                        'website_status': page_status,
                        'error': metadata.get('error', 'Unknown')
                    })
            else:
                print(f"  ❌ Firecrawl error: {data.get('error')}")
                results['failed_other'].append({
                    'source_id': source_id,
                    'url': source_url,
                    'test_type': 'scrape',
                    'firecrawl_error': data.get('error')
                })
        else:
            print(f"  ❌ API error: {response.status_code}")
            results['failed_other'].append({
                'source_id': source_id,
                'url': source_url,
                'test_type': 'scrape',
                'api_status': response.status_code
            })
    
    except Exception as e:
        print(f"  ❌ Exception: {str(e)}")
        results['failed_other'].append({
            'source_id': source_id,
            'url': source_url,
            'test_type': 'scrape',
            'exception': str(e)
        })
    
    # Small delay to avoid hitting rate limits
    time.sleep(0.5)

# Save results
output_file = 'test_429_results.json'
with open(output_file, 'w') as f:
    json.dump(results, f, indent=2)

# Print summary
print("\n" + "="*80)
print("SUMMARY:")
print(f"  ✅ Success (200): {len(results['success'])} sources")
print(f"  ❌ Still 429: {len(results['failed_429'])} sources")
print(f"  ⚠️  Other errors: {len(results['failed_other'])} sources")
print(f"\nDetailed results saved to: {output_file}")

# Show which sources are still problematic
if results['failed_429']:
    print("\nSources still returning 429:")
    for item in results['failed_429'][:10]:  # Show first 10
        print(f"  - {item['source_id']}: {item['url']}")
    if len(results['failed_429']) > 10:
        print(f"  ... and {len(results['failed_429']) - 10} more")