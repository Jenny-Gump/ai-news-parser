#!/usr/bin/env python3
"""
Тест Crawl API - что именно он возвращает для новостного сайта
"""
import asyncio
import os
import json
from datetime import datetime
import aiohttp
from dotenv import load_dotenv

load_dotenv()

async def test_crawl_full_data():
    api_key = os.getenv('FIRECRAWL_API_KEY')
    if not api_key:
        print("ERROR: FIRECRAWL_API_KEY not found")
        return
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    # Тестируем на VentureBeat AI section
    test_url = "https://venturebeat.com/ai/"
    
    print(f"\n{'='*80}")
    print(f"ТЕСТ CRAWL API - ПОЛНАЯ ВЫГРУЗКА")
    print(f"URL: {test_url}")
    print('='*80)
    
    async with aiohttp.ClientSession() as session:
        # Запускаем Crawl с полными параметрами
        crawl_params = {
            'url': test_url,
            'limit': 10,  # Ограничим для теста
            'maxDepth': 2,
            'scrapeOptions': {
                'formats': ['markdown', 'html', 'links'],  # Все форматы
                'onlyMainContent': True
            }
        }
        
        try:
            print("\nЗапускаем Crawl...")
            async with session.post(
                'https://api.firecrawl.dev/v1/crawl',
                headers=headers,
                json=crawl_params,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                result = await response.json()
                
                if response.status == 200 and result.get('success'):
                    crawl_id = result.get('id')
                    print(f"Crawl ID: {crawl_id}")
                    
                    # Ждем результаты
                    print("Ожидаем 15 секунд...")
                    await asyncio.sleep(15)
                    
                    # Получаем результаты
                    async with session.get(
                        f'https://api.firecrawl.dev/v1/crawl/{crawl_id}',
                        headers={'Authorization': f'Bearer {api_key}'},
                        timeout=aiohttp.ClientTimeout(total=60)
                    ) as status_response:
                        crawl_data = await status_response.json()
                        
                        print(f"\nСтатус: {crawl_data.get('status')}")
                        
                        if 'data' in crawl_data:
                            articles = crawl_data['data']
                            print(f"Получено статей: {len(articles)}")
                            
                            # Детальный анализ первых 3 статей
                            for i, article in enumerate(articles[:3]):
                                print(f"\n{'='*60}")
                                print(f"СТАТЬЯ {i+1}")
                                print('='*60)
                                
                                # URL
                                url = article.get('url') or article.get('metadata', {}).get('sourceURL')
                                print(f"\n📍 URL: {url}")
                                
                                # Метаданные
                                metadata = article.get('metadata', {})
                                
                                # Заголовок
                                title = metadata.get('title') or metadata.get('ogTitle')
                                print(f"\n📰 ЗАГОЛОВОК: {title}")
                                
                                # Описание
                                description = metadata.get('description') or metadata.get('ogDescription')
                                if description:
                                    print(f"\n📝 ОПИСАНИЕ: {description[:200]}...")
                                
                                # Даты
                                print(f"\n📅 ДАТЫ:")
                                date_fields = {
                                    'publishedTime': metadata.get('publishedTime'),
                                    'modifiedTime': metadata.get('modifiedTime'),
                                    'article:published_time': metadata.get('article:published_time'),
                                    'datePublished': metadata.get('datePublished')
                                }
                                for field, value in date_fields.items():
                                    if value:
                                        print(f"  - {field}: {value}")
                                
                                # Автор
                                author = metadata.get('author') or metadata.get('article:author')
                                if author:
                                    print(f"\n✍️ АВТОР: {author}")
                                
                                # Картинки
                                print(f"\n🖼️ КАРТИНКИ:")
                                og_image = metadata.get('ogImage') or metadata.get('image')
                                if og_image:
                                    print(f"  - OG Image: {og_image}")
                                
                                # Проверяем links на картинки
                                links = article.get('links', [])
                                image_links = [l for l in links if any(ext in l for ext in ['.jpg', '.png', '.jpeg', '.webp'])]
                                if image_links:
                                    print(f"  - Найдено картинок в контенте: {len(image_links)}")
                                    for img in image_links[:3]:
                                        print(f"    • {img}")
                                
                                # Контент
                                markdown = article.get('markdown', '')
                                html = article.get('html', '')
                                print(f"\n📄 КОНТЕНТ:")
                                print(f"  - Markdown: {len(markdown)} символов")
                                print(f"  - HTML: {len(html)} символов")
                                
                                if markdown:
                                    print(f"\n📖 НАЧАЛО КОНТЕНТА:")
                                    print(markdown[:500] + "...")
                            
                            # Общая статистика
                            print(f"\n\n{'='*60}")
                            print("ОБЩАЯ СТАТИСТИКА")
                            print('='*60)
                            
                            with_dates = sum(1 for a in articles if a.get('metadata', {}).get('publishedTime'))
                            with_content = sum(1 for a in articles if a.get('markdown'))
                            with_images = sum(1 for a in articles if a.get('metadata', {}).get('ogImage'))
                            
                            print(f"✅ Статей с датами: {with_dates}/{len(articles)}")
                            print(f"✅ Статей с контентом: {with_content}/{len(articles)}")
                            print(f"✅ Статей с картинками: {with_images}/{len(articles)}")
                            
                            print(f"\n💡 ВЫВОД:")
                            if with_dates == len(articles) and with_content == len(articles):
                                print("Crawl возвращает ВСЕ необходимые данные!")
                                print("✅ URL ✅ Контент ✅ Даты ✅ Заголовки ✅ Описания ✅ Картинки")
                            else:
                                print("⚠️ Некоторые данные отсутствуют")
                        
                        elif crawl_data.get('status') == 'crawling':
                            print("\nCrawl еще выполняется, попробуйте позже")
                
                else:
                    print(f"Ошибка: {result}")
                    
        except Exception as e:
            print(f"Exception: {type(e).__name__}: {str(e)}")

if __name__ == "__main__":
    asyncio.run(test_crawl_full_data())