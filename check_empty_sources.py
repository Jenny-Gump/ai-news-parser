#!/usr/bin/env python3
"""
Скрипт для анализа источников со статусом 'empty' в базе данных.
Проверяет доступность URL, актуальность селекторов и наличие контента.
"""

import asyncio
import sqlite3
import json
from playwright.async_api import async_playwright
import re
from datetime import datetime
from typing import Dict, List, Tuple

# Цвета для терминала
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    BOLD = '\033[1m'
    END = '\033[0m'

async def analyze_empty_source(page, source: Dict) -> Dict:
    """Анализирует один источник"""
    result = {
        'source_id': source['source_id'],
        'name': source['name'],
        'url': source['url'],
        'status': 'unknown',
        'issues': [],
        'recommendations': [],
        'found_content': False,
        'best_selectors': None
    }
    
    try:
        print(f"\n{Colors.BLUE}{'='*70}{Colors.END}")
        print(f"{Colors.BOLD}Analyzing: {source['name']}{Colors.END}")
        print(f"URL: {source['url']}")
        print(f"Current selectors: {source['selectors'][:100]}...")
        
        # Загружаем страницу
        response = await page.goto(source['url'], timeout=30000, wait_until='networkidle')
        await page.wait_for_timeout(2000)
        
        # Проверяем статус ответа
        if response.status >= 400:
            result['status'] = 'error'
            result['issues'].append(f'HTTP {response.status} error')
            print(f"{Colors.RED}❌ HTTP {response.status} error{Colors.END}")
            return result
        
        # Проверяем редиректы
        final_url = page.url
        if final_url != source['url']:
            result['issues'].append(f'Redirected to: {final_url}')
            result['recommendations'].append(f'Update URL to: {final_url}')
            print(f"{Colors.YELLOW}⚠️  Redirected to: {final_url}{Colors.END}")
        
        # Получаем весь текст страницы
        all_text = await page.evaluate('() => document.body.innerText || ""')
        
        # Проверяем наличие AI-контента
        ai_keywords = ['AI', 'artificial intelligence', 'machine learning', 'deep learning', 
                      'neural', 'GPT', 'LLM', 'model', 'algorithm', 'data science', 
                      'computer vision', 'NLP', 'robotics', 'automation']
        
        found_keywords = []
        for keyword in ai_keywords:
            if keyword.lower() in all_text.lower():
                found_keywords.append(keyword)
        
        if found_keywords:
            print(f"{Colors.GREEN}✅ Found AI keywords: {', '.join(found_keywords[:5])}{Colors.END}")
            result['found_content'] = True
        else:
            result['issues'].append('No AI-related content found')
            print(f"{Colors.YELLOW}⚠️  No AI-related content found{Colors.END}")
        
        # Проверяем текущие селекторы
        if source['selectors']:
            selectors = json.loads(source['selectors'])
            container_selector = selectors.get('container', '')
            
            if container_selector:
                count = await page.locator(container_selector).count()
                print(f"\nCurrent container selector: {container_selector}")
                print(f"Found {count} elements")
                
                if count == 0:
                    result['issues'].append('Current container selector returns 0 elements')
                    print(f"{Colors.RED}❌ Current selectors not working{Colors.END}")
        
        # Пробуем разные стратегии поиска контента
        print(f"\n{Colors.BOLD}Testing different selector strategies:{Colors.END}")
        
        strategies = [
            {
                'name': 'Article tags',
                'container': 'article',
                'title': 'h1, h2, h3',
                'link': 'a[href]',
                'date': 'time, [datetime]'
            },
            {
                'name': 'Blog post classes',
                'container': '[class*="post"], [class*="article"], [class*="blog"]',
                'title': 'h1, h2, h3, [class*="title"]',
                'link': 'a[href]',
                'date': '[class*="date"], time'
            },
            {
                'name': 'Card layout',
                'container': '[class*="card"]:has(a), [class*="item"]:has(a)',
                'title': 'h2, h3, h4, [class*="title"]',
                'link': 'a[href]',
                'date': '[class*="date"], time'
            },
            {
                'name': 'List items',
                'container': 'li:has(h2):has(a), li:has(h3):has(a)',
                'title': 'h2, h3',
                'link': 'a[href]',
                'date': 'time, [class*="date"]'
            },
            {
                'name': 'Main content sections',
                'container': 'main article, [role="main"] article, #content article',
                'title': 'h1, h2',
                'link': 'a[href]',
                'date': 'time'
            }
        ]
        
        best_strategy = None
        best_count = 0
        
        for strategy in strategies:
            try:
                count = await page.locator(strategy['container']).count()
                if count > 0:
                    print(f"\n{strategy['name']}: Found {count} containers")
                    
                    # Проверяем качество контейнеров
                    valid_containers = 0
                    sample_data = []
                    
                    for i in range(min(3, count)):
                        container = page.locator(strategy['container']).nth(i)
                        
                        # Проверяем наличие всех элементов
                        has_title = await container.locator(strategy['title']).count() > 0
                        has_link = await container.locator(strategy['link']).count() > 0
                        
                        if has_title and has_link:
                            valid_containers += 1
                            
                            try:
                                title = await container.locator(strategy['title']).first.text_content()
                                link = await container.locator(strategy['link']).first.get_attribute('href')
                                
                                # Проверяем дату
                                date_text = None
                                if await container.locator(strategy['date']).count() > 0:
                                    date_text = await container.locator(strategy['date']).first.text_content()
                                
                                sample_data.append({
                                    'title': (title or '').strip()[:60],
                                    'link': link,
                                    'date': date_text
                                })
                                
                                print(f"  ✓ Sample {i+1}: {sample_data[-1]['title']}")
                                if date_text:
                                    print(f"    Date: {date_text}")
                            except:
                                pass
                    
                    if valid_containers > best_count:
                        best_count = valid_containers
                        best_strategy = {
                            **strategy,
                            'valid_count': valid_containers,
                            'samples': sample_data
                        }
            except Exception as e:
                print(f"  Error testing {strategy['name']}: {e}")
        
        if best_strategy and best_count > 0:
            result['status'] = 'fixable'
            result['best_selectors'] = {
                'container': best_strategy['container'],
                'title': best_strategy['title'],
                'link': best_strategy['link'],
                'date': best_strategy.get('date', 'time, [class*="date"]'),
                'description': '.excerpt, .summary, p',
                'image': 'img',
                'category': '[class*="category"], [class*="tag"]'
            }
            result['recommendations'].append(f"Use {best_strategy['name']} strategy with {best_count} valid items found")
            
            print(f"\n{Colors.GREEN}✅ Best strategy: {best_strategy['name']}{Colors.END}")
            print(f"Found {best_count} valid articles")
            print(f"Recommended selectors:")
            print(json.dumps(result['best_selectors'], indent=2))
        else:
            result['status'] = 'no_content'
            result['issues'].append('No suitable content structure found')
            print(f"\n{Colors.RED}❌ No suitable content found{Colors.END}")
            
            # Дополнительная проверка - может это не новостной сайт
            if not found_keywords:
                result['recommendations'].append('Consider removing - may not be an AI news source')
        
    except Exception as e:
        result['status'] = 'error'
        result['issues'].append(f'Error: {str(e)}')
        print(f"{Colors.RED}❌ Error: {e}{Colors.END}")
    
    return result

async def check_empty_sources(limit: int = 10):
    """Основная функция проверки источников"""
    
    # Подключаемся к БД
    conn = sqlite3.connect('/Users/skynet/Desktop/AI DEV/ainews/ai-news-parser/data/ainews.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Получаем случайные источники со статусом empty
    cursor.execute("""
        SELECT source_id, name, url, selectors 
        FROM sources 
        WHERE last_status = 'empty'
        ORDER BY RANDOM()
        LIMIT ?
    """, (limit,))
    
    sources = [dict(row) for row in cursor.fetchall()]
    
    print(f"{Colors.BOLD}Found {len(sources)} sources to check{Colors.END}")
    
    # Запускаем браузер
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            viewport={'width': 1920, 'height': 1080}
        )
        page = await context.new_page()
        
        # Анализируем каждый источник
        results = []
        for source in sources:
            result = await analyze_empty_source(page, source)
            results.append(result)
        
        await browser.close()
    
    # Сохраняем результаты
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_file = f'/Users/skynet/Desktop/AI DEV/ainews/ai-news-parser/empty_sources_analysis_{timestamp}.json'
    
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    # Выводим итоговую статистику
    print(f"\n{Colors.BOLD}{'='*70}{Colors.END}")
    print(f"{Colors.BOLD}Analysis Summary:{Colors.END}")
    print(f"Total analyzed: {len(results)}")
    
    status_counts = {}
    for r in results:
        status = r['status']
        status_counts[status] = status_counts.get(status, 0) + 1
    
    for status, count in status_counts.items():
        color = Colors.GREEN if status == 'fixable' else Colors.RED if status == 'error' else Colors.YELLOW
        print(f"{color}{status}: {count}{Colors.END}")
    
    print(f"\nReport saved to: {report_file}")
    
    # Показываем источники, которые можно исправить
    fixable = [r for r in results if r['status'] == 'fixable']
    if fixable:
        print(f"\n{Colors.GREEN}Sources that can be fixed:{Colors.END}")
        for r in fixable:
            print(f"- {r['name']}: {r['url']}")
    
    conn.close()

if __name__ == "__main__":
    print(f"{Colors.BOLD}Empty Sources Analyzer{Colors.END}")
    print("This script will check random sources with 'empty' status")
    print("and try to find working selectors for them.\n")
    
    asyncio.run(check_empty_sources(limit=10))