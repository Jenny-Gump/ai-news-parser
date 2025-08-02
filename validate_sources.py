import json
import asyncio
from playwright.async_api import async_playwright

async def check_source(source):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        try:
            response = await page.goto(source['url'], timeout=10000)
            status = response.status if response else 0
            title = await page.title()
            
            # Проверяем соответствие
            is_ai_related = any(keyword in title.lower() 
                for keyword in ['ai', 'artificial', 'intelligence', 'machine learning', 'tech'])
            
            return {
                'id': source['id'],
                'name': source['name'],
                'url': source['url'],
                'status': status,
                'title': title,
                'is_ai_related': is_ai_related,
                'needs_fix': not is_ai_related or status != 200
            }
        except Exception as e:
            return {
                'id': source['id'],
                'name': source['name'],
                'url': source['url'],
                'error': str(e),
                'needs_fix': True
            }
        finally:
            await browser.close()

async def main():
    with open('sources.json', 'r') as f:
        sources = json.load(f)
    
    print(f"Проверка {len(sources)} источников...")
    
    problematic = []
    for i, source in enumerate(sources):
        print(f"[{i+1}/{len(sources)}] Проверяю {source['name']}...")
        result = await check_source(source)
        
        if result.get('needs_fix'):
            problematic.append(result)
            print(f"  ❌ Требует исправления!")
    
    # Сохраняем отчёт
    with open('problematic_sources.json', 'w') as f:
        json.dump(problematic, f, indent=2)
    
    print(f"\n✅ Проверка завершена")
    print(f"❌ Проблемных источников: {len(problematic)}")
    print(f"📄 Отчёт сохранён в problematic_sources.json")

asyncio.run(main())