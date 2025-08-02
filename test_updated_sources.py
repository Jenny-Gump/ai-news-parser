import subprocess
import json

# Источники которые обновили
updated_sources = ['academiaedu', 'ai_business', 'airiti_inc', 'aleph_alpha', 'alibaba_damo']

# Загружаем все источники
with open('sources.json', 'r') as f:
    all_sources = json.load(f)

# Находим индексы обновленных источников
test_indices = []
for i, source in enumerate(all_sources):
    if source['id'] in updated_sources:
        test_indices.append(i + 1)  # +1 так как индексация начинается с 1

print(f"Тестируем обновленные источники: {test_indices}")

# Запускаем тест только для обновленных источников
for idx in test_indices:
    source = all_sources[idx - 1]
    print(f"\n{'='*60}")
    print(f"Testing source #{idx}: {source['name']}")
    print(f"URL: {source['url']}")
    print(f"Container: {source['selectors']['container']}")
    print('='*60)
    
    # Запускаем парсер для одного источника
    result = subprocess.run(
        ['python3', 'main.py', '--phase1', '--source-index', str(idx)],
        capture_output=True,
        text=True
    )
    
    # Ищем информацию о найденных статьях
    for line in result.stdout.split('\n'):
        if 'Found' in line and 'new articles' in line:
            print(f"✓ {line.strip()}")
        elif 'No articles found' in line:
            print(f"✗ {line.strip()}")
        elif 'Saved article:' in line:
            print(f"  → {line.strip()}")