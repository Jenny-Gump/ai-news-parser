#!/usr/bin/env python3
"""
Обновление pending статей с контентом через Firecrawl Scrape API
"""
import asyncio
import sqlite3
from datetime import datetime, timezone
from rss_scrape_parser import RssScrapeParser
import hashlib

async def update_pending_articles():
    """Обновляет pending статьи"""
    
    # Подключаемся к БД
    conn = sqlite3.connect('data/ainews.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Получаем pending статьи
    cursor.execute("""
        SELECT article_id, source_id, url, title
        FROM articles
        WHERE content_status = 'pending'
        AND published_date >= '2025-07-29'
        ORDER BY published_date DESC
        LIMIT 20
    """)
    
    pending_articles = cursor.fetchall()
    print(f"Найдено {len(pending_articles)} pending статей")
    
    # Используем RSS парсер для Scrape API
    async with RssScrapeParser() as parser:
        updated = 0
        
        for article in pending_articles:
            print(f"\nОбрабатываем: {article['title'][:60]}...")
            print(f"URL: {article['url']}")
            
            # Парсим через Scrape API
            scraped_data = await parser.scrape_article(article['url'])
            
            if scraped_data and scraped_data['content']:
                content_size = len(scraped_data['content'])
                print(f"✅ Получен контент: {content_size} символов")
                
                # Обновляем статью
                cursor.execute("""
                    UPDATE articles 
                    SET content = ?,
                        content_status = 'completed',
                        parsed_at = ?,
                        content_error = NULL
                    WHERE article_id = ?
                """, (
                    scraped_data['content'],
                    datetime.now(timezone.utc).isoformat(),
                    article['article_id']
                ))
                
                updated += 1
            else:
                print(f"❌ Не удалось получить контент")
                
                # Обновляем статус на failed
                cursor.execute("""
                    UPDATE articles 
                    SET content_status = 'failed',
                        content_error = 'No content from Firecrawl',
                        parsed_at = ?
                    WHERE article_id = ?
                """, (
                    datetime.now(timezone.utc).isoformat(),
                    article['article_id']
                ))
            
            # Небольшая задержка
            await asyncio.sleep(2)
    
    # Сохраняем изменения
    conn.commit()
    
    print(f"\n✅ Обновлено {updated} статей")
    
    # Проверяем результаты
    cursor.execute("""
        SELECT 
            source_id,
            COUNT(*) as total,
            SUM(CASE WHEN content_status = 'completed' THEN 1 ELSE 0 END) as completed,
            SUM(CASE WHEN content_status = 'pending' THEN 1 ELSE 0 END) as pending,
            SUM(CASE WHEN content_status = 'failed' THEN 1 ELSE 0 END) as failed,
            AVG(CASE WHEN content IS NOT NULL THEN LENGTH(content) END) as avg_content_size
        FROM articles
        WHERE published_date >= '2025-07-29'
        GROUP BY source_id
        ORDER BY total DESC
    """)
    
    print("\n📊 Статистика по источникам:")
    print(f"{'Источник':<20} {'Всего':<8} {'Готово':<8} {'Ожидает':<8} {'Ошибка':<8} {'Ср.размер':<10}")
    print("-" * 70)
    
    for row in cursor.fetchall():
        print(f"{row['source_id']:<20} {row['total']:<8} {row['completed']:<8} {row['pending']:<8} {row['failed']:<8} {int(row['avg_content_size'] or 0):<10}")
    
    conn.close()

if __name__ == "__main__":
    asyncio.run(update_pending_articles())