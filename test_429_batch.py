#!/usr/bin/env python3
"""Test 429 sources in smaller batches"""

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

# Get first 20 sources with 429 errors
error_429_sources = error_data['errors_by_type']['429'][:20]

print(f"Testing first 20 sources (out of {len(error_data['errors_by_type']['429'])}) with 429 errors")
print(f"Test started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("="*80)

results = {
    'success': 0,
    'failed_429': 0,
    'failed_other': 0,
    'details': []
}

# Test each source
for i, source_info in enumerate(error_429_sources):
    source_id = source_info['source_id']
    source_url = source_info['url']
    
    print(f"\n[{i+1}/20] {source_id}: ", end='')
    
    try:
        # Quick scrape test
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
                elif page_status == 200:
                    print("✅ 200")
                    results['success'] += 1
                else:
                    print(f"⚠️  {page_status}")
                    results['failed_other'] += 1
                
                results['details'].append({
                    'source_id': source_id,
                    'status': page_status,
                    'content_length': len(data['data'].get('markdown', ''))
                })
            else:
                print(f"❌ Error: {data.get('error')[:30]}")
                results['failed_other'] += 1
        else:
            print(f"❌ API {response.status_code}")
            results['failed_other'] += 1
    
    except Exception as e:
        print(f"❌ Exception: {str(e)[:30]}")
        results['failed_other'] += 1
    
    # Very small delay
    time.sleep(0.2)

# Print summary
print("\n" + "="*80)
print("SUMMARY of first 20 sources:")
print(f"  ✅ Success (200): {results['success']}")
print(f"  ❌ Still 429: {results['failed_429']}")
print(f"  ⚠️  Other errors: {results['failed_other']}")

# Save partial results
with open('test_429_partial_results.json', 'w') as f:
    json.dump(results, f, indent=2)
    
print("\nPartial results saved to: test_429_partial_results.json")