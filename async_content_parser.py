#!/usr/bin/env python3
"""
Async Content Parser - Phase 2 для двухфазной архитектуры RSS парсинга
Асинхронный парсинг контента через Firecrawl Scrape API с retry логикой
"""
import os
import asyncio
import aiohttp
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Tuple
import json
from dotenv import load_dotenv
from database import Database
from centralized_logging import get_logger, LogContext
import time

# Optional media processing (graceful fallback if not available)
try:
    from async_media_processor import AsyncMediaProcessor
    MEDIA_PROCESSING_AVAILABLE = True
except ImportError as e:
    AsyncMediaProcessor = None
    MEDIA_PROCESSING_AVAILABLE = False

# Load environment variables
load_dotenv()


class AsyncContentParser:
    """
    Асинхронный парсер контента для статей со статусом 'pending'
    Использует Firecrawl Scrape API для целевого парсинга
    """
    
    def __init__(self):
        self.logger = get_logger('ai_news_parser.async_content')
        self.db = Database()
        
        # Получаем API ключ Firecrawl
        self.api_key = os.getenv('FIRECRAWL_API_KEY')
        if not self.api_key:
            raise ValueError("FIRECRAWL_API_KEY is required")
        
        self.base_url = "https://api.firecrawl.dev/v1"
        
        # Настройки парсинга
        self.max_concurrent = 3  # Уменьшаем для стабильности
        self.batch_size = 10     # Размер батча для обработки
        self.max_retries = 3     # Максимум попыток
        self.base_retry_delay = 2.0  # Базовая задержка между попытками
        
        # Circuit breaker для источников
        self.source_failures = {}  # source_id -> consecutive_failures
        self.max_consecutive_failures = 5
        
        # Initialize media processor if available
        self.media_processor = None
        if MEDIA_PROCESSING_AVAILABLE:
            try:
                self.media_processor = AsyncMediaProcessor()
                self.logger.info("Media processing enabled")
            except Exception as e:
                self.logger.warning(f"Failed to initialize media processor: {e}")
                self.media_processor = None
        else:
            self.logger.info("Media processing not available (continuing without media processing)")
        
        self.logger.info(
            "AsyncContentParser initialized",
            max_concurrent=self.max_concurrent,
            batch_size=self.batch_size,
            max_retries=self.max_retries,
            media_processing=self.media_processor is not None
        )
    
    async def parse_pending_articles(self, limit: int = 50, source_id: Optional[str] = None) -> Dict:
        """
        Парсит контент для pending статей
        
        Args:
            limit: Максимальное количество статей для обработки
            source_id: Опциональный фильтр по источнику
            
        Returns:
            Статистика парсинга
        """
        start_time = time.time()
        
        with LogContext.operation('async_parse_pending', limit=limit, source_id=source_id):
            self.logger.info(
                "Starting async content parsing",
                limit=limit,
                source_id=source_id
            )
            
            # Получаем pending статьи с учетом retry_count
            pending_articles = self._get_pending_articles_for_parsing(limit, source_id)
            
            if not pending_articles:
                self.logger.info("No pending articles found for parsing")
                return {
                    'success': True,
                    'articles_processed': 0,
                    'articles_completed': 0,
                    'articles_failed': 0,
                    'duration': 0
                }
            
            self.logger.info(
                f"Found {len(pending_articles)} pending articles",
                count=len(pending_articles)
            )
            
            # Инициализируем статистику
            stats = {
                'articles_processed': 0,
                'articles_completed': 0,
                'articles_failed': 0,
                'articles_retried': 0,
                'errors': []
            }
            
            # Создаем семафор для контроля параллелизма
            semaphore = asyncio.Semaphore(self.max_concurrent)
            
            # Создаем единую сессию для всех запросов
            async with aiohttp.ClientSession() as session:
                # Обрабатываем батчами
                for i in range(0, len(pending_articles), self.batch_size):
                    batch = pending_articles[i:i + self.batch_size]
                    batch_num = (i // self.batch_size) + 1
                    
                    self.logger.info(
                        f"Processing batch {batch_num}",
                        batch_size=len(batch),
                        total_batches=(len(pending_articles) + self.batch_size - 1) // self.batch_size
                    )
                
                    # Создаем задачи для батча
                    tasks = []
                    for article in batch:
                        task = self._parse_article_with_semaphore(article, semaphore, session)
                        tasks.append(task)
                    
                    # Ждем завершения батча
                    results = await asyncio.gather(*tasks, return_exceptions=True)
                
                    # Обрабатываем результаты
                    for article, result in zip(batch, results):
                        stats['articles_processed'] += 1
                        
                        if isinstance(result, Exception):
                            stats['articles_failed'] += 1
                            stats['errors'].append({
                                'article_id': article['article_id'],
                                'url': article['url'],
                                'error': str(result)
                            })
                            self._update_article_failed(article, str(result))
                        elif result and result.get('success'):
                            stats['articles_completed'] += 1
                        else:
                            stats['articles_failed'] += 1
                            if result and result.get('retried'):
                                stats['articles_retried'] += 1
                    
                    # Небольшая пауза между батчами
                    if i + self.batch_size < len(pending_articles):
                        await asyncio.sleep(1)
            
            # Финальная статистика
            duration = time.time() - start_time
            stats['duration'] = duration
            stats['success'] = True
            
            self.logger.info(
                "Async content parsing completed",
                **stats,
                avg_time_per_article=duration / max(stats['articles_processed'], 1)
            )
            
            return stats
    
    def _get_pending_articles_for_parsing(self, limit: int, source_id: Optional[str]) -> List[Dict]:
        """
        Получает pending статьи с учетом retry_count и circuit breaker
        """
        try:
            # Фильтруем источники с высоким failure rate
            blocked_sources = [
                sid for sid, failures in self.source_failures.items()
                if failures >= self.max_consecutive_failures
            ]
            
            if blocked_sources:
                self.logger.warning(
                    f"Blocking {len(blocked_sources)} sources due to high failure rate",
                    blocked_sources=blocked_sources[:5]  # Показываем первые 5
                )
            
            # Получаем статьи, исключая заблокированные источники
            query = """
                SELECT article_id, source_id, url, title, retry_count
                FROM articles
                WHERE content_status = 'pending'
                AND retry_count < ?
            """
            
            params = [self.max_retries]
            
            if blocked_sources:
                placeholders = ','.join('?' * len(blocked_sources))
                query += f" AND source_id NOT IN ({placeholders})"
                params.extend(blocked_sources)
            
            if source_id:
                query += " AND source_id = ?"
                params.append(source_id)
            
            query += " ORDER BY retry_count ASC, created_at DESC LIMIT ?"
            params.append(limit)
            
            # Выполняем запрос
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)
                
                articles = []
                for row in cursor.fetchall():
                    articles.append({
                        'article_id': row[0],
                        'source_id': row[1],
                        'url': row[2],
                        'title': row[3],
                        'retry_count': row[4]
                    })
                
                return articles
            
        except Exception as e:
            self.logger.error(f"Error getting pending articles: {e}")
            return []
    
    async def _parse_article_with_semaphore(self, article: Dict, semaphore: asyncio.Semaphore, session: aiohttp.ClientSession) -> Dict:
        """
        Парсит статью с контролем параллелизма
        """
        async with semaphore:
            return await self._parse_article_with_retry(article, session)
    
    async def _parse_article_with_retry(self, article: Dict, session: aiohttp.ClientSession) -> Dict:
        """
        Парсит статью с retry логикой и экспоненциальной задержкой
        """
        article_id = article['article_id']
        url = article['url']
        source_id = article['source_id']
        current_retry = article.get('retry_count', 0)
        
        # Обновляем статус на 'parsing'
        self.db.update_article_status(article_id, 'parsing')
        
        try:
            self.logger.debug(
                f"Parsing article (retry {current_retry}/{self.max_retries})",
                article_id=article_id,
                url=url[:100]
            )
            
            # Простой прямой запрос к Firecrawl API
            headers = {
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json'
            }
            
            params = {
                'url': url,
                'formats': ['markdown'],
                'onlyMainContent': True
            }
            
            async with session.post(
                f"{self.base_url}/scrape",
                headers=headers,
                json=params,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    if data.get('success') and data.get('data'):
                        content = data['data'].get('markdown', '')
                        
                        if content and len(content) > 100:
                            self.logger.debug(f"Updating article content, length: {len(content)}")
                            
                            # Обновляем статью с контентом и медиа-обработкой
                            await self._update_article_content_with_media(article_id, content, data, source_id, url)
                            
                            self.logger.debug(f"Article content and media updated successfully")
                            
                            # Сбрасываем счетчик failures для источника
                            self.source_failures[source_id] = 0
                            
                            self.logger.info(
                                f"Successfully parsed article",
                                article_id=article_id,
                                content_length=len(content),
                                retry_count=current_retry
                            )
                            
                            return {'success': True, 'article_id': article_id}
                        else:
                            raise ValueError("No content or content too short")
                    else:
                        error_msg = data.get('error', 'Unknown error')
                        raise Exception(f"Firecrawl error: {error_msg}")
                else:
                    error_msg = f"HTTP {response.status}"
                    error_text = await response.text()
                    raise Exception(f"{error_msg}: {error_text[:200]}")
                
        except asyncio.TimeoutError:
            self.logger.warning(
                f"Timeout parsing article",
                article_id=article_id,
                url=url[:100]
            )
            error_msg = "Request timeout"
        except Exception as e:
            self.logger.warning(
                f"Error parsing article: {str(e)}",
                article_id=article_id,
                url=url[:100],
                retry_count=current_retry
            )
            error_msg = str(e)
            
            # Увеличиваем retry_count
            new_retry_count = current_retry + 1
            self._update_article_retry_count(article_id, new_retry_count)
            
            # Увеличиваем счетчик failures для источника
            self.source_failures[source_id] = self.source_failures.get(source_id, 0) + 1
            
            # Определяем финальный статус
            if new_retry_count >= self.max_retries:
                self._update_article_failed(article, error_msg)
                return {'success': False, 'article_id': article_id, 'error': error_msg}
            else:
                # Возвращаем в pending для повторной попытки
                self.db.update_article_status(article_id, 'pending')
                return {'success': False, 'article_id': article_id, 'retried': True}
    
    def _update_article_content(self, article_id: str, content: str, parse_result: Dict):
        """
        Обновляет статью с распарсенным контентом
        """
        try:
            # Основное обновление
            self.db.update_article_content(article_id, content, 'completed')
            
            # Дополнительные поля из результата парсинга
            update_data = {}
            
            # Извлекаем метаданные если есть
            if parse_result.get('metadata'):
                metadata = parse_result['metadata']
                if metadata.get('author'):
                    update_data['author'] = metadata['author']
                if metadata.get('publishedDate'):
                    update_data['published_date'] = metadata['publishedDate']
            
            # Обновляем parsed_at
            update_data['parsed_at'] = datetime.now(timezone.utc).isoformat()
            
            # Сбрасываем retry_count при успехе
            update_data['retry_count'] = 0
            
            if update_data:
                self.db.update_article(article_id, update_data)
                
        except Exception as e:
            self.logger.error(f"Error updating article content: {e}", article_id=article_id)
            raise
    
    async def _update_article_content_with_media(self, article_id: str, content: str, 
                                               parse_result: Dict, source_id: str, url: str):
        """
        Обновляет статью с контентом и запускает медиа-обработку
        """
        try:
            # Сначала обновляем основной контент
            self._update_article_content(article_id, content, parse_result)
            
            # Запускаем медиа-обработку если доступна
            if self.media_processor:
                try:
                    # Извлекаем HTML и медиа из результата парсинга
                    html_content = parse_result.get('html', '')
                    enhanced_media = parse_result.get('media', [])
                    
                    self.logger.debug(
                        f"Starting media processing for article",
                        article_id=article_id,
                        content_length=len(content),
                        html_length=len(html_content),
                        enhanced_media_count=len(enhanced_media)
                    )
                    
                    # Запускаем медиа-обработку асинхронно (не блокируем основной поток)
                    media_stats = await self.media_processor.process_article_media(
                        article_id=article_id,
                        content=content,
                        html=html_content,
                        base_url=url,
                        source_id=source_id,
                        enhanced_media=enhanced_media
                    )
                    
                    if media_stats.get('success'):
                        self.logger.info(
                            f"Media processing completed",
                            article_id=article_id,
                            media_processed=media_stats.get('media_processed', 0),
                            media_downloaded=media_stats.get('media_downloaded', 0),
                            media_failed=media_stats.get('media_failed', 0)
                        )
                    else:
                        self.logger.warning(
                            f"Media processing failed",
                            article_id=article_id,
                            error=media_stats.get('error', 'Unknown error')
                        )
                        
                except Exception as media_error:
                    # Медиа-обработка не должна влиять на основной контент
                    self.logger.error(
                        f"Media processing error (non-critical): {media_error}",
                        article_id=article_id,
                        source_id=source_id
                    )
            
        except Exception as e:
            self.logger.error(f"Error updating article content with media: {e}", article_id=article_id)
            raise
    
    def _update_article_retry_count(self, article_id: str, retry_count: int):
        """
        Обновляет retry_count для статьи
        """
        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE articles SET retry_count = ? WHERE article_id = ?",
                    (retry_count, article_id)
                )
        except Exception as e:
            self.logger.error(f"Error updating retry count: {e}", article_id=article_id)
    
    def _update_article_failed(self, article: Dict, error: str):
        """
        Обновляет статью как failed с информацией об ошибке
        """
        try:
            self.db.update_article_status(
                article['article_id'], 
                'failed',
                f"Failed after {article.get('retry_count', 0)} retries: {error}"
            )
        except Exception as e:
            self.logger.error(f"Error updating failed article: {e}", article_id=article['article_id'])
    
    def get_parsing_stats(self) -> Dict:
        """
        Получает статистику парсинга
        """
        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                
                # Общая статистика
                cursor.execute("""
                SELECT 
                    content_status,
                    COUNT(*) as count,
                    AVG(retry_count) as avg_retries
                FROM articles
                WHERE discovered_via = 'rss'
                GROUP BY content_status
            """)
            
            stats = {
                'by_status': {},
                'total': 0
            }
            
            for row in cursor.fetchall():
                status, count, avg_retries = row
                stats['by_status'][status] = {
                    'count': count,
                    'avg_retries': round(avg_retries or 0, 2)
                }
                stats['total'] += count
            
            # Статистика по источникам с высоким failure rate
            stats['blocked_sources'] = [
                {'source_id': sid, 'failures': failures}
                for sid, failures in self.source_failures.items()
                if failures >= self.max_consecutive_failures
            ]
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Error getting parsing stats: {e}")
            return {}


async def test_async_parser():
    """Тестирует асинхронный парсер"""
    
    parser = AsyncContentParser()
    
    try:
        # Показываем текущую статистику
        print("\n=== Current Parsing Statistics ===")
        stats = parser.get_parsing_stats()
        print(json.dumps(stats, indent=2))
        
        # Парсим pending статьи
        print("\n=== Starting Async Content Parsing ===")
        results = await parser.parse_pending_articles(limit=10)
        
        print("\n=== Parsing Results ===")
        print(f"Success: {results['success']}")
        print(f"Articles processed: {results['articles_processed']}")
        print(f"Articles completed: {results['articles_completed']}")
        print(f"Articles failed: {results['articles_failed']}")
        print(f"Articles retried: {results['articles_retried']}")
        print(f"Duration: {results['duration']:.2f} seconds")
        
        if results['articles_processed'] > 0:
            print(f"Average time per article: {results['duration'] / results['articles_processed']:.2f} seconds")
    except Exception as e:
        print(f"\n=== Error: {e} ===")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_async_parser())