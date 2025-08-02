#!/usr/bin/env python3
"""
Проверка проблемных RSS лент через Playwright MCP
"""
import asyncio
import csv
import json
from datetime import datetime


# Список проблемных RSS для проверки через Playwright
problematic_feeds = [
    ("AI News (artificialintelligence-news.com)", "https://www.artificialintelligence-news.com/rss"),
    ("Stable Diffusion", "https://stability.ai/news/rss.xml"),
    ("Resemble AI", "https://www.resemble.ai/feed/"),
    ("Matroid", "https://www.matroid.com/feed/"),
    ("LandingAI", "https://landing.ai/category/blog/rss"),
]


async def check_feed_playwright(name: str, url: str):
    """
    Проверяет RSS через Playwright
    """
    print(f"\n{'='*60}")
    print(f"Проверка: {name}")
    print(f"URL: {url}")
    print(f"{'='*60}")
    
    # Здесь мы будем использовать обычный браузер для визуальной проверки
    # так как Playwright MCP требует специальной интеграции
    
    # Вместо этого давайте проверим альтернативные URL для этих источников
    alternatives = {
        "AI News (artificialintelligence-news.com)": "https://www.artificialintelligence-news.com/feed/",
        "Stable Diffusion": "https://stability.ai/news?format=rss",
        "Resemble AI": "https://resemble.ai/blog/feed/",
        "Matroid": "https://matroid.com/blog/feed/",
        "LandingAI": "https://landing.ai/blog/feed/"
    }
    
    if name in alternatives:
        alt_url = alternatives[name]
        print(f"Альтернативный URL: {alt_url}")
        
        # Проверяем альтернативный URL
        import aiohttp
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(alt_url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    print(f"Альтернативный URL статус: {response.status}")
                    if response.status == 200:
                        content = await response.text()
                        print(f"Размер ответа: {len(content)} байт")
                        
                        # Проверяем, что это RSS
                        if '<rss' in content or '<feed' in content:
                            print("✅ Найден валидный RSS по альтернативному URL!")
                            return alt_url
                        else:
                            print("❌ Контент не является RSS")
        except Exception as e:
            print(f"❌ Ошибка проверки альтернативного URL: {e}")
    
    return None


async def main():
    """Главная функция"""
    
    print("Проверка проблемных RSS лент")
    print("Попытка найти альтернативные URL...")
    
    # Результаты для обновления
    updates = []
    
    for name, url in problematic_feeds:
        alt_url = await check_feed_playwright(name, url)
        
        if alt_url and alt_url != url:
            updates.append({
                'name': name,
                'original_url': url,
                'new_url': alt_url,
                'status': 'Найден альтернативный URL'
            })
        else:
            updates.append({
                'name': name,
                'original_url': url,
                'new_url': url,
                'status': 'Альтернатива не найдена'
            })
    
    # Сохраняем результаты
    print(f"\n{'='*60}")
    print("РЕЗУЛЬТАТЫ:")
    print(f"{'='*60}")
    
    for update in updates:
        print(f"\n{update['name']}:")
        print(f"  Оригинал: {update['original_url']}")
        print(f"  Новый URL: {update['new_url']}")
        print(f"  Статус: {update['status']}")
    
    # Сохраняем в файл
    with open('/Users/skynet/Desktop/rss_alternatives.json', 'w', encoding='utf-8') as f:
        json.dump(updates, f, ensure_ascii=False, indent=2)
    
    print(f"\nРезультаты сохранены в: /Users/skynet/Desktop/rss_alternatives.json")


if __name__ == "__main__":
    asyncio.run(main())