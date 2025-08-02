#!/usr/bin/env python3
"""
Парсинг оставшихся источников со свежими статьями
"""
import asyncio
import json
from rss_scrape_parser import RssScrapeParser

async def parse_remaining():
    """Парсит источники которые еще не обработаны"""
    
    # Загружаем результаты проверки
    with open('rss_check_results.json', 'r', encoding='utf-8') as f:
        results = json.load(f)
    
    # Источники со свежими статьями
    fresh_sources = [r['source_id'] for r in results if r.get('fresh_articles', 0) > 0]
    
    # Уже обработанные
    processed = ['openai', 'google_ai', 'google_deepmind', 'amazon_ai', 'nvidia_edge_ai', 'hugging_face']
    
    # Нужно обработать
    to_process = [s for s in fresh_sources if s not in processed]
    
    # Убираем дубликаты
    to_process = [s for s in to_process if s not in ['openai_blog', 'google_ai_blog', 'deepmind_blog']]
    
    print(f"Нужно обработать {len(to_process)} источников:")
    for s in to_process:
        print(f"  - {s}")
    
    # Запускаем парсер
    async with RssScrapeParser() as parser:
        parser.batch_size = 5
        parser.min_content_size = 100
        
        # Обрабатываем по одному для контроля
        for source_id in to_process:
            print(f"\n{'='*60}")
            print(f"Обрабатываем: {source_id}")
            print('='*60)
            
            try:
                stats = await parser.run(
                    days_back=4,
                    source_ids=[source_id]
                )
                
                print(f"Результат: RSS={stats['total_rss_articles']}, "
                      f"Спарсено={stats['total_scraped']}, "
                      f"Сохранено={stats['total_saved']}")
                
            except Exception as e:
                print(f"Ошибка: {e}")
            
            # Небольшая задержка между источниками
            await asyncio.sleep(2)

if __name__ == "__main__":
    asyncio.run(parse_remaining())