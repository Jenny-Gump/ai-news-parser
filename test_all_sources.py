#!/usr/bin/env python3
"""
Тестирование сбора новостей со всех источников после 29 июля 2025
"""
import asyncio
import json
from datetime import datetime, timezone, timedelta
from database import Database
from rss_scrape_parser import RssScrapeParser
from unified_crawl_parser import UnifiedCrawlParser
from centralized_logging import get_logger
import os

logger = get_logger('test_all_sources')

async def test_rss_sources():
    """Тестирует RSS источники"""
    logger.info("Starting RSS sources test...")
    
    # Получаем список RSS источников
    with open('sources.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    rss_sources = [s['id'] for s in data['sources'] if 'rss_url' in s and s['rss_url']]
    crawl_sources = [s['id'] for s in data['sources'] if 'rss_url' not in s or not s['rss_url']]
    
    logger.info(f"Found {len(rss_sources)} RSS sources and {len(crawl_sources)} crawl-only sources")
    
    # Запускаем RSS парсер
    async with RssScrapeParser() as parser:
        # Уменьшаем размер батча для тестирования
        parser.batch_size = 5
        parser.min_content_size = 100  # Минимальный размер для тестирования
        
        stats = await parser.run(
            days_back=4,  # С 29 июля (сегодня 2 августа)
            source_ids=rss_sources
        )
        
    return stats, rss_sources, crawl_sources

async def test_crawl_sources(crawl_sources):
    """Тестирует Crawl источники"""
    logger.info(f"Testing {len(crawl_sources)} crawl-only sources...")
    
    parser = UnifiedCrawlParser()
    results = {}
    
    for source_id in crawl_sources:
        logger.info(f"Testing crawl source: {source_id}")
        try:
            stats = await parser.process_source(source_id, days_back=4)
            results[source_id] = stats
        except Exception as e:
            logger.error(f"Error processing {source_id}: {e}")
            results[source_id] = {'error': str(e)}
    
    return results

def analyze_collected_data():
    """Анализирует собранные данные"""
    db = Database()
    
    # Получаем статистику по источникам
    query = """
    SELECT 
        s.source_id,
        s.name,
        s.has_rss,
        COUNT(a.article_id) as article_count,
        MIN(a.published_date) as earliest_date,
        MAX(a.published_date) as latest_date,
        AVG(LENGTH(a.content)) as avg_content_length,
        MIN(LENGTH(a.content)) as min_content_length,
        MAX(LENGTH(a.content)) as max_content_length,
        COUNT(CASE WHEN a.content IS NULL OR LENGTH(a.content) < 100 THEN 1 END) as poor_content_count
    FROM sources s
    LEFT JOIN articles a ON s.source_id = a.source_id 
        AND a.published_date >= date('2025-07-29')
    GROUP BY s.source_id
    ORDER BY article_count DESC
    """
    
    results = db.execute_query(query)
    
    # Общая статистика
    total_query = """
    SELECT 
        COUNT(DISTINCT source_id) as sources_with_articles,
        COUNT(*) as total_articles,
        AVG(LENGTH(content)) as avg_content_length,
        COUNT(CASE WHEN content IS NULL OR LENGTH(content) < 100 THEN 1 END) as poor_quality_articles
    FROM articles
    WHERE published_date >= date('2025-07-29')
    """
    
    total_stats = db.execute_query(total_query)[0]
    
    # Примеры статей
    sample_query = """
    SELECT 
        source_id,
        title,
        url,
        LENGTH(content) as content_length,
        published_date
    FROM articles
    WHERE published_date >= date('2025-07-29')
        AND content IS NOT NULL 
        AND LENGTH(content) > 100
    ORDER BY published_date DESC
    LIMIT 20
    """
    
    samples = db.execute_query(sample_query)
    
    return results, total_stats, samples

async def main():
    """Главная функция тестирования"""
    logger.info("Starting comprehensive source testing...")
    
    # Тестируем RSS источники
    rss_stats, rss_sources, crawl_sources = await test_rss_sources()
    
    # Небольшая пауза
    await asyncio.sleep(5)
    
    # Тестируем Crawl источники
    crawl_stats = await test_crawl_sources(crawl_sources)
    
    # Анализируем результаты
    source_results, total_stats, samples = analyze_collected_data()
    
    # Создаем отчет
    report = {
        'test_date': datetime.now(timezone.utc).isoformat(),
        'period': 'After July 29, 2025',
        'rss_parser_stats': rss_stats,
        'crawl_sources_tested': len(crawl_sources),
        'crawl_results': crawl_stats,
        'source_statistics': source_results,
        'total_statistics': total_stats,
        'sample_articles': samples
    }
    
    # Сохраняем отчет
    with open('test_results.json', 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2, default=str)
    
    # Выводим краткую статистику
    print("\n" + "="*60)
    print("РЕЗУЛЬТАТЫ ТЕСТИРОВАНИЯ ВСЕХ ИСТОЧНИКОВ")
    print("="*60)
    print(f"Период: после 29 июля 2025")
    print(f"RSS источников: {len(rss_sources)}")
    print(f"Crawl источников: {len(crawl_sources)}")
    print(f"\nRSS парсер:")
    print(f"  - Обработано источников: {rss_stats['sources_processed']}")
    print(f"  - Найдено в RSS: {rss_stats['total_rss_articles']}")
    print(f"  - Успешно спарсено: {rss_stats['total_scraped']}")
    print(f"  - Сохранено в БД: {rss_stats['total_saved']}")
    
    if total_stats:
        print(f"\nОбщая статистика БД:")
        print(f"  - Источников с материалами: {total_stats['sources_with_articles']}")
        print(f"  - Всего статей: {total_stats['total_articles']}")
        print(f"  - Средний размер контента: {int(total_stats['avg_content_length'] or 0)} символов")
        print(f"  - Некачественных статей: {total_stats['poor_quality_articles']}")
    
    print("\nТоп-10 источников по количеству статей:")
    for i, source in enumerate(source_results[:10]):
        if source['article_count'] > 0:
            print(f"  {i+1}. {source['name']}: {source['article_count']} статей, "
                  f"ср. размер: {int(source['avg_content_length'] or 0)} символов")
    
    print("\nПримеры собранных статей:")
    for i, article in enumerate(samples[:5]):
        print(f"  {i+1}. [{article['source_id']}] {article['title'][:60]}...")
        print(f"     Размер: {article['content_length']} символов, Дата: {article['published_date']}")
    
    print(f"\n✅ Полный отчет сохранен в test_results.json")

if __name__ == "__main__":
    asyncio.run(main())