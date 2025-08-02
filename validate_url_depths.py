#!/usr/bin/env python3
"""
Validate URL Depths Configuration
Tests the URL depths configuration against problematic sources
"""
import json
import os
import asyncio
from typing import List, Dict, Any
from datetime import datetime
from crawl_service import CrawlService
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

async def test_source_with_depths(crawl_service: CrawlService, source: Dict[str, Any]) -> Dict[str, Any]:
    """
    Test a single source with the new depth configuration
    
    Args:
        crawl_service: CrawlService instance
        source: Source configuration
        
    Returns:
        Test result dictionary
    """
    source_id = source['id']
    print(f"\nTesting {source_id}...")
    
    # Get depth config
    depth_config = crawl_service.url_depths.get(source_id, {})
    
    result = {
        'source_id': source_id,
        'source_name': source['name'],
        'url': source['url'],
        'base_depth': depth_config.get('base_depth', 'N/A'),
        'max_depth': depth_config.get('max_depth', 'N/A'),
        'success': False,
        'error': None,
        'crawl_id': None
    }
    
    try:
        # Start crawl
        crawl_id = await crawl_service.start_crawl(source)
        
        if crawl_id:
            result['crawl_id'] = crawl_id
            result['success'] = True
            print(f"  ✅ Crawl started successfully (ID: {crawl_id})")
            
            # Cancel the crawl immediately to save resources
            try:
                await crawl_service.cancel_crawl(crawl_id)
                print(f"  🛑 Crawl cancelled to save resources")
            except:
                pass  # Ignore cancel errors
        else:
            result['error'] = "Failed to start crawl"
            print(f"  ❌ Failed to start crawl")
            
    except Exception as e:
        result['error'] = str(e)
        print(f"  ❌ Error: {e}")
    
    return result

async def validate_url_depths():
    """Main validation function"""
    print("=== URL Depths Configuration Validator ===\n")
    
    # Load sources and error analysis
    with open('sources.json', 'r', encoding='utf-8') as f:
        sources_data = json.load(f)
    
    sources_by_id = {s['id']: s for s in sources_data['sources']}
    
    # Load error analysis to get problematic sources
    problematic_sources = []
    error_analysis_file = 'detailed_error_analysis.json'
    
    if os.path.exists(error_analysis_file):
        with open(error_analysis_file, 'r', encoding='utf-8') as f:
            error_data = json.load(f)
        
        # Get sources with URL_DEPTH_EXCEEDS error
        for error_type, sources in error_data.get('errors_by_type', {}).items():
            if error_type == '400':
                for source in sources:
                    if source.get('reason') == 'URL_DEPTH_EXCEEDS':
                        source_id = source['source_id']
                        if source_id in sources_by_id:
                            problematic_sources.append(sources_by_id[source_id])
    
    if not problematic_sources:
        print("No problematic sources found with URL_DEPTH_EXCEEDS error")
        return
    
    print(f"Found {len(problematic_sources)} sources with URL_DEPTH_EXCEEDS error")
    
    # Test first 5 problematic sources
    test_sources = problematic_sources[:5]
    print(f"\nTesting first {len(test_sources)} sources...")
    
    # Initialize CrawlService
    async with CrawlService() as crawl_service:
        # Check if config is loaded
        if not crawl_service.url_depths:
            print("\n❌ URL depths configuration not loaded!")
            return
        
        print(f"\n✅ URL depths configuration loaded with {len(crawl_service.url_depths)} sources")
        
        # Test sources
        results = []
        for source in test_sources:
            result = await test_source_with_depths(crawl_service, source)
            results.append(result)
            await asyncio.sleep(2)  # Small delay between tests
        
        # Print summary
        print("\n=== Test Summary ===")
        successful = sum(1 for r in results if r['success'])
        print(f"Successful: {successful}/{len(results)}")
        
        print("\nDetailed Results:")
        for result in results:
            print(f"\n{result['source_id']}:")
            print(f"  URL: {result['url']}")
            print(f"  Base depth: {result['base_depth']}")
            print(f"  Max depth: {result['max_depth']}")
            print(f"  Success: {'✅' if result['success'] else '❌'}")
            if result['error']:
                print(f"  Error: {result['error']}")
        
        # Save results
        validation_results = {
            'validation_date': datetime.utcnow().isoformat() + 'Z',
            'total_tested': len(results),
            'successful': successful,
            'failed': len(results) - successful,
            'results': results
        }
        
        with open('url_depths_validation_results.json', 'w', encoding='utf-8') as f:
            json.dump(validation_results, f, indent=2)
        
        print(f"\n✅ Validation results saved to url_depths_validation_results.json")

def main():
    """Run validation"""
    asyncio.run(validate_url_depths())

if __name__ == "__main__":
    main()