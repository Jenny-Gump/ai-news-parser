#!/usr/bin/env python3
"""
Упрощенный асинхронный парсер для pending статей
Использует Firecrawl Scrape API напрямую без сложной логики
"""
import os
import asyncio
import aiohttp
from datetime import datetime, timezone
from typing import Dict, List, Optional
from dotenv import load_dotenv
from database import Database
from centralized_logging import get_logger
import time

# Load environment variables
load_dotenv()


class SimpleAsyncParser:
    """Простой асинхронный парсер контента"""
    
    def __init__(self):
        self.logger = get_logger('ai_news_parser.simple_async')
        self.db = Database()
        self.api_key = os.getenv('FIRECRAWL_API_KEY')
        if not self.api_key:
            raise ValueError("FIRECRAWL_API_KEY is required")
        
        self.base_url = "https://api.firecrawl.dev/v1"
        self.max_concurrent = 3
        
    async def scrape_article(self, session: aiohttp.ClientSession, article: Dict) -> Dict:
        """Парсит одну статью"""
        article_id = article['article_id']
        url = article['url']
        
        # Обновляем статус на parsing
        self.db.update_article_status(article_id, 'parsing')
        
        try:
            # Простой запрос к Scrape API
            headers = {
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json'
            }
            
            params = {
                'url': url,
                'formats': ['markdown'],
                'onlyMainContent': True
            }
            
            self.logger.info(f"Scraping {url[:50]}...")
            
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
                            # Обновляем контент
                            self.db.update_article_content(article_id, content, 'completed')
                            self.logger.info(f"✅ Parsed: {article_id}, length: {len(content)}")
                            return {'success': True, 'article_id': article_id}
                        else:
                            self.db.update_article_status(article_id, 'failed', 'No content')
                            return {'success': False, 'article_id': article_id, 'error': 'No content'}
                    else:
                        error = data.get('error', 'Unknown error')
                        self.db.update_article_status(article_id, 'failed', error)
                        return {'success': False, 'article_id': article_id, 'error': error}
                else:
                    error = f"HTTP {response.status}"
                    self.db.update_article_status(article_id, 'failed', error)
                    return {'success': False, 'article_id': article_id, 'error': error}
                    
        except asyncio.TimeoutError:
            self.db.update_article_status(article_id, 'failed', 'Timeout')
            return {'success': False, 'article_id': article_id, 'error': 'Timeout'}
        except Exception as e:
            self.db.update_article_status(article_id, 'failed', str(e))
            return {'success': False, 'article_id': article_id, 'error': str(e)}
    
    async def parse_pending(self, limit: int = 10) -> Dict:
        """Парсит pending статьи"""
        start_time = time.time()
        
        # Получаем pending статьи
        pending = self.db.get_pending_articles(limit=limit)
        
        if not pending:
            self.logger.info("No pending articles")
            return {'success': True, 'processed': 0, 'completed': 0, 'failed': 0}
        
        self.logger.info(f"Found {len(pending)} pending articles")
        
        # Создаем сессию
        async with aiohttp.ClientSession() as session:
            # Создаем семафор для ограничения параллелизма
            semaphore = asyncio.Semaphore(self.max_concurrent)
            
            async def parse_with_semaphore(article):
                async with semaphore:
                    return await self.scrape_article(session, article)
            
            # Запускаем все задачи
            tasks = [parse_with_semaphore(article) for article in pending]
            results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Подсчитываем результаты
        stats = {
            'success': True,
            'processed': len(results),
            'completed': 0,
            'failed': 0,
            'duration': time.time() - start_time
        }
        
        for result in results:
            if isinstance(result, Exception):
                stats['failed'] += 1
                self.logger.error(f"Exception: {result}")
            elif result.get('success'):
                stats['completed'] += 1
            else:
                stats['failed'] += 1
        
        self.logger.info(f"Parsing complete: {stats}")
        return stats


async def main():
    """Тестовый запуск"""
    parser = SimpleAsyncParser()
    results = await parser.parse_pending(limit=5)
    
    print(f"\n✅ Results:")
    print(f"  Processed: {results['processed']}")
    print(f"  Completed: {results['completed']}")
    print(f"  Failed: {results['failed']}")
    print(f"  Duration: {results['duration']:.2f}s")


if __name__ == "__main__":
    asyncio.run(main())