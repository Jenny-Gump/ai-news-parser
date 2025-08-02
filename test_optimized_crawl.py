#!/usr/bin/env python3
"""
Тест оптимизированных настроек crawl для AI21 Labs и AI Business
"""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from crawl_service import CrawlService
from centralized_logging import get_logger

async def test_optimized_crawl():
    """Тестируем оптимизированные настройки для проблемных источников"""
    logger = get_logger('test_optimized_crawl')
    
    # Тестовые конфигурации с оптимизированными настройками
    test_sources = [
        {
            'id': 'ai21_labs_optimized',
            'name': 'AI21 Labs Blog (Optimized)',
            'url': 'https://www.ai21.com/blog',
            'crawl_settings': {
                'limit': 15,
                'maxDepth': 2,
                'includePaths': [r'/blog/(?!page)', r'/2025/'],
                'excludePaths': [r'/page/\d+', r'/tag/', r'/category/']
            }
        },
        {
            'id': 'ai_business_optimized', 
            'name': 'AI Business (Optimized)',
            'url': 'https://aibusiness.com/',
            'crawl_settings': {
                'limit': 20,
                'maxDepth': 2,
                'includePaths': [r'/generative-ai/', r'/automation/', r'/ml/', r'/data/', r'/2025/'],
                'excludePaths': [r'/events/', r'/keyword/', r'/author/', r'/about']
            }
        }
    ]
    
    # Cutoff date для проверки (7 дней назад)
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=7)
    logger.info(f"Testing with cutoff date: {cutoff_date.isoformat()}")
    
    async with CrawlService() as service:
        for source in test_sources:
            source_id = source['id']
            logger.info(f"\n=== TESTING {source_id.upper()} ===")
            logger.info(f"URL: {source['url']}")
            logger.info(f"Settings: {source['crawl_settings']}")
            
            # Start crawl
            crawl_id = await service.start_crawl(source)
            
            if not crawl_id:
                logger.error(f"Failed to start crawl for {source_id}")
                continue
                
            logger.info(f"Crawl started: {crawl_id}")
            
            # Wait for completion
            result = await service.wait_for_crawl(crawl_id, timeout=300)
            
            if result['success'] and result['status'] == 'completed':
                logger.info(f"Crawl completed: {len(result['data'])} items found")
                
                # Analyze results
                total_items = len(result['data'])
                articles_with_dates = 0
                fresh_articles = 0
                july_2025_articles = 0
                
                logger.info(f"\n--- DETAILED ANALYSIS ---")
                
                for i, item in enumerate(result['data']):
                    # Extract article data
                    article_data = service.extract_article_data(item)
                    
                    url = article_data['url']
                    title = article_data['title'][:80] + "..." if len(article_data['title']) > 80 else article_data['title']
                    pub_date = article_data['published_date']
                    
                    logger.info(f"\nItem {i+1}:")
                    logger.info(f"  URL: {url}")
                    logger.info(f"  Title: {title}")
                    logger.info(f"  Date: {pub_date}")
                    
                    if pub_date:
                        articles_with_dates += 1
                        
                        # Check if fresh (within 7 days)
                        if pub_date.tzinfo is None:
                            comparison_cutoff = cutoff_date.replace(tzinfo=None)
                        else:
                            comparison_cutoff = cutoff_date
                        
                        if pub_date > comparison_cutoff:
                            fresh_articles += 1
                            logger.info(f"  ✅ FRESH - newer than {comparison_cutoff.isoformat()}")
                        else:
                            logger.info(f"  ❌ OLD - older than {comparison_cutoff.isoformat()}")
                        
                        # Check if July 2025
                        if pub_date.year == 2025 and pub_date.month == 7:
                            july_2025_articles += 1
                            logger.info(f"  🎯 JULY 2025 ARTICLE!")
                    else:
                        logger.info(f"  ⚠️  NO DATE - would be filtered out")
                
                # Summary
                logger.info(f"\n--- SUMMARY FOR {source_id.upper()} ---")
                logger.info(f"Total items found: {total_items}")
                logger.info(f"Articles with dates: {articles_with_dates}")
                logger.info(f"Fresh articles (< 7 days): {fresh_articles}")
                logger.info(f"July 2025 articles: {july_2025_articles}")
                
                filtering_rate = ((total_items - fresh_articles) / total_items * 100) if total_items > 0 else 0
                logger.info(f"Would be filtered out: {total_items - fresh_articles} ({filtering_rate:.1f}%)")
                
                if july_2025_articles > 0:
                    logger.info(f"🎉 SUCCESS: Found {july_2025_articles} July 2025 articles!")
                else:
                    logger.warning(f"⚠️  No July 2025 articles found")
                    
            else:
                logger.error(f"Crawl failed: {result.get('error', 'Unknown error')}")
            
            logger.info(f"\n" + "="*80)

if __name__ == "__main__":
    asyncio.run(test_optimized_crawl())