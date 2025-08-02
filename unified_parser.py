import asyncio
import time
from news_parser import NewsParser
from unified_config import UnifiedConfig
from database import Database
from centralized_logging import get_logger
logger = get_logger(__name__)
import os
from typing import List, Dict, Optional

# Import monitoring integration
try:
    from monitoring.integration import get_monitoring_integration
    monitoring = get_monitoring_integration()
except Exception as e:
    logger.warning(f"Monitoring integration not available: {e}")
    monitoring = None


class UnifiedParser:
    def __init__(self, monitoring_integration=None):
        self.db = Database()
        self.config = UnifiedConfig()
        
        # Use provided monitoring or get global instance
        global monitoring
        if monitoring_integration:
            monitoring = monitoring_integration
            logger.info("Using provided monitoring integration")
        
        # Initialize NewsParser which uses Firecrawl
        try:
            self.news_parser = NewsParser()
            logger.info("NewsParser initialized successfully")
        except Exception as e:
            logger.error(f"Could not initialize NewsParser: {e}")
            self.news_parser = None
        
    async def parse_all(self, source_limit: int = None, source_filter: str = None):
        """Parse all sources using Firecrawl only"""
        start_time = time.time()
        logger.info("Starting Firecrawl parsing pipeline")
        
        if not self.news_parser:
            logger.error("NewsParser not initialized")
            return {'results': {}, 'summary': {'total_articles': 0, 'error': 'NewsParser not initialized'}}
        
        # Get all sources from config
        sources = self.config.get_all_sources()
        all_sources = sources.get('scraping', [])  # Use scraping sources
        
        # Apply filters
        if source_filter:
            all_sources = [s for s in all_sources if s['id'] == source_filter]
            logger.info(f"Applied source filter '{source_filter}': {len(all_sources)} sources")
        
        if source_limit:
            all_sources = all_sources[:source_limit]
            logger.info(f"Applied source limit {source_limit}: {len(all_sources)} sources")
        
        results = {}
        total_articles = 0
        
        for i, source in enumerate(all_sources, 1):
            logger.info(f"Processing source {i}/{len(all_sources)}: {source.get('name', source['id'])}")
            source_id = source['id']
            source_name = source.get('name', source_id)
            
            # Monitoring: Start source parse
            if monitoring:
                monitoring.on_source_parse_start(source_id, source_name)
            
            try:
                count = await self.news_parser.parse_source(source)
                results[source_id] = count
                total_articles += count
                
                # Prepare result for monitoring
                parse_result = {
                    'source_id': source_id,
                    'article_count': count,
                    'success': count > 0
                }
                
                if count > 0:
                    logger.info(f"✅ {source_id}: {count} articles")
                else:
                    logger.warning(f"❌ {source_id}: 0 articles found")
                    
                # Monitoring: Complete source parse
                if monitoring:
                    monitoring.on_source_parse_complete(source_id, parse_result)
                    
            except Exception as e:
                logger.error(f"❌ {source_id}: Exception - {e}")
                results[source_id] = 0
                
                # Monitoring: Log error
                if monitoring:
                    monitoring.on_error(
                        source_id=source_id,
                        error_type=type(e).__name__,
                        error_message=str(e),
                        context={'source_name': source_name}
                    )
                    monitoring.on_source_parse_complete(source_id, {
                        'source_id': source_id,
                        'article_count': 0,
                        'success': False,
                        'error_type': type(e).__name__,
                        'error_message': str(e)
                    })
            
            # Small delay between sources
            if i < len(all_sources):
                await asyncio.sleep(2)
        
        end_time = time.time()
        duration = end_time - start_time
        
        summary = {
            'total_articles': total_articles,
            'sources_processed': len(all_sources),
            'successful_sources': len([r for r in results.values() if r > 0]),
            'duration_seconds': duration
        }
        
        logger.info(f"Firecrawl pipeline completed in {duration:.2f} seconds")
        logger.info(f"Summary: {total_articles} articles from {len(all_sources)} sources")
        
        return {
            'results': results,
            'summary': summary
        }
    
    
    
    
    
    def get_sources_summary(self):
        """Возвращает сводку по источникам"""
        counts = self.config.get_sources_count()
        sources = self.config.get_all_sources()
        
        summary = {
            'counts': counts,
            'scraping_sources': [{'id': s['id'], 'name': s['name'], 'enabled': s.get('enabled', True)} for s in sources.get('scraping', [])],
            'pipeline_components': {
                'news_parser': self.news_parser is not None,
                'firecrawl_api_key': bool(os.getenv('FIRECRAWL_API_KEY'))
            }
        }
        
        return summary
    
    async def run_complete_pipeline(self, **kwargs):
        """Convenience method to run the complete pipeline with Firecrawl"""
        return await self.parse_all(**kwargs)