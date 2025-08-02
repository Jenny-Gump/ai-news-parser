#!/usr/bin/env python3
"""
Полная синхронизация источников из sources.json в базу данных
Удаляет старые источники и добавляет только актуальные
"""
import json
from database import Database

def clean_sync_sources():
    # Загружаем актуальные источники
    with open('sources.json', 'r') as f:
        data = json.load(f)
    
    sources = data['sources']
    print(f'Загружено {len(sources)} источников из sources.json')
    
    # Инициализация БД
    db = Database('data/ainews.db')
    
    with db.get_connection() as conn:
        cursor = conn.cursor()
        
        # Сначала получаем список источников в БД
        cursor.execute("SELECT source_id FROM sources")
        db_sources = [row[0] for row in cursor.fetchall()]
        print(f'В БД найдено {len(db_sources)} источников')
        
        # Создаем список ID из sources.json
        json_source_ids = [source['id'] for source in sources]
        print(f'В sources.json найдено {len(json_source_ids)} источников')
        
        # Находим источники для удаления
        to_remove = [sid for sid in db_sources if sid not in json_source_ids]
        print(f'К удалению: {len(to_remove)} источников')
        
        # Удаляем старые источники
        for source_id in to_remove:
            cursor.execute("DELETE FROM sources WHERE source_id = ?", (source_id,))
            print(f'🗑️ Удален: {source_id}')
        
        # Добавляем/обновляем актуальные источники
        print(f'\\nДобавляем/обновляем {len(sources)} источников...')
        for source in sources:
            try:
                cursor.execute('''
                    INSERT OR REPLACE INTO sources (source_id, name, url, type, has_rss)
                    VALUES (?, ?, ?, ?, ?)
                ''', (source['id'], source['name'], source['url'], 'web', 1))
                print(f'✅ {source["id"]}')
            except Exception as e:
                print(f'❌ {source["id"]}: {e}')
        
        # Проверяем результат
        cursor.execute("SELECT COUNT(*) FROM sources")
        final_count = cursor.fetchone()[0]
        print(f'\\nИтого источников в БД: {final_count}')
        
        # Показываем источники с RSS
        cursor.execute("SELECT source_id, name FROM sources WHERE has_rss = 1 ORDER BY source_id")
        rss_sources = cursor.fetchall()
        print(f'\\nИсточники с RSS ({len(rss_sources)}):')
        for source_id, name in rss_sources[:10]:  # Показываем первые 10
            print(f'  - {source_id}: {name}')
        if len(rss_sources) > 10:
            print(f'  ... и еще {len(rss_sources) - 10}')

if __name__ == '__main__':
    clean_sync_sources()