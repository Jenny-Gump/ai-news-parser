#!/usr/bin/env python3
"""
Прямое тестирование RSS лент для диагностики
"""
import feedparser
from datetime import datetime, timezone, timedelta
import json

def test_rss_feeds():
    """Тестирует RSS ленты напрямую"""
    
    # Загружаем sources.json
    with open('sources.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Дата отсечки - 29 июля
    cutoff_date = datetime(2025, 7, 29, tzinfo=timezone.utc)
    today = datetime.now(timezone.utc)
    
    results = []
    
    # Тестируем первые 10 RSS источников
    rss_sources = [(s['id'], s['name'], s['rss_url']) 
                   for s in data['sources'] 
                   if 'rss_url' in s and s['rss_url']][:10]
    
    print(f"Тестирование {len(rss_sources)} RSS лент...")
    print(f"Период: с {cutoff_date.date()} по {today.date()}\n")
    
    for source_id, name, rss_url in rss_sources:
        print(f"\n{'='*60}")
        print(f"Источник: {name} ({source_id})")
        print(f"RSS URL: {rss_url}")
        
        try:
            feed = feedparser.parse(rss_url)
            
            if feed.bozo:
                print(f"⚠️  Ошибка парсинга: {feed.bozo_exception}")
            
            total_entries = len(feed.entries)
            print(f"Всего записей в RSS: {total_entries}")
            
            recent_articles = []
            
            for entry in feed.entries[:5]:  # Проверяем первые 5
                # Извлекаем дату
                published = None
                if hasattr(entry, 'published_parsed') and entry.published_parsed:
                    published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                elif hasattr(entry, 'updated_parsed') and entry.updated_parsed:
                    published = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)
                
                if published and published >= cutoff_date:
                    recent_articles.append({
                        'title': entry.get('title', 'No title'),
                        'url': entry.get('link', ''),
                        'published': published.isoformat(),
                        'days_ago': (today - published).days
                    })
                
                # Показываем первые 3 статьи для диагностики
                if len(recent_articles) <= 3:
                    print(f"\n  Статья #{len(recent_articles)}:")
                    print(f"  Заголовок: {entry.get('title', 'No title')[:60]}...")
                    print(f"  URL: {entry.get('link', 'No URL')[:80]}...")
                    if published:
                        print(f"  Дата: {published.date()} ({(today - published).days} дней назад)")
                    else:
                        print(f"  Дата: НЕ НАЙДЕНА")
            
            print(f"\n📊 Статистика:")
            print(f"  • Статей после {cutoff_date.date()}: {len(recent_articles)}")
            
            if recent_articles:
                oldest = min(a['days_ago'] for a in recent_articles)
                newest = max(a['days_ago'] for a in recent_articles)
                print(f"  • Период статей: от {newest} до {oldest} дней назад")
            
            results.append({
                'source_id': source_id,
                'name': name,
                'total_entries': total_entries,
                'recent_count': len(recent_articles),
                'status': 'OK' if recent_articles else 'NO_RECENT',
                'sample_articles': recent_articles[:3]
            })
            
        except Exception as e:
            print(f"❌ Ошибка: {e}")
            results.append({
                'source_id': source_id,
                'name': name,
                'status': 'ERROR',
                'error': str(e)
            })
    
    # Сохраняем результаты
    with open('rss_test_results.json', 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    # Итоговая статистика
    print(f"\n{'='*60}")
    print("ИТОГОВАЯ СТАТИСТИКА:")
    print(f"{'='*60}")
    
    ok_sources = [r for r in results if r['status'] == 'OK']
    no_recent = [r for r in results if r['status'] == 'NO_RECENT']
    errors = [r for r in results if r['status'] == 'ERROR']
    
    print(f"✅ Источники со свежими статьями: {len(ok_sources)}")
    for s in ok_sources:
        print(f"   • {s['name']}: {s['recent_count']} статей")
    
    print(f"\n⚠️  Источники без свежих статей: {len(no_recent)}")
    for s in no_recent:
        print(f"   • {s['name']} (всего в RSS: {s['total_entries']})")
    
    if errors:
        print(f"\n❌ Источники с ошибками: {len(errors)}")
        for s in errors:
            print(f"   • {s['name']}: {s.get('error', 'Unknown error')}")

if __name__ == "__main__":
    test_rss_feeds()