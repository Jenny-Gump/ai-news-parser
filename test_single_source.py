#!/usr/bin/env python3
"""
Тест парсинга одного источника с использованием маппинга
"""
import asyncio
import json
from phase1_scraper import Phase1Scraper
from mapping_loader import MappingLoader
from database import Database
from web_scraper import WebScraper
from centralized_logging import get_logger
logger = get_logger(__name__)

async def test_single_source(source_id: str):
    """Тестирует парсинг одного источника"""
    
    # Загружаем источники
    with open('sources.json', 'r', encoding='utf-8') as f:
        sources = json.load(f)
    
    # Находим нужный источник
    source = next((s for s in sources if s['id'] == source_id), None)
    if not source:
        print(f"❌ Источник {source_id} не найден в sources.json")
        return
    
    print(f"Тестирование источника: {source['name']}")
    print(f"URL: {source['url']}")
    print("-" * 60)
    
    # Загружаем маппинг
    loader = MappingLoader()
    mapping = loader.load_mapping(source_id)
    
    if not mapping:
        print(f"❌ Маппинг для {source_id} не найден!")
        return
    
    print("✅ Маппинг загружен")
    print("Селекторы:")
    selectors = mapping.get('selectors', {})
    for key, value in selectors.items():
        print(f"  {key}: {value[:60]}..." if len(str(value)) > 60 else f"  {key}: {value}")
    
    print("\n" + "-" * 60)
    print("Запуск парсера...")
    
    # Инициализируем базу данных и web scraper
    db = Database()
    web_scraper = WebScraper(db)
    
    # Подготавливаем конфигурацию
    source_config = {
        'id': source['id'],
        'name': source['name'],
        'web_url': source['url'],
        'selectors': selectors,
        'metadata_only': True
    }
    
    try:
        # Запускаем scraping
        await web_scraper.scrape_source(source_config)
        
        # Получаем статистику
        articles_found = len(web_scraper.last_parse_article_ids)
        
        if articles_found > 0:
            print(f"\n✅ Успешно! Найдено {articles_found} статей")
            
            # Показываем несколько найденных статей
            print("\nПримеры найденных статей:")
            
            # Получаем последние статьи из БД
            recent_articles = db.get_recent_articles(source_id, limit=3)
            
            for i, article in enumerate(recent_articles, 1):
                print(f"\n{i}. {article.get('title', 'Без заголовка')}")
                print(f"   URL: {article.get('url', 'N/A')}")
                print(f"   Дата: {article.get('published_date', 'N/A')}")
                if article.get('description'):
                    desc = article['description'][:100] + '...' if len(article['description']) > 100 else article['description']
                    print(f"   Описание: {desc}")
        else:
            print("\n⚠️ Статьи не найдены. Возможные причины:")
            print("  - Неверные селекторы")
            print("  - Сайт требует JavaScript")
            print("  - Сайт заблокировал доступ")
            print("  - Структура сайта изменилась")
            
    except Exception as e:
        print(f"\n❌ Ошибка при парсинге: {e}")
        import traceback
        traceback.print_exc()

async def main():
    """Главная функция"""
    import sys
    
    if len(sys.argv) < 2:
        print("Использование: python test_single_source.py <source_id>")
        print("\nПримеры source_id:")
        print("  - ai_business")
        print("  - techcrunch")
        print("  - mit_news")
        print("  - openai_developersbusiness")
        return
    
    source_id = sys.argv[1]
    await test_single_source(source_id)

if __name__ == "__main__":
    asyncio.run(main())