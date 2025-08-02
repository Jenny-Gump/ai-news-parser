#!/usr/bin/env python3
"""
Fast crawl test to check all sources and identify problems
"""
import asyncio
import json
import aiohttp
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

FIRECRAWL_API_KEY = os.getenv('FIRECRAWL_API_KEY')
BASE_URL = "https://api.firecrawl.dev/v1"

async def test_source(session, source):
    """Test a single source"""
    params = {
        'url': source['url'],
        'limit': 5,  # Small limit for testing
        'maxDepth': 3,
        'scrapeOptions': {
            'formats': ['markdown', 'html', 'links'],
            'onlyMainContent': True
        }
    }
    
    headers = {
        'Authorization': f'Bearer {FIRECRAWL_API_KEY}',
        'Content-Type': 'application/json'
    }
    
    try:
        async with session.post(f"{BASE_URL}/crawl", json=params, headers=headers) as response:
            if response.status == 200:
                result = await response.json()
                return {
                    'source_id': source['id'],
                    'status': 'success',
                    'crawl_id': result.get('id', 'unknown')
                }
            else:
                text = await response.text()
                return {
                    'source_id': source['id'],
                    'status': 'failed',
                    'error_code': response.status,
                    'error': text[:200]
                }
    except Exception as e:
        return {
            'source_id': source['id'],
            'status': 'exception',
            'error': str(e)
        }

async def main():
    # Load sources
    with open('sources.json', 'r') as f:
        sources = json.load(f)['sources']
    
    print(f"Testing {len(sources)} sources...")
    
    # Test in batches
    batch_size = 5
    results = []
    
    async with aiohttp.ClientSession() as session:
        for i in range(0, len(sources), batch_size):
            batch = sources[i:i+batch_size]
            print(f"\nBatch {i//batch_size + 1}/{(len(sources) + batch_size - 1)//batch_size}")
            
            tasks = [test_source(session, source) for source in batch]
            batch_results = await asyncio.gather(*tasks)
            results.extend(batch_results)
            
            # Print immediate results
            for result in batch_results:
                if result['status'] == 'failed':
                    print(f"❌ {result['source_id']}: {result['error_code']} - {result.get('error', '')[:50]}")
                elif result['status'] == 'exception':
                    print(f"💥 {result['source_id']}: {result['error']}")
                else:
                    print(f"✅ {result['source_id']}")
            
            # Small delay between batches
            await asyncio.sleep(2)
    
    # Summary
    successful = sum(1 for r in results if r['status'] == 'success')
    failed = sum(1 for r in results if r['status'] == 'failed')
    exceptions = sum(1 for r in results if r['status'] == 'exception')
    
    print(f"\n{'='*60}")
    print(f"SUMMARY:")
    print(f"Total: {len(sources)}")
    print(f"✅ Successful: {successful} ({successful/len(sources)*100:.1f}%)")
    print(f"❌ Failed: {failed} ({failed/len(sources)*100:.1f}%)")
    print(f"💥 Exceptions: {exceptions} ({exceptions/len(sources)*100:.1f}%)")
    
    # Group errors
    error_groups = {}
    for result in results:
        if result['status'] == 'failed':
            code = result['error_code']
            if code not in error_groups:
                error_groups[code] = []
            error_groups[code].append(result['source_id'])
    
    print(f"\nERROR BREAKDOWN:")
    for code, sources in error_groups.items():
        print(f"\n{code} errors ({len(sources)} sources):")
        for source in sources[:10]:
            print(f"  - {source}")
        if len(sources) > 10:
            print(f"  ... and {len(sources) - 10} more")
    
    # Save full results
    with open('crawl_test_results.json', 'w') as f:
        json.dump({
            'timestamp': datetime.now().isoformat(),
            'summary': {
                'total': len(sources),
                'successful': successful,
                'failed': failed,
                'exceptions': exceptions
            },
            'results': results
        }, f, indent=2)
    
    print(f"\nFull results saved to crawl_test_results.json")

if __name__ == "__main__":
    asyncio.run(main())