#!/usr/bin/env python3
"""
Smart Content Parser - Phase 2 of Two-Phase Architecture
Batch parsing of full content from pending articles using Firecrawl Scrape API
"""
import asyncio
import time
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from firecrawl_service import FirecrawlService
from database import Database
from centralized_logging import get_logger, LogContext


class SmartContentParser:
    """
    Phase 2: Smart content parsing for pending articles
    
    Features:
    - Batch processing of pending articles
    - Intelligent retry mechanism
    - Performance monitoring
    - Content validation
    - Status tracking
    """
    
    def __init__(self):
        self.logger = get_logger('ai_news_parser.content_parser')
        self.db = Database()
        self.firecrawl = FirecrawlService()
        
        # Parsing configuration
        self.batch_size = 10  # Process articles in batches
        self.max_retries = 3
        self.retry_delay = 5.0  # seconds
        self.content_timeout = 45000  # 45 seconds per article
        
        self.logger.info(
            "SmartContentParser initialized",
            batch_size=self.batch_size,
            max_retries=self.max_retries,
            content_timeout=self.content_timeout
        )
    
    async def parse_pending_articles(self, limit: int = 10, source_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Parse content for pending articles in batches
        
        Args:
            limit: Maximum number of articles to process
            source_id: Optional filter by source
            
        Returns:
            Dictionary with parsing results and statistics
        """
        start_time = time.time()
        
        with LogContext.operation('parse_pending_batch', limit=limit, source_id=source_id):
            self.logger.log_operation_start(
                'parse_pending_articles',
                limit=limit,
                source_id=source_id
            )
            
            try:
                # Get pending articles from database
                pending_articles = self.db.get_pending_articles(limit=limit, source_id=source_id)
                
                if not pending_articles:
                    self.logger.info(
                        "No pending articles found for content parsing",
                        limit=limit,
                        source_id=source_id
                    )
                    return {
                        'success': True,
                        'articles_processed': 0,
                        'articles_completed': 0,
                        'articles_failed': 0,
                        'duration': 0,
                        'results': []
                    }
                
                self.logger.info(
                    f"Found {len(pending_articles)} pending articles for content parsing",
                    pending_count=len(pending_articles),
                    source_filter=source_id,
                    phase='content_parsing_start'
                )
                
                # Process articles in batches
                results = {
                    'articles_processed': 0,
                    'articles_completed': 0,
                    'articles_failed': 0,
                    'results': [],
                    'errors': []
                }
                
                async with self.firecrawl as fc:
                    # Process in batches to avoid overwhelming the API
                    for i in range(0, len(pending_articles), self.batch_size):
                        batch = pending_articles[i:i + self.batch_size]
                        batch_num = (i // self.batch_size) + 1
                        
                        self.logger.info(
                            f"Processing batch {batch_num}: {len(batch)} articles",
                            batch_number=batch_num,
                            batch_size=len(batch),
                            phase='batch_processing'
                        )
                        
                        batch_results = await self._process_article_batch(batch)
                        
                        # Aggregate results
                        results['articles_processed'] += batch_results['processed']
                        results['articles_completed'] += batch_results['completed']
                        results['articles_failed'] += batch_results['failed']
                        results['results'].extend(batch_results['results'])
                        results['errors'].extend(batch_results['errors'])
                        
                        # Small delay between batches
                        if i + self.batch_size < len(pending_articles):
                            await asyncio.sleep(2)
                
                duration = time.time() - start_time
                
                # Log completion
                self.logger.log_operation_complete(
                    'parse_pending_articles',
                    duration=duration,
                    success=True,
                    articles_processed=results['articles_processed'],
                    articles_completed=results['articles_completed'],
                    articles_failed=results['articles_failed']
                )
                
                # Log performance metrics
                if results['articles_completed'] > 0:
                    avg_time_per_article = duration / results['articles_completed']
                    self.logger.log_metrics(
                        'content_parse_time_per_article',
                        avg_time_per_article,
                        tags={'batch_size': self.batch_size}
                    )
                
                self.logger.info(
                    f"Content parsing completed",
                    articles_processed=results['articles_processed'],
                    articles_completed=results['articles_completed'],
                    articles_failed=results['articles_failed'],
                    success_rate=results['articles_completed'] / max(results['articles_processed'], 1) * 100,
                    duration=duration,
                    phase='content_parsing_complete'
                )
                
                return {
                    'success': True,
                    'duration': duration,
                    **results
                }
                
            except Exception as e:
                duration = time.time() - start_time
                self.logger.error(
                    f"Error in batch content parsing: {str(e)}",
                    exc_info=e,
                    duration=duration,
                    phase='content_parsing_error'
                )
                
                self.logger.log_operation_complete(
                    'parse_pending_articles',
                    duration=duration,
                    success=False,
                    error=str(e)
                )
                
                return {
                    'success': False,
                    'error': str(e),
                    'duration': duration,
                    'articles_processed': 0,
                    'articles_completed': 0,
                    'articles_failed': 0,
                    'results': []
                }
    
    async def _process_article_batch(self, articles: List[Dict]) -> Dict[str, Any]:
        """
        Process a batch of articles for content parsing
        
        Args:
            articles: List of pending articles
            
        Returns:
            Batch processing results
        """
        batch_results = {
            'processed': 0,
            'completed': 0,
            'failed': 0,
            'results': [],
            'errors': []
        }
        
        # Process articles concurrently within the batch
        tasks = []
        for article in articles:
            task = self._parse_single_article_with_retry(article)
            tasks.append(task)
        
        # Wait for all articles in batch to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        for i, result in enumerate(results):
            article = articles[i]
            batch_results['processed'] += 1
            
            if isinstance(result, Exception):
                # Handle exception
                batch_results['failed'] += 1
                batch_results['errors'].append({
                    'article_id': article['article_id'],
                    'url': article['url'],
                    'error': str(result)
                })
                
                # Update article status to failed
                self.db.update_article_status(
                    article['article_id'], 
                    'failed', 
                    f"Exception during parsing: {str(result)}"
                )
                
            elif result and result.get('success', False):
                batch_results['completed'] += 1
                batch_results['results'].append(result)
            else:
                batch_results['failed'] += 1
                batch_results['errors'].append({
                    'article_id': article['article_id'],
                    'url': article['url'],
                    'error': result.get('error', 'Unknown parsing error') if result else 'No result returned'
                })
        
        return batch_results
    
    async def _parse_single_article_with_retry(self, article: Dict) -> Dict[str, Any]:
        """
        Parse content for a single article with retry mechanism
        
        Args:
            article: Article data from database
            
        Returns:
            Parsing result
        """
        article_id = article['article_id']
        url = article['url']
        
        with LogContext.article(article_url=url):
            # Update status to 'parsing'
            self.db.update_article_status(article_id, 'parsing')
            
            for attempt in range(self.max_retries):
                try:
                    self.logger.info(
                        f"Parsing content for article (attempt {attempt + 1}/{self.max_retries})",
                        article_id=article_id,
                        url=url,
                        attempt=attempt + 1,
                        phase='content_parsing'
                    )
                    
                    # Parse content using Firecrawl
                    result = await self._parse_article_content(article)
                    
                    if result['success']:
                        # Update database with content
                        await self._update_article_with_content(article_id, result)
                        
                        self.logger.info(
                            f"Successfully parsed article content",
                            article_id=article_id,
                            url=url,
                            content_length=len(result.get('content', '')),
                            word_count=result.get('word_count', 0),
                            phase='content_parsing_success'
                        )
                        
                        return result
                    else:
                        # Log parsing failure
                        self.logger.warning(
                            f"Failed to parse article content: {result.get('error')}",
                            article_id=article_id,
                            url=url,
                            error=result.get('error'),
                            attempt=attempt + 1,
                            phase='content_parsing_failed'
                        )
                        
                        if attempt < self.max_retries - 1:
                            await asyncio.sleep(self.retry_delay)
                            continue
                        else:
                            # Final failure - update status
                            self.db.update_article_status(
                                article_id, 
                                'failed', 
                                result.get('error', 'Content parsing failed')
                            )
                            return result
                
                except Exception as e:
                    self.logger.error(
                        f"Exception parsing article content: {str(e)}",
                        exc_info=e,
                        article_id=article_id,
                        url=url,
                        attempt=attempt + 1,
                        phase='content_parsing_exception'
                    )
                    
                    if attempt < self.max_retries - 1:
                        await asyncio.sleep(self.retry_delay)
                        continue
                    else:
                        # Final failure
                        self.db.update_article_status(
                            article_id, 
                            'failed', 
                            f"Exception: {str(e)}"
                        )
                        raise e
            
            # Should not reach here, but safety fallback
            return {
                'success': False,
                'error': 'Max retries exceeded',
                'article_id': article_id
            }
    
    async def _parse_article_content(self, article: Dict) -> Dict[str, Any]:
        """
        Parse content for a single article using Firecrawl
        
        Args:
            article: Article data from database
            
        Returns:
            Parsed content result
        """
        url = article['url']
        source_id = article['source_id']
        
        # Build source config for firecrawl
        source_config = {
            'id': source_id,
            'content_wait': 3000  # 3 seconds wait for content
        }
        
        # Use existing scrape_full_content method
        result = await self.firecrawl.scrape_full_content(url, source_config)
        
        return result
    
    async def _update_article_with_content(self, article_id: str, content_result: Dict):
        """
        Update article in database with parsed content
        
        Args:
            article_id: Article ID
            content_result: Parsed content from Firecrawl
        """
        try:
            # Extract content fields
            content = content_result.get('content', '')
            
            # Update article content and status
            if content:
                self.db.update_article_content(article_id, content, 'completed')
                
                # Update additional fields if available
                update_data = {}
                if content_result.get('author'):
                    update_data['author'] = content_result['author']
                if content_result.get('published_date'):
                    update_data['published_date'] = content_result['published_date']
                if content_result.get('word_count'):
                    update_data['word_count'] = content_result['word_count']
                
                if update_data:
                    self.db.update_article(article_id, update_data)
                
                # Process media files if present
                media_items = content_result.get('media', [])
                if media_items:
                    await self._process_article_media(article_id, media_items)
                
                self.logger.debug(
                    f"Updated article with content",
                    article_id=article_id,
                    content_length=len(content),
                    media_count=len(media_items)
                )
            else:
                # No content extracted
                self.db.update_article_status(article_id, 'failed', 'No content extracted')
                
        except Exception as e:
            self.logger.error(
                f"Error updating article with content: {str(e)}",
                exc_info=e,
                article_id=article_id
            )
            # Update status to failed
            self.db.update_article_status(article_id, 'failed', f"Update error: {str(e)}")
            raise
    
    async def _process_article_media(self, article_id: str, media_items: List[Dict]):
        """
        Process and save media files for an article
        
        Args:
            article_id: Article ID
            media_items: List of media items from content parsing
        """
        try:
            # Get source_id for the article
            article = self.db.get_article(article_id)
            if not article:
                return
            
            source_id = article['source_id']
            media_saved = 0
            
            # Limit media files per article (max 5)
            for media_item in media_items[:5]:
                media_data = {
                    'article_id': article_id,
                    'source_id': source_id,
                    'url': media_item.get('url', ''),
                    'type': media_item.get('type', 'image'),
                    'alt_text': media_item.get('alt_text'),
                    'status': 'pending'
                }
                
                if self.db.insert_media(media_data):
                    media_saved += 1
            
            # Update article media count
            if media_saved > 0:
                self.db.update_article(article_id, {'media_count': media_saved})
                
                self.logger.debug(
                    f"Processed {media_saved} media files for article",
                    article_id=article_id,
                    media_saved=media_saved,
                    total_media=len(media_items)
                )
        
        except Exception as e:
            self.logger.error(
                f"Error processing media for article {article_id}: {str(e)}",
                exc_info=e,
                article_id=article_id
            )
    
    def get_parsing_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about content parsing
        
        Returns:
            Dictionary with parsing statistics
        """
        try:
            stats = self.db.get_stats()
            
            parsing_stats = {
                'total_articles': stats.get('total_articles', 0),
                'articles_by_status': stats.get('articles_by_status', {}),
                'pending_articles': stats.get('articles_by_status', {}).get('pending', 0),
                'completed_articles': stats.get('articles_by_status', {}).get('completed', 0),
                'failed_articles': stats.get('articles_by_status', {}).get('failed', 0),
                'parsing_articles': stats.get('articles_by_status', {}).get('parsing', 0)
            }
            
            # Calculate completion rate
            total_processed = (parsing_stats['completed_articles'] + 
                             parsing_stats['failed_articles'])
            
            if total_processed > 0:
                parsing_stats['completion_rate'] = (parsing_stats['completed_articles'] / 
                                                   total_processed) * 100
            else:
                parsing_stats['completion_rate'] = 0
            
            return parsing_stats
            
        except Exception as e:
            self.logger.error(
                f"Error getting parsing statistics: {str(e)}",
                exc_info=e
            )
            return {}


async def main():
    """Test the content parser"""
    logger = get_logger('ai_news_parser.content_parser.main')
    parser = SmartContentParser()
    
    # Show current statistics
    logger.info("\n=== Current Parsing Statistics ===")
    stats = parser.get_parsing_statistics()
    for key, value in stats.items():
        logger.info(f"{key}: {value}")
    
    # Parse pending articles
    logger.info(f"\n=== Starting Content Parsing ===")
    results = await parser.parse_pending_articles(limit=10)
    
    logger.info(f"\n=== Content Parsing Results ===")
    logger.info(f"Success: {results['success']}")
    logger.info(f"Articles processed: {results['articles_processed']}")
    logger.info(f"Articles completed: {results['articles_completed']}")
    logger.info(f"Articles failed: {results['articles_failed']}")
    logger.info(f"Duration: {results['duration']:.1f} seconds")
    
    if results['articles_completed'] > 0:
        avg_time = results['duration'] / results['articles_completed']
        logger.info(f"Average time per article: {avg_time:.1f} seconds")


if __name__ == "__main__":
    asyncio.run(main())