#!/usr/bin/env python3
"""
Детальный анализ всех ошибок crawl системы
"""
import json
from collections import defaultdict

# Load test results
with open('crawl_test_results.json', 'r') as f:
    data = json.load(f)

# Load sources info
with open('sources.json', 'r') as f:
    sources_data = json.load(f)
    sources_dict = {s['id']: s for s in sources_data['sources']}

# Categorize errors
errors_by_type = defaultdict(list)
successful = []

for result in data['results']:
    source_id = result['source_id']
    source_info = sources_dict.get(source_id, {})
    
    if result['status'] == 'success':
        successful.append(source_id)
    else:
        error_code = result.get('error_code', 'unknown')
        error_msg = result.get('error', '')
        
        # Parse error details
        error_details = {
            'source_id': source_id,
            'source_name': source_info.get('name', 'Unknown'),
            'url': source_info.get('url', 'Unknown'),
            'error_code': error_code,
            'error_message': error_msg
        }
        
        # Extract specific error reason
        if error_code == 400:
            if 'URL depth exceeds' in error_msg:
                error_details['reason'] = 'URL_DEPTH_EXCEEDS'
            else:
                error_details['reason'] = 'BAD_REQUEST_OTHER'
        elif error_code == 429:
            error_details['reason'] = 'RATE_LIMIT'
        elif error_code == 502:
            error_details['reason'] = 'GATEWAY_ERROR'
        else:
            error_details['reason'] = 'OTHER'
        
        errors_by_type[error_code].append(error_details)

# Generate detailed report
print("# 📋 ДЕТАЛЬНЫЙ АНАЛИЗ ОШИБОК CRAWL СИСТЕМЫ")
print(f"\n**Дата анализа**: 2025-08-01")
print(f"**Всего источников**: {len(data['results'])}")
print(f"**Успешно**: {len(successful)} ({len(successful)/len(data['results'])*100:.1f}%)")
print(f"**С ошибками**: {len(data['results']) - len(successful)} ({(len(data['results']) - len(successful))/len(data['results'])*100:.1f}%)")

# Detailed error breakdown
print("\n## 🔴 ДЕТАЛЬНЫЙ РАЗБОР ОШИБОК\n")

# 400 Bad Request errors
if 400 in errors_by_type:
    print("### ❌ 400 Bad Request Errors")
    print(f"**Количество**: {len(errors_by_type[400])}")
    print("\n| Источник | URL | Причина |")
    print("|----------|-----|---------|")
    
    for error in sorted(errors_by_type[400], key=lambda x: x['source_id']):
        source_id = error['source_id']
        url = error['url']
        reason = error['reason']
        
        # Shorten URL for readability
        if len(url) > 60:
            url = url[:57] + "..."
        
        print(f"| {source_id} | {url} | {reason} |")

# 429 Rate Limit errors
if 429 in errors_by_type:
    print("\n### ⛔ 429 Rate Limit Errors")
    print(f"**Количество**: {len(errors_by_type[429])}")
    print("\n**Затронутые источники** (сгруппированы по домену):")
    
    # Group by domain
    by_domain = defaultdict(list)
    for error in errors_by_type[429]:
        url = error['url']
        domain = url.split('/')[2] if '/' in url else url
        by_domain[domain].append(error['source_id'])
    
    for domain, sources in sorted(by_domain.items()):
        print(f"\n**{domain}**:")
        for source in sorted(sources):
            print(f"- {source}")

# 502 Gateway errors
if 502 in errors_by_type:
    print("\n### 💥 502 Gateway Errors")
    print(f"**Количество**: {len(errors_by_type[502])}")
    print("\n| Источник | URL |")
    print("|----------|-----|")
    
    for error in errors_by_type[502]:
        print(f"| {error['source_id']} | {error['url']} |")

# Recommendations by source
print("\n## 🔧 РЕКОМЕНДАЦИИ ПО ИСПРАВЛЕНИЮ\n")

print("### Источники с некорректными URL (требуют обновления):\n")

# Check 400 errors for URL issues
url_issues = []
for error in errors_by_type.get(400, []):
    if error['reason'] == 'URL_DEPTH_EXCEEDS':
        url_issues.append(error)

if url_issues:
    print("| Источник | Текущий URL | Проблема | Рекомендация |")
    print("|----------|-------------|----------|--------------|")
    
    for error in sorted(url_issues, key=lambda x: x['source_id'])[:20]:  # First 20
        source_id = error['source_id']
        url = error['url']
        
        # Analyze URL pattern
        if '/en/' in url and '/artificial-intelligence/' in url:
            recommendation = "Найти страницу блога/новостей"
        elif url.endswith('.aspx'):
            recommendation = "Обновить на актуальный блог"
        elif 'docs.' in url or 'documentation' in url:
            recommendation = "Заменить на блог/новости"
        else:
            recommendation = "Проверить наличие списка статей"
        
        # Shorten URL
        if len(url) > 40:
            url = url[:37] + "..."
        
        print(f"| {source_id} | {url} | URL depth exceeds | {recommendation} |")

# Summary
print("\n## 📊 ИТОГОВЫЕ ВЫВОДЫ\n")

print("### Группировка проблем:")
print(f"1. **Rate Limiting (429)**: {len(errors_by_type.get(429, []))} источников")
print(f"2. **Некорректные URL (400)**: {len(errors_by_type.get(400, []))} источников")
print(f"3. **Gateway Errors (502)**: {len(errors_by_type.get(502, []))} источников")

print("\n### Приоритетные действия:")
print("1. **Исправить URL** для 36 источников с 400 ошибками")
print("2. **Снизить нагрузку** для избежания rate limiting")
print("3. **Добавить retry** для временных ошибок")

# Save detailed results
detailed_results = {
    'analysis_date': '2025-08-01',
    'total_sources': len(data['results']),
    'successful': len(successful),
    'failed': len(data['results']) - len(successful),
    'errors_by_type': {
        str(code): [
            {
                'source_id': e['source_id'],
                'source_name': e['source_name'],
                'url': e['url'],
                'reason': e['reason']
            }
            for e in errors
        ]
        for code, errors in errors_by_type.items()
    }
}

with open('detailed_error_analysis.json', 'w') as f:
    json.dump(detailed_results, f, indent=2)

print("\n\n💾 Детальные результаты сохранены в detailed_error_analysis.json")