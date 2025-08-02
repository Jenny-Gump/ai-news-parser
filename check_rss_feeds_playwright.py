#!/usr/bin/env python3
"""
Проверка RSS лент через Playwright
Проверяет актуальность RSS ссылок и наличие дат в постах
"""
import csv
import asyncio
import feedparser
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Tuple
import aiohttp
from urllib.parse import urlparse


async def check_rss_feed(session: aiohttp.ClientSession, name: str, url: str) -> Dict:
    """
    Проверяет RSS ленту
    
    Returns:
        Dict с результатами проверки
    """
    result = {
        'name': name,
        'url': url,
        'valid': False,
        'reason': 'Не проверено',
        'recent_content': False,
        'recent_info': '',
        'posts_with_dates': 0,
        'total_posts': 0,
        'latest_date': None
    }
    
    if not url or url.strip() == '':
        result['reason'] = 'Нет URL'
        return result
    
    try:
        # Загружаем RSS
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as response:
            if response.status != 200:
                result['reason'] = f'HTTP {response.status}'
                return result
            
            content = await response.text()
            
        # Парсим RSS
        feed = feedparser.parse(content)
        
        if feed.bozo:
            result['reason'] = f'Ошибка парсинга: {feed.bozo_exception}'
            return result
        
        # Проверяем, что это RSS/Atom
        if not hasattr(feed, 'entries') or len(feed.entries) == 0:
            result['reason'] = 'Нет записей в ленте'
            return result
        
        result['valid'] = True
        result['reason'] = 'RSS/Atom валидна'
        result['total_posts'] = len(feed.entries)
        
        # Проверяем даты
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=30)
        recent_count = 0
        latest_date = None
        
        for entry in feed.entries:
            # Ищем дату
            published = None
            
            if hasattr(entry, 'published_parsed') and entry.published_parsed:
                try:
                    published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                except:
                    pass
            elif hasattr(entry, 'updated_parsed') and entry.updated_parsed:
                try:
                    published = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)
                except:
                    pass
            
            if published:
                result['posts_with_dates'] += 1
                
                if latest_date is None or published > latest_date:
                    latest_date = published
                
                if published > cutoff_date:
                    recent_count += 1
        
        # Обновляем результаты
        if result['posts_with_dates'] > 0:
            result['latest_date'] = latest_date.strftime('%Y-%m-%d') if latest_date else None
            
            if recent_count > 0:
                result['recent_content'] = True
                result['recent_info'] = f"Найдено {recent_count} постов за последние 30 дней, последний от {result['latest_date']}"
            else:
                result['recent_info'] = f"Нет свежих постов. Последний от {result['latest_date']}"
        else:
            result['recent_info'] = "Нет постов с датами"
            
    except aiohttp.ClientError as e:
        result['reason'] = f'Ошибка сети: {str(e)}'
    except Exception as e:
        result['reason'] = f'Ошибка: {str(e)}'
    
    return result


async def check_feed_with_playwright(name: str, url: str) -> Dict:
    """
    Проверяет RSS ленту через Playwright (для сложных случаев)
    """
    # Используем MCP Playwright для проверки
    result = {
        'name': name,
        'url': url,
        'valid': False,
        'reason': 'Playwright проверка',
        'recent_content': False,
        'recent_info': '',
        'posts_with_dates': 0,
        'total_posts': 0,
        'latest_date': None
    }
    
    # Здесь мы будем использовать Playwright через MCP
    # Но сначала попробуем обычный метод
    return result


async def main():
    """Главная функция"""
    
    # Читаем существующий CSV
    existing_feeds = []
    with open('/Users/skynet/Desktop/rss.csv', 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            existing_feeds.append(row)
    
    print(f"Загружено {len(existing_feeds)} RSS лент для проверки")
    
    # Создаем сессию для проверок
    connector = aiohttp.TCPConnector(limit=5)  # Ограничиваем параллельные соединения
    async with aiohttp.ClientSession(connector=connector) as session:
        
        # Проверяем все ленты
        results = []
        for i, feed in enumerate(existing_feeds):
            print(f"\rПроверка {i+1}/{len(existing_feeds)}: {feed['name'][:30]}...", end='', flush=True)
            
            # Сначала пробуем обычный метод
            result = await check_rss_feed(session, feed['name'], feed['url'])
            
            # Если не удалось и это важный источник, можно попробовать Playwright
            # if not result['valid'] and feed['name'] in ['OpenAI', 'Google', 'Microsoft']:
            #     result = await check_feed_with_playwright(feed['name'], feed['url'])
            
            results.append(result)
            
            # Небольшая задержка между запросами
            await asyncio.sleep(0.5)
    
    print("\n\nПроверка завершена!")
    
    # Сохраняем обновленные результаты
    output_file = '/Users/skynet/Desktop/rss_updated.csv'
    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        fieldnames = ['name', 'url', 'valid', 'reason', 'recent_content', 'recent_info', 
                     'posts_with_dates', 'total_posts', 'latest_date']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    
    print(f"\nРезультаты сохранены в: {output_file}")
    
    # Статистика
    valid_count = sum(1 for r in results if r['valid'])
    recent_count = sum(1 for r in results if r['recent_content'])
    with_dates = sum(1 for r in results if r['posts_with_dates'] > 0)
    
    print(f"\nСтатистика:")
    print(f"- Всего проверено: {len(results)}")
    print(f"- Валидных RSS: {valid_count} ({valid_count/len(results)*100:.1f}%)")
    print(f"- С недавним контентом: {recent_count} ({recent_count/len(results)*100:.1f}%)")
    print(f"- С датами в постах: {with_dates} ({with_dates/len(results)*100:.1f}%)")
    
    # Топ-10 самых активных
    print(f"\nТоп-10 самых активных RSS:")
    sorted_results = sorted([r for r in results if r['valid'] and r['posts_with_dates'] > 0], 
                          key=lambda x: x['latest_date'] or '', reverse=True)
    
    for i, feed in enumerate(sorted_results[:10]):
        print(f"{i+1}. {feed['name']}: {feed['posts_with_dates']} постов с датами, последний {feed['latest_date']}")


if __name__ == "__main__":
    asyncio.run(main())