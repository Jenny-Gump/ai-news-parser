#!/usr/bin/env python3
"""
Test more problematic sources with URL depth errors
"""
import json
import asyncio
from crawl_service import CrawlService

async def test_additional_sources():
    """Test additional problematic sources"""
    # Load sources with URL_DEPTH_EXCEEDS errors
    with open('detailed_error_analysis.json', 'r') as f:
        error_data = json.load(f)
    
    # Get more problematic source IDs
    problematic_ids = []
    for error_type, sources in error_data.get('errors_by_type', {}).items():
        if error_type == '400':
            for source in sources:
                if source.get('reason') == 'URL_DEPTH_EXCEEDS':
                    problematic_ids.append(source['source_id'])
    
    # Test sources 5-15 (we already tested 0-5)
    test_ids = problematic_ids[5:15]
    
    # Load source configurations
    with open('sources.json', 'r') as f:
        sources_data = json.load(f)
    
    sources_by_id = {s['id']: s for s in sources_data['sources']}
    
    print(f"Testing {len(test_ids)} additional sources...\n")
    
    async with CrawlService() as service:
        results = []
        
        for source_id in test_ids:
            if source_id not in sources_by_id:
                continue
                
            source = sources_by_id[source_id]
            depth_config = service.url_depths.get(source_id, {})
            
            print(f"Testing {source_id}...")
            print(f"  URL: {source['url']}")
            print(f"  Base depth: {depth_config.get('base_depth', 'N/A')}")
            print(f"  Max depth: {depth_config.get('max_depth', 'N/A')}")
            
            try:
                crawl_id = await service.start_crawl(source)
                if crawl_id:
                    print(f"  ✅ Success! Crawl ID: {crawl_id}")
                    results.append((source_id, True))
                    # Cancel to save resources
                    await service.cancel_crawl(crawl_id)
                else:
                    print(f"  ❌ Failed to start crawl")
                    results.append((source_id, False))
            except Exception as e:
                print(f"  ❌ Error: {e}")
                results.append((source_id, False))
            
            print()
            await asyncio.sleep(1)
        
        # Summary
        successful = sum(1 for _, success in results if success)
        print(f"\n=== Summary ===")
        print(f"Tested: {len(results)}")
        print(f"Successful: {successful}")
        print(f"Failed: {len(results) - successful}")
        
        if successful == len(results):
            print("\n✅ All sources tested successfully!")
        else:
            print("\n⚠️  Some sources failed. Details above.")

if __name__ == "__main__":
    asyncio.run(test_additional_sources())