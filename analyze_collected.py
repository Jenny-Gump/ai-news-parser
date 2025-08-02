#!/usr/bin/env python3
"""
Анализ собранных материалов после 29 июля 2025
"""
import json
from datetime import datetime
from database import Database
import sqlite3

def analyze_collected_data():
    """Анализирует собранные данные"""
    # Подключаемся напрямую к БД
    conn = sqlite3.connect('data/ainews.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    def execute_query(query):
        cursor.execute(query)
        return [dict(row) for row in cursor.fetchall()]
    
    # 1. Общая статистика
    total_query = """
    SELECT 
        COUNT(DISTINCT source_id) as sources_with_articles,
        COUNT(*) as total_articles,
        AVG(LENGTH(content)) as avg_content_length,
        MIN(LENGTH(content)) as min_content_length,
        MAX(LENGTH(content)) as max_content_length,
        COUNT(CASE WHEN content IS NULL OR LENGTH(content) < 100 THEN 1 END) as poor_quality_articles,
        COUNT(CASE WHEN content IS NOT NULL AND LENGTH(content) >= 100 THEN 1 END) as good_quality_articles
    FROM articles
    WHERE published_date >= '2025-07-29'
    """
    
    total_stats = execute_query(total_query)[0]
    
    # 2. Статистика по источникам
    source_query = """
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
        COUNT(CASE WHEN a.content IS NULL OR LENGTH(a.content) < 100 THEN 1 END) as poor_content_count,
        GROUP_CONCAT(SUBSTR(a.title, 1, 50) || '...', ' | ') as sample_titles
    FROM sources s
    LEFT JOIN articles a ON s.source_id = a.source_id 
        AND a.published_date >= '2025-07-29'
    GROUP BY s.source_id
    ORDER BY article_count DESC
    """
    
    source_results = execute_query(source_query)
    
    # 3. Источники без статей
    no_articles_query = """
    SELECT s.source_id, s.name, s.has_rss
    FROM sources s
    WHERE NOT EXISTS (
        SELECT 1 FROM articles a 
        WHERE a.source_id = s.source_id 
        AND a.published_date >= '2025-07-29'
    )
    ORDER BY s.name
    """
    
    no_articles = execute_query(no_articles_query)
    
    # 4. Примеры качественных статей
    good_samples_query = """
    SELECT 
        a.source_id,
        s.name as source_name,
        a.title,
        a.url,
        LENGTH(a.content) as content_length,
        a.published_date,
        SUBSTR(a.content, 1, 200) as content_preview
    FROM articles a
    JOIN sources s ON a.source_id = s.source_id
    WHERE a.published_date >= '2025-07-29'
        AND a.content IS NOT NULL 
        AND LENGTH(a.content) > 1000
    ORDER BY a.published_date DESC
    LIMIT 10
    """
    
    good_samples = execute_query(good_samples_query)
    
    # 5. Проблемные статьи
    bad_samples_query = """
    SELECT 
        a.source_id,
        s.name as source_name,
        a.title,
        a.url,
        LENGTH(a.content) as content_length,
        a.published_date
    FROM articles a
    JOIN sources s ON a.source_id = s.source_id
    WHERE a.published_date >= '2025-07-29'
        AND (a.content IS NULL OR LENGTH(a.content) < 100)
    LIMIT 10
    """
    
    bad_samples = execute_query(bad_samples_query)
    
    # Выводим отчет
    print("\n" + "="*80)
    print("АНАЛИЗ СОБРАННЫХ МАТЕРИАЛОВ ПОСЛЕ 29 ИЮЛЯ 2025")
    print("="*80)
    
    print(f"\n📊 ОБЩАЯ СТАТИСТИКА:")
    print(f"  • Источников с материалами: {total_stats['sources_with_articles']} из 48")
    print(f"  • Всего статей собрано: {total_stats['total_articles']}")
    print(f"  • Качественных статей (>100 символов): {total_stats['good_quality_articles']}")
    print(f"  • Некачественных статей: {total_stats['poor_quality_articles']}")
    if total_stats['avg_content_length']:
        print(f"  • Средний размер контента: {int(total_stats['avg_content_length'])} символов")
        print(f"  • Минимальный размер: {int(total_stats['min_content_length'])} символов")
        print(f"  • Максимальный размер: {int(total_stats['max_content_length'])} символов")
    
    print(f"\n📈 ТОП ИСТОЧНИКОВ ПО КОЛИЧЕСТВУ СТАТЕЙ:")
    sources_with_articles = [s for s in source_results if s['article_count'] and s['article_count'] > 0]
    for i, source in enumerate(sources_with_articles[:15]):
        rss_mark = "📡" if source['has_rss'] else "🌐"
        print(f"  {i+1:2d}. {rss_mark} {source['name']}: {source['article_count']} статей")
        if source['avg_content_length']:
            print(f"      Средний размер: {int(source['avg_content_length'])} символов")
        if source['sample_titles']:
            titles = source['sample_titles'].split(' | ')[:2]
            for title in titles:
                print(f"      • {title}")
    
    print(f"\n❌ ИСТОЧНИКИ БЕЗ МАТЕРИАЛОВ ({len(no_articles)} из 48):")
    rss_no_articles = [s for s in no_articles if s['has_rss']]
    crawl_no_articles = [s for s in no_articles if not s['has_rss']]
    
    print(f"\n  RSS источники без статей ({len(rss_no_articles)}):")
    for source in rss_no_articles[:10]:
        print(f"    • {source['name']} ({source['source_id']})")
    if len(rss_no_articles) > 10:
        print(f"    ... и еще {len(rss_no_articles) - 10}")
    
    print(f"\n  Crawl источники без статей ({len(crawl_no_articles)}):")
    for source in crawl_no_articles:
        print(f"    • {source['name']} ({source['source_id']})")
    
    print(f"\n✅ ПРИМЕРЫ КАЧЕСТВЕННЫХ СТАТЕЙ:")
    for i, article in enumerate(good_samples[:5]):
        print(f"\n  {i+1}. [{article['source_name']}] {article['title']}")
        print(f"     URL: {article['url'][:80]}...")
        print(f"     Размер: {article['content_length']} символов")
        print(f"     Дата: {article['published_date']}")
        preview = article['content_preview'].replace('\n', ' ')[:150]
        print(f"     Превью: {preview}...")
    
    if bad_samples:
        print(f"\n⚠️  ПРОБЛЕМНЫЕ СТАТЬИ (мало контента):")
        for article in bad_samples[:5]:
            print(f"  • [{article['source_name']}] {article['title'][:60]}...")
            print(f"    Размер: {article['content_length'] or 0} символов")
    
    # Сохраняем детальный отчет
    report = {
        'analysis_date': datetime.now().isoformat(),
        'period': 'After July 29, 2025',
        'total_statistics': {k: str(v) if v else None for k, v in total_stats.items()},
        'sources_with_articles': len(sources_with_articles),
        'sources_without_articles': len(no_articles),
        'top_sources': [
            {
                'source_id': s['source_id'],
                'name': s['name'],
                'article_count': s['article_count'],
                'avg_content_length': int(s['avg_content_length']) if s['avg_content_length'] else 0
            }
            for s in sources_with_articles[:20]
        ],
        'quality_samples': [
            {
                'source': article['source_name'],
                'title': article['title'],
                'content_length': article['content_length'],
                'published_date': str(article['published_date'])
            }
            for article in good_samples
        ]
    }
    
    with open('analysis_report.json', 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f"\n📄 Детальный отчет сохранен в analysis_report.json")
    
    conn.close()
    return total_stats, sources_with_articles, no_articles

if __name__ == "__main__":
    analyze_collected_data()