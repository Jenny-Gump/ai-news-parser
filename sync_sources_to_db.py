#!/usr/bin/env python3
"""
Синхронизация источников из sources.json в базу данных
"""
from database import Database
from unified_config import UnifiedConfig

def sync_sources():
    # Инициализация
    db = Database('data/ainews.db')
    config = UnifiedConfig()
    
    print(f'Загружаем {len(config.scraping_sources)} источников в БД...')
    
    with db.get_connection() as conn:
        cursor = conn.cursor()
        
        for source in config.scraping_sources:
            try:
                cursor.execute('''
                    INSERT OR REPLACE INTO sources (source_id, name, url, type, has_rss)
                    VALUES (?, ?, ?, ?, ?)
                ''', (source['id'], source['name'], source['url'], 'web', 0))
                print(f'✅ {source["id"]}')
            except Exception as e:
                print(f'❌ {source["id"]}: {e}')
        
        # Проверяем результат
        cursor.execute("SELECT COUNT(*) FROM sources")
        count = cursor.fetchone()[0]
        print(f'\nВсего загружено источников в БД: {count}')
        
        # Проверяем несколько примеров
        cursor.execute("SELECT source_id, name FROM sources LIMIT 5")
        print("\nПримеры загруженных источников:")
        for row in cursor.fetchall():
            print(f"  - {row[0]}: {row[1]}")

if __name__ == "__main__":
    sync_sources()