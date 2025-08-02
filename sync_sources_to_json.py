#!/usr/bin/env python3
"""
Синхронизирует исправленные источники из базы данных обратно в sources.json
"""
import json
from database import Database

def main():
    db = Database()
    
    print("📥 Загружаем источники из базы данных...")
    
    # Получаем все источники из БД
    with db.get_connection() as conn:
        cursor = conn.execute("""
            SELECT source_id, name, url 
            FROM sources 
            ORDER BY source_id
        """)
        
        db_sources = []
        for row in cursor.fetchall():
            source_id, name, url = row
            db_sources.append({
                "id": source_id,
                "name": name,
                "url": url
            })
    
    print(f"✅ Загружено {len(db_sources)} источников из БД")
    
    # Создаем резервную копию
    print("\n📋 Создаем резервную копию sources.json...")
    try:
        with open('sources.json', 'r', encoding='utf-8') as f:
            old_data = json.load(f)
        
        with open('sources_backup_before_sync.json', 'w', encoding='utf-8') as f:
            json.dump(old_data, f, ensure_ascii=False, indent=2)
        
        print("✅ Резервная копия сохранена в sources_backup_before_sync.json")
    except Exception as e:
        print(f"⚠️  Не удалось создать резервную копию: {e}")
    
    # Записываем обновленные данные
    print("\n💾 Записываем обновленные источники в sources.json...")
    
    new_data = {
        "sources": db_sources
    }
    
    with open('sources.json', 'w', encoding='utf-8') as f:
        json.dump(new_data, f, ensure_ascii=False, indent=2)
    
    print("✅ Файл sources.json успешно обновлен!")
    
    # Показываем изменения
    print("\n📊 Изменения:")
    print(f"- Было источников: {len(old_data.get('sources', []))}")
    print(f"- Стало источников: {len(db_sources)}")
    
    # Проверяем удаленные источники
    old_ids = {s['id'] for s in old_data.get('sources', [])}
    new_ids = {s['id'] for s in db_sources}
    deleted_ids = old_ids - new_ids
    
    if deleted_ids:
        print(f"\n❌ Удаленные источники: {', '.join(deleted_ids)}")
    
    # Проверяем измененные URL
    old_sources_dict = {s['id']: s for s in old_data.get('sources', [])}
    changed_urls = []
    
    for source in db_sources:
        old_source = old_sources_dict.get(source['id'])
        if old_source and old_source['url'] != source['url']:
            changed_urls.append({
                'id': source['id'],
                'old_url': old_source['url'],
                'new_url': source['url']
            })
    
    if changed_urls:
        print(f"\n🔄 Измененные URL ({len(changed_urls)}):")
        for change in changed_urls[:10]:  # Показываем первые 10
            print(f"   {change['id']}: {change['old_url']} -> {change['new_url']}")
        
        if len(changed_urls) > 10:
            print(f"   ... и еще {len(changed_urls) - 10} изменений")

if __name__ == "__main__":
    main()