#!/usr/bin/env python3
"""
Очищает sources.json от селекторов, оставляя только базовую информацию
"""
import json

# Загружаем текущий sources.json
with open('sources.json', 'r', encoding='utf-8') as f:
    sources = json.load(f)

# Создаем чистую версию только с базовой информацией
clean_sources = []
for source in sources:
    clean_sources.append({
        'id': source['id'],
        'name': source['name'],
        'url': source['url']
    })

# Сохраняем резервную копию
with open('sources_with_selectors_backup.json', 'w', encoding='utf-8') as f:
    json.dump(sources, f, ensure_ascii=False, indent=2)

# Перезаписываем sources.json чистой версией
with open('sources.json', 'w', encoding='utf-8') as f:
    json.dump(clean_sources, f, ensure_ascii=False, indent=2)

print(f"✅ Очищено {len(clean_sources)} источников")
print("📁 Резервная копия сохранена в sources_with_selectors_backup.json")
print("📁 sources.json теперь содержит только id, name, url")