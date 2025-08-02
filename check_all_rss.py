#!/usr/bin/env python3
"""
Быстрая проверка ВСЕХ RSS источников
"""
import json
import feedparser
from datetime import datetime, timezone, timedelta
import asyncio
import aiohttp

async def check_rss_async():
    """Асинхронная проверка всех RSS"""
    
    # Загружаем источники
    with open('sources.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Фильтруем только RSS источники
    rss_sources = [(s['id'], s['name'], s.get('rss_url', '')) 
                   for s in data['sources'] 
                   if s.get('rss_url')]
    
    print(f"Проверяем {len(rss_sources)} RSS источников...")
    
    cutoff_date = datetime(2025, 7, 29, tzinfo=timezone.utc)
    
    results = []
    
    async with aiohttp.ClientSession() as session:
        for source_id, name, rss_url in rss_sources:
            try:
                async with session.get(rss_url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status == 200:
                        content = await response.text()
                        feed = feedparser.parse(content)
                        
                        # Считаем свежие статьи
                        fresh_count = 0
                        latest_date = None
                        
                        for entry in feed.entries[:20]:  # Проверяем первые 20
                            published = None
                            if hasattr(entry, 'published_parsed') and entry.published_parsed:
                                published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                            elif hasattr(entry, 'updated_parsed') and entry.updated_parsed:
                                published = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)
                            
                            if published and published >= cutoff_date:
                                fresh_count += 1
                                if not latest_date or published > latest_date:
                                    latest_date = published
                        
                        status = "✅" if fresh_count > 0 else "⚠️"
                        print(f"{status} {source_id}: {fresh_count} свежих статей")
                        
                        results.append({
                            'source_id': source_id,
                            'name': name,
                            'fresh_articles': fresh_count,
                            'latest_date': latest_date.isoformat() if latest_date else None,
                            'total_entries': len(feed.entries),
                            'status': 'OK'
                        })
                    else:
                        print(f"❌ {source_id}: HTTP {response.status}")
                        results.append({
                            'source_id': source_id,
                            'name': name,
                            'status': f'HTTP_{response.status}'
                        })
                        
            except asyncio.TimeoutError:
                print(f"⏱️ {source_id}: Timeout")
                results.append({
                    'source_id': source_id,
                    'name': name,
                    'status': 'TIMEOUT'
                })
            except Exception as e:
                print(f"❌ {source_id}: {str(e)[:50]}")
                results.append({
                    'source_id': source_id,
                    'name': name,
                    'status': 'ERROR',
                    'error': str(e)[:100]
                })
    
    # Статистика
    print(f"\n{'='*60}")
    print("ИТОГИ:")
    print(f"{'='*60}")
    
    with_fresh = [r for r in results if r.get('fresh_articles', 0) > 0]
    no_fresh = [r for r in results if r.get('status') == 'OK' and r.get('fresh_articles', 0) == 0]
    errors = [r for r in results if r.get('status') not in ['OK', None]]
    
    print(f"✅ Источники со свежими статьями: {len(with_fresh)}")
    for r in sorted(with_fresh, key=lambda x: x['fresh_articles'], reverse=True)[:20]:
        print(f"   {r['source_id']}: {r['fresh_articles']} статей")
    
    print(f"\n⚠️ Источники без свежих статей: {len(no_fresh)}")
    
    print(f"\n❌ Проблемные источники: {len(errors)}")
    for r in errors[:10]:
        print(f"   {r['source_id']}: {r['status']}")
    
    # Сохраняем результаты
    with open('rss_check_results.json', 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    return results

if __name__ == "__main__":
    asyncio.run(check_rss_async())