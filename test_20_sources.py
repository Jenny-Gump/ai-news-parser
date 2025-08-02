#!/usr/bin/env python3
"""Test script for 20 sources with last parse date of July 29"""
import asyncio
import sys
from unified_crawl_parser import UnifiedCrawlParser

async def test_sources():
    """Test specific sources"""
    parser = UnifiedCrawlParser()
    
    # Sources from test_sources.txt
    test_sources = [
        'amazon_aws_ai', 'amazon_lex', 'angellist_ai', 'appzen', 'arm_ai',
        'ars_technica_ai', 'arxiv_cs_ai', 'arxiv_cs_lg', 'audioscenic', 'augmedix',
        'autodesk_ai', 'automation_anywhere', 'aylien', 'azure_openai', 'b12',
        'baidu_research', 'bain_ai', 'bamboohr_ai', 'bardeen_ai', 'bayer_ai'
    ]
    
    # Get source from command line or test all
    if len(sys.argv) > 1:
        source_id = sys.argv[1]
        if source_id in test_sources:
            test_sources = [source_id]
        else:
            print(f"Source {source_id} not in test list")
            return
    
    results = await parser.parse_sources(
        source_ids=test_sources,
        days_back=10
    )
    
    print("\n=== Test Results ===")
    print(f"Sources processed: {results['sources_processed']}")
    print(f"Successful: {results['sources_successful']}")
    print(f"Failed: {results['sources_failed']}")
    print(f"Total articles found: {results['total_articles_found']}")
    print(f"Articles saved: {results['total_articles_saved']}")
    print(f"Duration: {results['duration']:.1f} seconds")
    
    print("\n=== Per Source Results ===")
    for source_id, result in results['source_results'].items():
        print(f"\n{source_id}:")
        if result['success']:
            print(f"  ✓ Found: {result['articles_found']}, Saved: {result['articles_saved']}")
            if result['articles_found'] > 0 and result['articles_saved'] == 0:
                print(f"    (All {result['articles_found']} articles filtered by date)")
        else:
            print(f"  ✗ Error: {result['error']}")

if __name__ == "__main__":
    asyncio.run(test_sources())