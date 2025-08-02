#!/usr/bin/env python3
"""
Проверка соответствия названий источников и их URL
"""
import json
from urllib.parse import urlparse
from database import Database
import re

def normalize_name(name):
    """Нормализует название для сравнения"""
    # Убираем спецсимволы и приводим к нижнему регистру
    name = name.lower()
    name = re.sub(r'[^a-z0-9\s]', '', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name

def extract_domain_keywords(url):
    """Извлекает ключевые слова из домена"""
    parsed = urlparse(url)
    domain = parsed.netloc.lower()
    
    # Убираем www. и расширения доменов
    domain = domain.replace('www.', '')
    domain = re.sub(r'\.(com|org|net|io|ai|co|edu|gov|mil|ru|cn|uk|de|fr|jp|kr).*$', '', domain)
    
    # Разбиваем по точкам и дефисам
    parts = re.split(r'[.-]', domain)
    
    return [p for p in parts if len(p) > 2]  # Фильтруем короткие части

def check_name_url_match(name, url):
    """Проверяет соответствие названия и URL"""
    normalized_name = normalize_name(name)
    domain_keywords = extract_domain_keywords(url)
    
    # Проверяем, есть ли хотя бы одно ключевое слово из домена в названии
    for keyword in domain_keywords:
        if keyword in normalized_name:
            return True, f"Match found: '{keyword}'"
    
    # Проверяем обратно - есть ли слова из названия в домене
    name_words = normalized_name.split()
    significant_words = [w for w in name_words if len(w) > 3]  # Игнорируем короткие слова
    
    for word in significant_words:
        for keyword in domain_keywords:
            if word in keyword or keyword in word:
                return True, f"Partial match: '{word}' ~ '{keyword}'"
    
    return False, f"No match: name='{normalized_name}' vs domain keywords={domain_keywords}"

def main():
    db = Database()
    
    # Получаем все источники
    sources = db.get_sources()
    
    print(f"Проверка {len(sources)} источников...\n")
    
    mismatches = []
    telegram_sources = []
    suspicious_urls = []
    
    for source in sources:
        source_id = source['source_id']
        name = source['name']
        url = source['url']
        
        # Проверка на Telegram
        if 't.me/' in url or 'telegram' in url.lower():
            telegram_sources.append(source)
            continue
        
        # Проверка на подозрительные URL (слишком общие)
        parsed = urlparse(url)
        if parsed.netloc in ['www.google.com', 'www.microsoft.com', 'www.amazon.com', 'www.facebook.com']:
            if '/blog' not in url and '/news' not in url and '/ai' not in url:
                suspicious_urls.append(source)
        
        # Проверка соответствия названия и URL
        match, reason = check_name_url_match(name, url)
        
        if not match:
            mismatches.append({
                'source': source,
                'reason': reason
            })
    
    # Вывод результатов
    print("=" * 80)
    print(f"TELEGRAM ИСТОЧНИКИ (надо удалить): {len(telegram_sources)}")
    print("=" * 80)
    for s in telegram_sources:
        print(f"- {s['source_id']}: {s['name']} -> {s['url']}")
    
    print("\n" + "=" * 80)
    print(f"ПОДОЗРИТЕЛЬНЫЕ URL (слишком общие): {len(suspicious_urls)}")
    print("=" * 80)
    for s in suspicious_urls:
        print(f"- {s['source_id']}: {s['name']} -> {s['url']}")
    
    print("\n" + "=" * 80)
    print(f"НЕСООТВЕТСТВИЯ НАЗВАНИЙ И URL: {len(mismatches)}")
    print("=" * 80)
    
    # Группируем несоответствия по степени критичности
    critical_mismatches = []
    moderate_mismatches = []
    
    for m in mismatches:
        source = m['source']
        # Если в URL есть другое известное название AI компании/сервиса
        url_lower = source['url'].lower()
        known_ai_services = ['openai', 'anthropic', 'google', 'microsoft', 'hugging', 'deepmind', 
                            'databricks', 'cohere', 'mistral', 'stability', 'nvidia', 'meta']
        
        is_critical = False
        for service in known_ai_services:
            if service in url_lower and service not in source['name'].lower():
                is_critical = True
                break
        
        if is_critical:
            critical_mismatches.append(m)
        else:
            moderate_mismatches.append(m)
    
    print(f"\nКРИТИЧНЫЕ НЕСООТВЕТСТВИЯ: {len(critical_mismatches)}")
    print("-" * 80)
    for m in critical_mismatches[:20]:  # Показываем первые 20
        s = m['source']
        print(f"{s['source_id']}: {s['name']} -> {s['url']}")
        print(f"  Причина: {m['reason']}")
    
    if len(critical_mismatches) > 20:
        print(f"\n... и еще {len(critical_mismatches) - 20} критичных несоответствий")
    
    # Сохраняем полный отчет
    report = {
        'total_sources': len(sources),
        'telegram_sources': [s['source_id'] for s in telegram_sources],
        'suspicious_urls': [{'id': s['source_id'], 'url': s['url']} for s in suspicious_urls],
        'critical_mismatches': [
            {
                'source_id': m['source']['source_id'],
                'name': m['source']['name'],
                'url': m['source']['url'],
                'reason': m['reason']
            } for m in critical_mismatches
        ],
        'moderate_mismatches': [
            {
                'source_id': m['source']['source_id'],
                'name': m['source']['name'],
                'url': m['source']['url'],
                'reason': m['reason']
            } for m in moderate_mismatches
        ]
    }
    
    with open('sources_mismatch_report.json', 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f"\n✅ Полный отчет сохранен в sources_mismatch_report.json")
    print(f"\nИТОГО:")
    print(f"- Telegram источников: {len(telegram_sources)}")
    print(f"- Подозрительных URL: {len(suspicious_urls)}")
    print(f"- Критичных несоответствий: {len(critical_mismatches)}")
    print(f"- Умеренных несоответствий: {len(moderate_mismatches)}")

if __name__ == "__main__":
    main()