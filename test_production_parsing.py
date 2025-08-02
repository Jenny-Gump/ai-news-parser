#!/usr/bin/env python3
"""
Production Parsing Test for AI News Parser
Tests the unified crawl system with real sources
"""
import asyncio
import time
from datetime import datetime
from unified_crawl_parser import UnifiedCrawlParser
from database import Database


async def test_production_parsing():
    """Test unified parser with multiple real sources"""
    print("🚀 ТЕСТИРОВАНИЕ ПРОДАКШЕН ПАРСИНГА")
    print("=" * 60)
    
    # Initialize
    parser = UnifiedCrawlParser()
    db = Database()
    
    # Test sources (known reliable sources)
    test_sources = [
        'anthropic',      # Anthropic News - should have fresh content
        'ars_technica_ai', # Ars Technica AI - tech news
        'azure_openai'    # Azure OpenAI - Microsoft AI blog
    ]
    
    print(f"Тестируемые источники: {test_sources}")
    print(f"Период: последние 30 дней")
    print()
    
    # Check DB before
    print("📊 СОСТОЯНИЕ БД ДО ПАРСИНГА:")
    articles_before = db.get_stats()['total_articles']
    print(f"Всего статей в БД: {articles_before}")
    
    # Get source statuses
    print("\n📋 СТАТУС ИСТОЧНИКОВ:")
    for source_id in test_sources:
        with db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT last_parsed FROM sources WHERE source_id = ?", 
                (source_id,)
            )
            result = cursor.fetchone()
            last_parsed = result[0] if result and result[0] else "никогда"
            print(f"  {source_id}: последний парсинг {last_parsed}")
    
    print("\n" + "=" * 60)
    print("🔄 ЗАПУСК ПАРСИНГА...")
    print("=" * 60)
    
    # Run parser
    start_time = time.time()
    results = await parser.parse_sources(
        source_ids=test_sources,
        days_back=30  # 30 дней назад - должны найти много статей
    )
    duration = time.time() - start_time
    
    print("\n" + "=" * 60)
    print("📊 РЕЗУЛЬТАТЫ ПАРСИНГА")
    print("=" * 60)
    
    # Overall results
    print(f"Обработано источников: {results['sources_processed']}")
    print(f"Успешных: {results['sources_successful']}")
    print(f"Неудачных: {results['sources_failed']}")
    print(f"Найдено статей: {results['total_articles_found']}")
    print(f"Сохранено статей: {results['total_articles_saved']}")
    print(f"Отфильтровано: {results.get('total_articles_filtered', 0)}")
    print(f"Время выполнения: {duration:.1f} секунд")
    
    # Per source results
    print("\n📋 РЕЗУЛЬТАТЫ ПО ИСТОЧНИКАМ:")
    for source_id, result in results['source_results'].items():
        print(f"\n  📰 {source_id}:")
        if result['success']:
            print(f"    ✅ Найдено: {result['articles_found']}")
            print(f"    💾 Сохранено: {result['articles_saved']}")
            print(f"    🔽 Отфильтровано: {result.get('articles_filtered', 0)}")
        else:
            print(f"    ❌ Ошибка: {result['error']}")
    
    # Check DB after
    print("\n📊 СОСТОЯНИЕ БД ПОСЛЕ ПАРСИНГА:")
    articles_after = db.get_stats()['total_articles']
    articles_added = articles_after - articles_before
    print(f"Всего статей в БД: {articles_after}")
    print(f"Добавлено новых статей: {articles_added}")
    
    # Show some saved articles
    if articles_added > 0:
        print("\n📄 ПРИМЕРЫ СОХРАНЕННЫХ СТАТЕЙ:")
        with db.get_connection() as conn:
            cursor = conn.execute("""
                SELECT title, source_id, published_date, 
                       LENGTH(content) as content_length,
                       content_status
                FROM articles 
                ORDER BY created_at DESC 
                LIMIT 5
            """)
            
            for i, row in enumerate(cursor.fetchall(), 1):
                print(f"\n  {i}. {row[0][:80]}...")
                print(f"     Источник: {row[1]}")
                print(f"     Дата: {row[2]}")
                print(f"     Контент: {row[3]} символов")
                print(f"     Статус: {row[4]}")
    
    # Validation check
    print("\n🔍 ПРОВЕРКА ВАЛИДАЦИИ:")
    with db.get_connection() as conn:
        cursor = conn.execute("""
            SELECT 
                COUNT(*) as total,
                COUNT(CASE WHEN content IS NOT NULL AND LENGTH(content) >= 500 THEN 1 END) as valid_content,
                COUNT(CASE WHEN published_date IS NOT NULL THEN 1 END) as valid_date,
                COUNT(CASE WHEN content_status = 'completed' THEN 1 END) as completed
            FROM articles 
            WHERE created_at > datetime('now', '-1 hour')
        """)
        
        stats = cursor.fetchone()
        if stats[0] > 0:
            print(f"  Всего новых статей: {stats[0]}")
            print(f"  С валидным контентом (500+ символов): {stats[1]} ({stats[1]/stats[0]*100:.1f}%)")
            print(f"  С датой публикации: {stats[2]} ({stats[2]/stats[0]*100:.1f}%)")
            print(f"  Со статусом 'completed': {stats[3]} ({stats[3]/stats[0]*100:.1f}%)")
        else:
            print("  Новых статей не найдено за последний час")
    
    print("\n" + "=" * 60)
    success_rate = (results['sources_successful'] / results['sources_processed'] * 100) if results['sources_processed'] > 0 else 0
    
    if success_rate >= 100 and articles_added > 0:
        print("🎉 ТЕСТ УСПЕШЕН! Система работает как планировалось!")
    elif success_rate >= 80:
        print("⚠️  ТЕСТ ЧАСТИЧНО УСПЕШЕН. Есть небольшие проблемы.")
    else:
        print("❌ ТЕСТ НЕУСПЕШЕН. Требуется диагностика.")
    
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_production_parsing())