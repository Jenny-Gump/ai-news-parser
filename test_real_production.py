#!/usr/bin/env python3
"""
Real production test with actual working sources
"""
import asyncio
import time
from datetime import datetime
from unified_crawl_parser import UnifiedCrawlParser
from centralized_logging import get_logger

logger = get_logger('test_real_production')

async def test_real_sources():
    """Test with real sources that exist"""
    
    # Real sources from sources.json
    test_sources = [
        'anthropic',       # AI company
        'openai',          # AI company  
        'adobe_ai',        # Tech company AI blog
        'ai21_labs',       # AI company
        'ai_business'      # AI news site
    ]
    
    logger.info("Starting real production test", test_sources=test_sources)
    
    parser = UnifiedCrawlParser()
    
    # Set more permissive date filtering - last 7 days instead of 3
    start_time = time.time()
    
    try:
        results = await parser.parse_sources(
            source_ids=test_sources,
            days_back=7  # Last 7 days to capture more articles
        )
        
        duration = time.time() - start_time
        
        print("\n" + "="*70)
        print("🚀 REAL PRODUCTION TEST RESULTS")
        print("="*70)
        print(f"Test Duration: {duration:.1f} seconds")
        print(f"Sources Tested: {len(test_sources)}")
        print(f"Sources Processed: {results['sources_processed']}")
        print(f"Sources Successful: {results['sources_successful']}")
        print(f"Sources Failed: {results['sources_failed']}")
        print(f"Total Articles Found: {results['total_articles_found']}")
        print(f"Total Articles Saved: {results['total_articles_saved']}")
        print(f"Total Articles Filtered: {results['total_articles_filtered']}")
        
        print("\n📊 PER SOURCE BREAKDOWN:")
        print("-" * 70)
        for source_id, result in results['source_results'].items():
            status = "✅" if result['success'] else "❌"
            if result['success']:
                print(f"{status} {source_id:20} | Found: {result['articles_found']:3d} | Saved: {result['articles_saved']:3d}")
            else:
                print(f"{status} {source_id:20} | Error: {result['error'][:40]}")
        
        print("\n📈 PERFORMANCE METRICS:")
        print("-" * 70)
        processed = results['sources_processed']
        if processed > 0:
            print(f"Average time per source: {duration/processed:.1f} seconds")
            success_rate = (results['sources_successful'] / processed) * 100
            print(f"Success rate: {success_rate:.1f}%")
        
        if results['total_articles_found'] > 0:
            save_rate = (results['total_articles_saved'] / results['total_articles_found']) * 100
            print(f"Article save rate: {save_rate:.1f}%")
        
        # Check why articles aren't being saved
        if results['total_articles_found'] > 0 and results['total_articles_saved'] == 0:
            print("\n⚠️  INVESTIGATION: Why no articles saved?")
            print("-" * 70)
            print("Checking date filtering and validation...")
            
            # Check current date vs. last_parsed dates
            from database import Database
            db = Database()
            with db.get_connection() as conn:
                cursor = conn.execute("SELECT source_id, last_parsed FROM sources WHERE source_id IN (?, ?, ?, ?, ?)", 
                                    test_sources)
                print("Source last_parsed timestamps:")
                for row in cursor:
                    print(f"  {row[0]:20} | {row[1]}")
        
        print("\n🔧 FIRECRAWL USAGE:")
        print("-" * 70)
        concurrent_crawls = 2
        estimated_browsers = processed * 6  # ~6 browsers per crawl
        print(f"Concurrent crawls used: {concurrent_crawls}")
        print(f"Estimated browsers used: {estimated_browsers}/50 (Standard plan)")
        print(f"Browser utilization: {(estimated_browsers/50)*100:.1f}%")
        
        return results
        
    except Exception as e:
        logger.error("Real production test failed", exc_info=e)
        print(f"\n❌ TEST FAILED: {e}")
        return None

if __name__ == "__main__":
    asyncio.run(test_real_sources())