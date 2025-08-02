#!/usr/bin/env python3
"""
RSS Discovery Service для AI News Parser
Собирает новые статьи из RSS лент и сохраняет их со статусом 'pending'
"""
import os
import asyncio
import aiohttp
import feedparser
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any, Tuple
import json
import hashlib
from dotenv import load_dotenv
from database import Database
from centralized_logging import get_logger, LogContext

# Load environment variables
load_dotenv()


class RssDiscoveryService:
    """
    Сервис для обнаружения новых статей через RSS ленты
    Сохраняет только базовую информацию со статусом 'pending'
    """
    
    def __init__(self):
        self.logger = get_logger('ai_news_parser.rss_discovery')
        self.db = Database()
        
        # Загружаем источники с RSS
        self.rss_sources = self._load_rss_sources()
        
        # Настройки
        self.batch_size = 10  # Размер батча для параллельной обработки RSS
        self.default_days_back = 7  # По умолчанию проверяем 7 дней назад
        
        self.logger.info(
            f"RssDiscoveryService initialized",
            rss_sources_count=len(self.rss_sources)
        )
    
    def _load_rss_sources(self) -> List[Dict]:
        """Загружает источники с RSS из sources.json"""
        sources = []
        
        try:
            # Загружаем из sources.json
            sources_path = os.path.join(os.path.dirname(__file__), 'sources.json')
            with open(sources_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # Фильтруем только источники с RSS
            for source in data['sources']:
                if source.get('rss_url'):
                    sources.append({
                        'id': source['id'],
                        'name': source['name'],
                        'url': source['url'],
                        'rss_url': source['rss_url']
                    })
                    
            self.logger.info(f"Loaded {len(sources)} RSS sources from sources.json")
            
        except Exception as e:
            self.logger.error(f"Error loading RSS sources: {e}")
            
        return sources
    
    def _generate_article_id(self, url: str) -> str:
        """Генерирует article_id из URL (первые 16 символов SHA256)"""
        return hashlib.sha256(url.encode()).hexdigest()[:16]
    
    async def fetch_rss_feed(self, session: aiohttp.ClientSession, source: Dict) -> Tuple[str, List[Dict]]:
        """
        Загружает и парсит RSS ленту
        
        Returns:
            Tuple[source_id, List[articles]]
        """
        source_id = source['id']
        rss_url = source['rss_url']
        articles = []
        
        try:
            # Получаем last_parsed для этого источника
            source_info = self.db.get_source_info(source_id)
            if source_info and source_info.get('last_parsed'):
                last_parsed = datetime.fromisoformat(source_info['last_parsed'])
                # Ensure timezone awareness
                if last_parsed.tzinfo is None:
                    last_parsed = last_parsed.replace(tzinfo=timezone.utc)
            else:
                # Если нет last_parsed, берем дефолтный период
                last_parsed = datetime.now(timezone.utc) - timedelta(days=self.default_days_back)
            
            self.logger.debug(
                f"Fetching RSS for {source_id}",
                rss_url=rss_url,
                last_parsed=last_parsed.isoformat()
            )
            
            # Загружаем RSS
            async with session.get(rss_url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                if response.status != 200:
                    self.logger.warning(
                        f"RSS fetch failed for {source_id}",
                        status=response.status,
                        url=rss_url
                    )
                    return source_id, []
                
                content = await response.text()
            
            # Парсим RSS
            feed = feedparser.parse(content)
            
            if feed.bozo:
                self.logger.warning(
                    f"RSS parse warning for {source_id}",
                    error=str(feed.bozo_exception)
                )
            
            # Обрабатываем записи (максимум 5 на источник)
            articles_found = 0
            MAX_ARTICLES_PER_SOURCE = 5
            
            for entry in feed.entries:
                if articles_found >= MAX_ARTICLES_PER_SOURCE:
                    break
                # Извлекаем дату публикации
                published = None
                if hasattr(entry, 'published_parsed') and entry.published_parsed:
                    published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                elif hasattr(entry, 'updated_parsed') and entry.updated_parsed:
                    published = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)
                
                # Пропускаем старые статьи
                if published and published <= last_parsed:
                    continue
                
                # Проверяем URL
                url = entry.get('link', '')
                if not url:
                    continue
                
                # Проверяем, нет ли уже в БД
                if self.db.article_exists(url):
                    self.logger.debug(f"Article already exists: {url[:100]}")
                    continue
                
                # Извлекаем данные
                title = entry.get('title', '').strip()
                description = entry.get('summary', '').strip()
                
                if not title:
                    self.logger.warning(f"Skipping article without title: {url}")
                    continue
                
                articles.append({
                    'article_id': self._generate_article_id(url),
                    'source_id': source_id,
                    'url': url,
                    'title': title,
                    'description': description,
                    'published_date': published,
                    'content_status': 'pending',
                    'discovered_via': 'rss'
                })
                articles_found += 1
            
            self.logger.info(
                f"RSS discovery for {source_id}",
                total_entries=len(feed.entries),
                new_articles=len(articles),
                last_parsed=last_parsed.isoformat()
            )
            
        except asyncio.TimeoutError:
            self.logger.error(f"RSS timeout for {source_id}: {rss_url}")
        except Exception as e:
            self.logger.error(
                f"RSS error for {source_id}",
                error=str(e),
                url=rss_url
            )
        
        return source_id, articles
    
    async def discover_from_sources(self, source_ids: Optional[List[str]] = None) -> Dict:
        """
        Обнаруживает новые статьи из RSS лент
        
        Args:
            source_ids: Список ID источников (если None - все RSS источники)
            
        Returns:
            Статистика обнаружения
        """
        # Фильтруем источники
        if source_ids:
            sources_to_process = [
                s for s in self.rss_sources 
                if s['id'] in source_ids
            ]
        else:
            sources_to_process = self.rss_sources
        
        if not sources_to_process:
            self.logger.warning("No RSS sources to process")
            return {'sources_processed': 0, 'articles_discovered': 0, 'articles_saved': 0}
        
        self.logger.info(
            "Starting RSS discovery",
            sources_count=len(sources_to_process)
        )
        
        stats = {
            'sources_processed': 0,
            'articles_discovered': 0,
            'articles_saved': 0,
            'errors': 0
        }
        
        # Создаем HTTP сессию
        connector = aiohttp.TCPConnector(limit=10)
        async with aiohttp.ClientSession(connector=connector) as session:
            
            # Обрабатываем батчами для контроля нагрузки
            for i in range(0, len(sources_to_process), self.batch_size):
                batch = sources_to_process[i:i + self.batch_size]
                
                # Параллельно загружаем RSS ленты в батче
                tasks = [
                    self.fetch_rss_feed(session, source)
                    for source in batch
                ]
                
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Обрабатываем результаты
                for result in results:
                    if isinstance(result, Exception):
                        self.logger.error(f"Batch processing error: {result}")
                        stats['errors'] += 1
                        continue
                    
                    source_id, articles = result
                    stats['sources_processed'] += 1
                    stats['articles_discovered'] += len(articles)
                    
                    # Сохраняем статьи в БД
                    for article in articles:
                        try:
                            # Используем insert_article метод из database.py
                            saved_id = self.db.insert_article(article)
                            if saved_id:
                                stats['articles_saved'] += 1
                            else:
                                # insert_article возвращает None если статья уже существует
                                self.logger.debug(f"Article not saved (duplicate?): {article['url'][:100]}")
                        except Exception as e:
                            self.logger.error(
                                f"Error saving article",
                                error=str(e),
                                url=article['url'][:100]
                            )
                            stats['errors'] += 1
                    
                    # Обновляем last_parsed для источника
                    if articles:
                        try:
                            self.db.update_source_last_parsed(source_id)
                            self.logger.debug(f"Updated last_parsed for {source_id}")
                        except Exception as e:
                            self.logger.error(
                                f"Error updating last_parsed",
                                source_id=source_id,
                                error=str(e)
                            )
                
                # Небольшая задержка между батчами
                if i + self.batch_size < len(sources_to_process):
                    await asyncio.sleep(1)
        
        # Финальная статистика
        self.logger.info(
            "RSS discovery completed",
            **stats
        )
        
        return stats
    
    async def discover_with_playwright_fallback(self, source_ids: List[str]) -> Dict:
        """
        Обнаружение с fallback на Playwright для проблемных RSS
        (Будет реализовано позже при необходимости)
        """
        # TODO: Implement Playwright fallback for problematic RSS feeds
        return await self.discover_from_sources(source_ids)


async def test_rss_discovery():
    """Тестирует RSS Discovery на нескольких источниках"""
    
    discovery = RssDiscoveryService()
    
    # Тестируем на небольшом наборе источников
    test_sources = ['openai', 'google_ai', 'microsoft_ai']
    
    print(f"Testing RSS Discovery on sources: {test_sources}")
    print(f"Available RSS sources: {len(discovery.rss_sources)}")
    
    # Запускаем discovery
    stats = await discovery.discover_from_sources(test_sources)
    
    print("\nDiscovery Results:")
    print(f"Sources processed: {stats['sources_processed']}")
    print(f"Articles discovered: {stats['articles_discovered']}")
    print(f"Articles saved: {stats['articles_saved']}")
    print(f"Errors: {stats['errors']}")
    
    # Проверяем pending статьи в БД
    db = Database()
    pending_count = db.get_pending_articles_count()
    print(f"\nTotal pending articles in DB: {pending_count}")


if __name__ == "__main__":
    asyncio.run(test_rss_discovery())