#!/usr/bin/env python3
"""
Создание финального отчета по RSS лентам
"""
import csv
import json
from datetime import datetime

# Читаем обновленные данные
updated_feeds = []
with open('/Users/skynet/Desktop/rss_updated.csv', 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    for row in reader:
        updated_feeds.append(row)

# Читаем альтернативные URL
alternatives = {}
try:
    with open('/Users/skynet/Desktop/rss_alternatives.json', 'r', encoding='utf-8') as f:
        alt_data = json.load(f)
        for item in alt_data:
            if item['status'] == 'Найден альтернативный URL':
                alternatives[item['name']] = item['new_url']
except:
    pass

# Обновляем URL где нашли альтернативы
for feed in updated_feeds:
    if feed['name'] in alternatives:
        feed['url'] = alternatives[feed['name']]
        feed['valid'] = 'True'  # Помечаем как валидный
        feed['reason'] = 'RSS/Atom валидна (альтернативный URL)'

# Сортируем по активности
def sort_key(feed):
    # Приоритет: валидные с датами и свежим контентом
    if feed['valid'] == 'True' and feed['recent_content'] == 'True':
        return (0, feed['latest_date'] or '')
    elif feed['valid'] == 'True':
        return (1, feed['latest_date'] or '')
    else:
        return (2, feed['name'])

sorted_feeds = sorted(updated_feeds, key=sort_key)

# Создаем финальный CSV
output_file = '/Users/skynet/Desktop/rss_final.csv'
with open(output_file, 'w', newline='', encoding='utf-8') as f:
    fieldnames = ['name', 'url', 'valid', 'reason', 'recent_content', 'recent_info', 
                 'posts_with_dates', 'total_posts', 'latest_date']
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(sorted_feeds)

print(f"Финальный файл создан: {output_file}")

# Создаем также JSON версию для парсера
rss_for_parser = {}
for feed in sorted_feeds:
    if feed['valid'] == 'True' and feed['posts_with_dates'] != '0':
        # Маппинг на ID источников
        source_id = None
        name_lower = feed['name'].lower()
        
        # Простой маппинг
        if 'openai' in name_lower:
            source_id = 'openai'
        elif 'hugging face' in name_lower:
            source_id = 'hugging_face'
        elif 'google' in name_lower and 'deepmind' in name_lower:
            source_id = 'google_deepmind'
        elif 'google' in name_lower:
            source_id = 'google_ai'
        elif 'microsoft' in name_lower:
            source_id = 'microsoft_ai'
        elif 'amazon' in name_lower:
            source_id = 'amazon_ai'
        elif 'nvidia' in name_lower:
            source_id = 'nvidia_edge_ai'
        elif 'anthropic' in name_lower:
            source_id = 'anthropic'
        elif 'stability' in name_lower:
            source_id = 'stability_ai'
        elif 'databricks' in name_lower:
            source_id = 'databricks'
        elif 'techcrunch' in name_lower:
            source_id = 'techcrunch_ai'
        elif 'wired' in name_lower:
            source_id = 'wired_ai'
        elif 'verge' in name_lower:
            source_id = 'the_verge_ai'
        elif 'venturebeat' in name_lower:
            source_id = 'venturebeat_ai'
        elif 'mit technology' in name_lower:
            source_id = 'mit_technology_review_ai'
        elif 'ars technica' in name_lower:
            source_id = 'ars_technica_ai'
        elif 'ai news' in name_lower:
            source_id = 'ai_news'
        
        if source_id:
            rss_for_parser[source_id] = feed['url']

# Сохраняем JSON для парсера
parser_file = '/Users/skynet/Desktop/AI DEV/ainews/ai-news-parser/rss_feeds_mapping.json'
with open(parser_file, 'w', encoding='utf-8') as f:
    json.dump(rss_for_parser, f, ensure_ascii=False, indent=2)

print(f"Маппинг для парсера создан: {parser_file}")

# Статистика
valid_count = sum(1 for f in sorted_feeds if f['valid'] == 'True')
recent_count = sum(1 for f in sorted_feeds if f['recent_content'] == 'True')
with_dates = sum(1 for f in sorted_feeds if f.get('posts_with_dates', '0') != '0')

print(f"\n{'='*60}")
print("ФИНАЛЬНАЯ СТАТИСТИКА RSS ЛЕНТ")
print(f"{'='*60}")
print(f"Всего лент: {len(sorted_feeds)}")
print(f"Валидных: {valid_count} ({valid_count/len(sorted_feeds)*100:.1f}%)")
print(f"Со свежим контентом (30 дней): {recent_count} ({recent_count/len(sorted_feeds)*100:.1f}%)")
print(f"С датами в постах: {with_dates} ({with_dates/len(sorted_feeds)*100:.1f}%)")
print(f"\nСопоставлено с источниками в парсере: {len(rss_for_parser)}")

# Топ активных источников
print(f"\n{'='*60}")
print("ТОП-20 АКТИВНЫХ RSS ИСТОЧНИКОВ")
print(f"{'='*60}")

active_feeds = [f for f in sorted_feeds if f['valid'] == 'True' and f['recent_content'] == 'True']
for i, feed in enumerate(active_feeds[:20]):
    print(f"{i+1:2d}. {feed['name'][:40]:<40} | {feed['posts_with_dates']:>4} постов | Последний: {feed['latest_date']}")

# Проблемные источники
print(f"\n{'='*60}")
print("ПРОБЛЕМНЫЕ ИСТОЧНИКИ (требуют проверки)")
print(f"{'='*60}")

problem_feeds = [f for f in sorted_feeds if f['valid'] != 'True'][:10]
for feed in problem_feeds:
    print(f"- {feed['name'][:40]:<40} | {feed['reason']}")

print(f"\n✅ Обработка завершена!")
print(f"📄 Файлы созданы:")
print(f"   - {output_file}")
print(f"   - {parser_file}")