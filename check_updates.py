#!/usr/bin/env python3
import json

with open('sources_fixed.json', 'r') as f:
    sources = json.load(f)
    
# Подсчет статистики
total = len(sources)
custom = sum(1 for s in sources if 'selector_detection' in s and 'custom' in s.get('selector_detection', ''))
universal = sum(1 for s in sources if 'selector_detection' in s and 'universal' in s.get('selector_detection', ''))
pending = sum(1 for s in sources if s.get('validation_status') == 'pending')

print(f'Всего источников: {total}')
print(f'С кастомными селекторами: {custom}')
print(f'С универсальными селекторами: {universal}')
print(f'Ожидают валидации: {pending}')

# Проверим какие источники НЕ были исправлены
not_fixed = []
for s in sources:
    if s.get('last_updated') != '2025-07-30':
        not_fixed.append(s['id'])
        
print(f'\nНе обновлено источников: {len(not_fixed)}')
if not_fixed:
    print('Необновленные источники:')
    for nf in not_fixed:
        print(f'  - {nf}')

# Проверим источники с кастомными селекторами
print('\nИсточники с кастомными селекторами:')
for s in sources:
    if 'selector_detection' in s and 'custom' in s.get('selector_detection', ''):
        print(f'  - {s["id"]}: {s["selector_detection"]}')