#!/usr/bin/env python3
"""
Debug script to examine what Firecrawl actually returns for AI21 Labs and AI Business
"""
import asyncio
import json
from datetime import datetime
from crawl_service import CrawlService
from centralized_logging import get_logger

async def debug_source(source_config):
    """Debug a single source to see what Firecrawl returns"""
    logger = get_logger('debug_firecrawl')
    source_id = source_config['id']
    
    logger.info(f"=== DEBUGGING {source_id.upper()} ===")
    logger.info(f"URL: {source_config['url']}")
    
    async with CrawlService() as service:
        # Start crawl
        crawl_id = await service.start_crawl(source_config)
        
        if not crawl_id:
            logger.error(f"Failed to start crawl for {source_id}")
            return
            
        logger.info(f"Crawl started: {crawl_id}")
        
        # Wait for completion
        result = await service.wait_for_crawl(crawl_id, timeout=300)
        
        if result['success'] and result['status'] == 'completed':
            logger.info(f"Crawl completed: {len(result['data'])} items found")
            
            # Examine each item
            for i, item in enumerate(result['data']):
                logger.info(f"\n--- ITEM {i+1} ---")
                
                # Extract article data
                article_data = service.extract_article_data(item)
                
                logger.info(f"URL: {article_data['url']}")
                logger.info(f"Title: {article_data['title'][:100]}...")
                logger.info(f"Published Date: {article_data['published_date']}")
                logger.info(f"Description: {article_data['description'][:100]}..." if article_data['description'] else "No description")
                logger.info(f"Content Length: {len(article_data['content'])} chars")
                
                # Show raw metadata for date debugging
                metadata = article_data['raw_metadata']
                date_fields = ['publishedTime', 'article:published_time', 'datePublished', 'published_time']
                logger.info("Date fields in metadata:")
                for field in date_fields:
                    if field in metadata:
                        logger.info(f"  {field}: {metadata[field]}")
                
                # Check against cutoff (7 days back from now)
                from datetime import timedelta, timezone
                cutoff_date = datetime.now(timezone.utc) - timedelta(days=7)
                
                if article_data['published_date']:
                    pub_date = article_data['published_date']
                    
                    # Make cutoff_date timezone-naive if article date is naive
                    if pub_date.tzinfo is None:
                        comparison_cutoff = cutoff_date.replace(tzinfo=None)
                    else:
                        comparison_cutoff = cutoff_date
                    
                    is_fresh = pub_date > comparison_cutoff
                    logger.info(f"Is Fresh (> {comparison_cutoff.isoformat()}): {is_fresh}")
                else:
                    logger.info("No published date - would be filtered out")
                
        else:
            logger.error(f"Crawl failed: {result.get('error', 'Unknown error')}")

async def main():
    """Debug both sources"""
    
    # Load sources
    with open('sources.json', 'r', encoding='utf-8') as f:
        sources_data = json.load(f)
        sources = sources_data['sources'] if 'sources' in sources_data else sources_data
    
    # Find AI21 Labs and AI Business
    target_sources = ['ai21_labs', 'ai_business']
    
    for target_id in target_sources:
        source_config = None
        for source in sources:
            if source['id'] == target_id:
                source_config = source
                break
        
        if source_config:
            await debug_source(source_config)
            print("\n" + "="*80 + "\n")
        else:
            print(f"Source {target_id} not found in sources.json")

if __name__ == "__main__":
    asyncio.run(main())