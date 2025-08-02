#!/usr/bin/env python3
"""
Парсер AI новостей с Firecrawl
"""
import asyncio
import json
import os
import time
from datetime import datetime
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from firecrawl_service import FirecrawlService
from firecrawl_adapter import FirecrawlAdapter
from database import Database
from smart_content_parser import SmartContentParser
from centralized_logging import get_logger, LogContext

# Import monitoring integration
try:
    from monitoring.integration import get_monitoring_integration
    monitoring = get_monitoring_integration()
except Exception as e:
    monitoring = None


class NewsParser:
    def __init__(self):
        self.logger = get_logger('ai_news_parser.news_parser')
        self.db = Database()
        self.firecrawl = FirecrawlService()
        self.adapter = FirecrawlAdapter()
        self.content_parser = SmartContentParser()
        
        # Загрузить источники
        with open('sources.json', 'r', encoding='utf-8') as f:
            sources_data = json.load(f)
            self.sources = sources_data['sources'] if 'sources' in sources_data else sources_data
        
        self.logger.info(f"NewsParser initialized with {len(self.sources)} sources")
    
    async def parse_source(self, source: Dict[str, Any]) -> int:
        """Парсит один источник и возвращает количество сохранённых статей"""
        saved_count = 0
        source_id = source['id']
        source_name = source['name']
        start_time = time.time()
        
        with LogContext.source(source_id, source_name):
            self.logger.log_operation_start(
                'parse_source',
                source_id=source_id,
                source_name=source_name,
                source_url=source['url']
            )
            
            try:
                # Конвертировать маппинг для Firecrawl (адаптер сам загрузит маппинг)
                firecrawl_config = self.adapter.convert_mapping_to_firecrawl(source_id)
                
                # Получить список статей
                self.logger.info(
                    f"Scraping metadata from {source['name']}",
                    operation='scrape_metadata',
                    phase='metadata_extraction'
                )
                metadata = await self.firecrawl.scrape_metadata(source['url'], firecrawl_config)
            
                if not metadata['success']:
                    self.logger.error(
                        f"Failed to scrape {source['name']}: {metadata.get('error')}",
                        error_type='metadata_extraction_failed',
                        error_message=metadata.get('error')
                    )
                    return 0
                
                article_links = metadata.get('article_links', [])
                self.logger.info(
                    f"Found {len(article_links)} articles from {source['name']}",
                    articles_found=len(article_links),
                    phase='article_discovery'
                )
                
                # Debug: показать первые несколько ссылок
                if article_links:
                    self.logger.debug(
                        f"First article links: {article_links[:3]}",
                        sample_articles=article_links[:3]
                    )
            
                # Парсить каждую статью
                articles_processed = 0
                articles_failed = 0
                
                for i, article_link in enumerate(article_links[:1], 1):  # Лимит 1 статья на источник
                    article_start_time = time.time()
                    
                    try:
                        url = article_link.get('url', '')
                        if not url:
                            self.logger.warning(
                                f"Empty URL in article_link: {article_link}",
                                article_index=i,
                                phase='article_processing'
                            )
                            articles_failed += 1
                            continue
                        
                        with LogContext.article(article_url=url):
                            self.logger.info(
                                f"Processing article {i}/{min(len(article_links), 1)}: {url}",
                                article_index=i,
                                total_articles=min(len(article_links), 1),
                                phase='article_processing'
                            )
                    
                            # Проверить дубликат по URL
                            if self.db.article_exists(url):
                                self.logger.info(
                                    f"Article already exists: {url}",
                                    duplicate=True,
                                    phase='duplicate_check'
                                )
                                articles_processed += 1
                                continue
                            
                            # Парсить полный контент
                            self.logger.info(
                                f"Parsing full content: {url}",
                                phase='content_extraction'
                            )
                            content = await self.firecrawl.scrape_full_content(url, firecrawl_config)
                    
                            if not content['success']:
                                self.logger.warning(
                                    f"Failed to parse content: {url}",
                                    error=content.get('error'),
                                    phase='content_extraction_failed'
                                )
                                articles_failed += 1
                                continue
                    
                    
                            # Подготовить данные для БД - только базовые поля для insert_article
                            article_data = {
                                'url': url,
                                'title': content.get('title', ''),
                                'source_id': source_id,
                                'description': (content.get('description', '') or '')[:500],
                                'published_date': content.get('published_date')
                            }
                            
                            # Сохранить в БД
                            db_start = time.time()
                            article_id = self.db.insert_article(article_data)
                            db_duration = time.time() - db_start
                            
                            if not article_id:
                                self.logger.warning(
                                    f"Failed to insert article: {url}",
                                    phase='database_insert_failed',
                                    operation_duration=db_duration
                                )
                                articles_failed += 1
                                continue
                            
                            self.logger.debug(
                                f"Article inserted with ID: {article_id}",
                                article_id=article_id,
                                db_operation_duration=db_duration
                            )
                    
                            # Обновить контент статьи
                            full_content = content.get('content', '')
                            if full_content:
                                update_start = time.time()
                                self.db.update_article_content(article_id, full_content, 'completed')
                                update_duration = time.time() - update_start
                                
                                self.logger.info(
                                    f"Updated content for article: {article_id}",
                                    article_id=article_id,
                                    content_length=len(full_content),
                                    word_count=content.get('word_count', 0),
                                    update_duration=update_duration,
                                    phase='content_update'
                                )
                            else:
                                self.db.update_article_status(article_id, 'failed', 'No content extracted')
                                self.logger.warning(
                                    f"No content extracted for: {url}",
                                    article_id=article_id,
                                    phase='content_extraction_empty'
                                )
                                articles_failed += 1
                                continue
                    
                            # Обработать медиафайлы
                            media_urls = content.get('images', [])
                            if media_urls:
                                media_start = time.time()
                                media_saved = 0
                                
                                for media_url in media_urls[:5]:  # Лимит 5 изображений на статью
                                    media_data = {
                                        'article_id': article_id,
                                        'source_id': source_id,
                                        'url': media_url,
                                        'type': 'image',
                                        'status': 'pending'
                                    }
                                    if self.db.insert_media(media_data):
                                        media_saved += 1
                                
                                # Обновить счетчик медиафайлов
                                self.db.update_article(article_id, {'media_count': media_saved})
                                
                                media_duration = time.time() - media_start
                                self.logger.debug(
                                    f"Processed {media_saved} media files",
                                    media_found=len(media_urls),
                                    media_saved=media_saved,
                                    media_processing_duration=media_duration
                                )
                            
                            saved_count += 1
                            articles_processed += 1
                            
                            # Monitoring: Article parsed
                            if monitoring:
                                monitoring.on_article_parsed(source_id, {
                                    'article_id': article_id,
                                    'url': url,
                                    'title': content.get('title', ''),
                                    'content': full_content,
                                    'media_files': media_urls
                                })
                            
                            # Log article processing completion
                            article_duration = time.time() - article_start_time
                            self.logger.info(
                                f"Article saved: {content.get('title', 'No title')[:80]}",
                                article_id=article_id,
                                article_title=content.get('title', 'No title'),
                                article_processing_duration=article_duration,
                                phase='article_saved'
                            )
                            
                            # Performance warning if article took too long
                            if article_duration > 10:  # 10 seconds threshold
                                self.logger.log_performance_warning(
                                    f'article_processing_{source_id}',
                                    article_duration,
                                    threshold=10
                                )
                    
                    except Exception as e:
                        self.logger.error(
                            f"Error parsing article {url}: {str(e)}",
                            exc_info=e,
                            article_url=url,
                            article_index=i,
                            phase='article_processing_error'
                        )
                        articles_failed += 1
                        continue
                
                # Log source processing summary
                source_duration = time.time() - start_time
                self.logger.log_source_processing(
                    source_id=source_id,
                    source_name=source_name,
                    articles_found=len(article_links),
                    articles_saved=saved_count,
                    duration=source_duration,
                    errors=[f"Failed to process {articles_failed} articles"] if articles_failed > 0 else None
                )
                
                # Log metrics
                self.logger.log_metrics(
                    'articles_per_minute',
                    (saved_count / source_duration) * 60 if source_duration > 0 else 0,
                    tags={'source_id': source_id}
                )
                
                return saved_count
            
            except Exception as e:
                source_duration = time.time() - start_time
                self.logger.error(
                    f"Error parsing source {source['name']}: {str(e)}",
                    exc_info=e,
                    source_duration=source_duration,
                    phase='source_processing_error'
                )
                
                self.logger.log_operation_complete(
                    'parse_source',
                    duration=source_duration,
                    success=False,
                    source_id=source_id,
                    error=str(e)
                )
                return 0
    
    
    
    
    async def run(self, limit: int = 5):
        """Запуск парсера"""
        run_start_time = time.time()
        
        with LogContext.operation('news_parser_run', sources_limit=limit):
            self.logger.info(
                f"Starting parser for {limit} sources",
                total_sources=len(self.sources),
                processing_limit=limit
            )
            
            async with self.firecrawl as firecrawl:
                
                total_saved = 0
                sources_processed = 0
                sources_failed = 0
                
                for i, source in enumerate(self.sources[:limit], 1):
                    self.logger.info(
                        f"\nProcessing source {i}/{limit or len(self.sources)}: {source['name']}",
                        source_index=i,
                        source_id=source['id'],
                        source_name=source['name'],
                        progress_percentage=(i-1)/(limit or len(self.sources))*100
                    )
                    
                    saved = await self.parse_source(source)
                    total_saved += saved
                    
                    if saved > 0:
                        sources_processed += 1
                    else:
                        sources_failed += 1
                    
                    self.logger.info(
                        f"Completed source {source['name']}: {saved} articles saved",
                        articles_saved=saved,
                        total_saved_so_far=total_saved
                    )
                    
                    # Небольшая задержка между источниками
                    await asyncio.sleep(2)
                
                # Calculate and log final metrics
                run_duration = time.time() - run_start_time
                
                self.logger.info(
                    f"\nParsing completed. Total articles saved: {total_saved}",
                    total_articles_saved=total_saved,
                    sources_processed=sources_processed,
                    sources_failed=sources_failed,
                    total_duration=run_duration,
                    avg_articles_per_source=total_saved/sources_processed if sources_processed > 0 else 0,
                    articles_per_minute=(total_saved/run_duration)*60 if run_duration > 0 else 0
                )
                
                # Log operation completion
                self.logger.log_operation_complete(
                    'news_parser_run',
                    duration=run_duration,
                    success=True,
                    total_articles=total_saved,
                    sources_processed=sources_processed,
                    sources_failed=sources_failed
                )
                
                # Collect system metrics
                self.logger.collect_system_metrics()
                
                # Показать статистику
                self.show_stats()
    
    def show_stats(self):
        """Показать статистику БД"""
        try:
            stats = self.db.get_stats()
            self.logger.info(
                "\n=== Database Statistics ===",
                stats_type='database_summary'
            )
            self.logger.info(
                f"Total articles: {stats['total_articles']}",
                total_articles=stats['total_articles']
            )
            self.logger.info(
                f"Total sources: {stats['total_sources']}",
                total_sources=stats['total_sources']
            )
            self.logger.info(
                f"Total media files: {stats['total_media']}",
                total_media=stats['total_media']
            )
            
            # Статистика по статусам
            if stats.get('articles_by_status'):
                self.logger.info(
                    "Articles by status:",
                    status_breakdown=stats['articles_by_status']
                )
                for status, count in stats['articles_by_status'].items():
                    self.logger.info(
                        f"  {status}: {count}",
                        status=status,
                        count=count
                    )
            
            # Log metrics summary
            metrics_summary = self.logger.get_metrics_summary()
            if metrics_summary:
                self.logger.info(
                    "\n=== Performance Metrics ===",
                    metrics=metrics_summary
                )
        except Exception as e:
            self.logger.error(
                f"Error showing stats: {str(e)}",
                exc_info=e,
                operation='show_stats'
            )


async def main():
    parser = NewsParser()
    await parser.run(limit=3)  # Тестируем с 3 источниками


if __name__ == "__main__":
    asyncio.run(main())