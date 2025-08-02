#!/usr/bin/env python3
"""
Quick test of unified crawl parser
"""
import asyncio
from unified_crawl_parser import UnifiedCrawlParser
from database import Database

async def quick_test():
    print("🚀 БЫСТРЫЙ ТЕСТ ЕДИНОЙ СИСТЕМЫ")
    print("=" * 50)
    
    parser = UnifiedCrawlParser()
    db = Database()
    
    # Test with one reliable source
    test_source = 'anthropic'
    
    print(f"Тестируем источник: {test_source}")
    print("Период: последние 30 дней")
    
    # Check articles before
    articles_before = db.get_stats()['total_articles']
    print(f"Статей в БД до теста: {articles_before}")
    
    # Run parser
    results = await parser.parse_sources(
        source_ids=[test_source],
        days_back=30
    )
    
    print("\n📊 РЕЗУЛЬТАТЫ:")
    print(f"Найдено статей: {results['total_articles_found']}")
    print(f"Сохранено статей: {results['total_articles_saved']}")
    print(f"Успех: {results['sources_successful']}/{results['sources_processed']}")
    
    # Check what was saved
    articles_after = db.get_stats()['total_articles']
    articles_added = articles_after - articles_before
    print(f"Добавлено в БД: {articles_added}")
    
    # Show details of source result
    if test_source in results['source_results']:
        result = results['source_results'][test_source]
        print(f"\n📋 ДЕТАЛИ {test_source.upper()}:")
        if result['success']:
            print(f"  ✅ Успех")
            print(f"  📄 Найдено статей: {result['articles_found']}")
            print(f"  💾 Сохранено: {result['articles_saved']}")
            print(f"  🔽 Отфильтровано: {result.get('articles_filtered', 0)}")
        else:
            print(f"  ❌ Ошибка: {result['error']}")
    
    # Check newest articles
    if articles_added > 0:
        print(f"\n📰 ПОСЛЕДНИЕ {min(3, articles_added)} СТАТЬИ:")
        with db.get_connection() as conn:
            cursor = conn.execute("""
                SELECT title, LENGTH(content) as content_len, published_date, content_status
                FROM articles 
                ORDER BY created_at DESC 
                LIMIT 3
            """)
            for i, row in enumerate(cursor.fetchall(), 1):
                print(f"  {i}. {row[0][:60]}...")
                print(f"     Контент: {row[1]} символов, Статус: {row[3]}")
                print(f"     Дата: {row[2]}")
    
    # Validation check
    print(f"\n🔍 ВАЛИДАЦИЯ (статьи за час):")
    with db.get_connection() as conn:
        cursor = conn.execute("""
            SELECT 
                COUNT(*) as total,
                AVG(LENGTH(content)) as avg_content_len,
                COUNT(CASE WHEN LENGTH(content) >= 500 THEN 1 END) as valid_content
            FROM articles 
            WHERE created_at > datetime('now', '-1 hour')
        """)
        stats = cursor.fetchone()
        if stats[0] > 0:
            print(f"  Новых статей: {stats[0]}")
            print(f"  Средняя длина контента: {stats[1]:.0f} символов")
            print(f"  Прошли валидацию (500+ символов): {stats[2]}/{stats[0]}")
        else:
            print("  Новых статей за час нет")
    
    print("\n" + "=" * 50)
    if results['sources_successful'] > 0:
        print("✅ БЫСТРЫЙ ТЕСТ УСПЕШЕН!")
    else:
        print("❌ БЫСТРЫЙ ТЕСТ НЕУСПЕШЕН!")
    print("=" * 50)

if __name__ == "__main__":
    asyncio.run(quick_test())