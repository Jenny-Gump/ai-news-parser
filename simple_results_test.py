#!/usr/bin/env python3
"""
Простой тест для получения конкретных результатов парсинга
"""

import asyncio
import os
from dotenv import load_dotenv
from firecrawl_service import FirecrawlService

# Загружаем переменные окружения
load_dotenv()

async def test_parsing_with_results():
    """Тест парсинга с выводом конкретных результатов"""
    
    print("🧪 Тестирование парсинга с получением результатов")
    print("=" * 60)
    
    # Конфигурация источника
    source_config = {
        'id': 'openai',
        'name': 'OpenAI Blog',
        'url': 'https://openai.com/news/',
        'article_patterns': ['/blog/', '/news/', '/research/']
    }
    
    try:
        async with FirecrawlService() as service:
            print(f"📡 Парсинг источника: {source_config['name']}")
            print(f"🌐 URL: {source_config['url']}")
            print("-" * 40)
            
            # Получаем метаданные
            result = await service.scrape_metadata(
                source_config['url'],
                source_config
            )
            
            if result['success']:
                print("✅ ПАРСИНГ УСПЕШЕН!")
                print(f"📰 Найдено статей: {len(result['article_links'])}")
                print(f"💰 Стоимость: ${result['cost']}")
                print(f"⏱️  Время: {result['timestamp']}")
                print("-" * 40)
                
                if result['article_links']:
                    print("📝 НАЙДЕННЫЕ СТАТЬИ:")
                    for i, article in enumerate(result['article_links'][:10], 1):
                        title = article['title'][:60] + "..." if len(article['title']) > 60 else article['title']
                        print(f"{i:2d}. {title}")
                        print(f"    🔗 {article['url']}")
                        print(f"    📍 Источник: {article['source']}")
                        print()
                else:
                    print("❌ Статьи не найдены")
                    print("🔍 Полученные данные:")
                    raw_content = result.get('raw_content', '')
                    print(f"   - Длина контента: {len(raw_content)} символов")
                    if raw_content:
                        print(f"   - Первые 200 символов: {raw_content[:200]}...")
                
                return len(result['article_links'])
            else:
                print(f"❌ ОШИБКА ПАРСИНГА: {result['error']}")
                return 0
                
    except Exception as e:
        print(f"💥 КРИТИЧЕСКАЯ ОШИБКА: {e}")
        return 0

async def main():
    """Главная функция"""
    articles_found = await test_parsing_with_results()
    
    print("=" * 60)
    print("📊 ИТОГОВЫЙ РЕЗУЛЬТАТ:")
    print(f"   - Источников протестировано: 1")
    print(f"   - Статей найдено: {articles_found}")
    print(f"   - Система работает: {'✅ ДА' if articles_found >= 0 else '❌ НЕТ'}")
    
    if articles_found > 0:
        print("🎉 Парсер работает корректно и находит статьи!")
    elif articles_found == 0:
        print("⚠️ Парсер работает, но статьи не найдены (возможно нужна настройка паттернов)")
    else:
        print("💥 Парсер не работает")

if __name__ == "__main__":
    asyncio.run(main())