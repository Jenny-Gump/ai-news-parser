#!/usr/bin/env python3
"""
Тест парсинга одного источника через Firecrawl
"""
import asyncio
import json
import sys
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from firecrawl_service import FirecrawlService
from firecrawl_adapter import FirecrawlAdapter
from centralized_logging import get_logger
logger = get_logger(__name__)


async def test_source(source_id: str):
    """Тестирует парсинг одного источника через Firecrawl"""
    
    # Загружаем источники
    with open('sources.json', 'r', encoding='utf-8') as f:
        sources_data = json.load(f)
        sources = sources_data['sources'] if 'sources' in sources_data else sources_data
    
    # Находим нужный источник
    source = next((s for s in sources if s['id'] == source_id), None)
    if not source:
        print(f"❌ Источник {source_id} не найден")
        return
    
    print(f"Тестирование: {source['name']}")
    print(f"URL: {source['url']}")
    print("-" * 60)
    
    adapter = FirecrawlAdapter()
    
    async with FirecrawlService() as firecrawl:
        # Конвертируем конфигурацию
        config = adapter.convert_mapping_to_firecrawl(source_id)
        
        # Получаем метаданные (список статей)
        print("\nПолучение списка статей...")
        metadata = await firecrawl.scrape_metadata(source['url'], config)
        
        if not metadata['success']:
            print(f"❌ Ошибка: {metadata.get('error')}")
            return
        
        articles = metadata.get('article_links', [])
        print(f"✅ Найдено статей: {len(articles)}")
        
        if articles:
            # Тестируем парсинг первой статьи
            first_article = articles[0]
            print(f"\nТестируем парсинг статьи: {first_article['url']}")
            
            content = await firecrawl.scrape_full_content(first_article['url'], config)
            
            if content['success']:
                print("✅ Статья успешно распарсена!")
                print(f"Заголовок: {content.get('title', 'N/A')}")
                print(f"Автор: {content.get('author', 'N/A')}")
                print(f"Дата: {content.get('published_date', 'N/A')}")
                print(f"Контент: {len(content.get('content', ''))} символов")
            else:
                print(f"❌ Ошибка парсинга: {content.get('error')}")


async def main():
    if len(sys.argv) < 2:
        print("Использование: python test_firecrawl_source.py <source_id>")
        print("\nПримеры:")
        print("  - techcrunch")
        print("  - mit_news")
        print("  - wired")
        return
    
    await test_source(sys.argv[1])


if __name__ == "__main__":
    asyncio.run(main())