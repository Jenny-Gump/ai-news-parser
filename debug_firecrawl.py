#\!/usr/bin/env python3
"""
Отладка Firecrawl API для проблемных сайтов
"""
import os
import asyncio
import aiohttp
from dotenv import load_dotenv
import json

load_dotenv()

async def test_firecrawl_scrape():
    """Тестирует Firecrawl Scrape API на проблемных URL"""
    
    api_key = os.getenv('FIRECRAWL_API_KEY')
    if not api_key:
        print("❌ FIRECRAWL_API_KEY не найден\!")
        return
    
    # Проблемные URL из наших тестов
    test_urls = [
        {
            'source': 'OpenAI',
            'url': 'https://openai.com/index/figma-david-kossnick'
        },
        {
            'source': 'Hugging Face', 
            'url': 'https://huggingface.co/blog/gradio-vton-mcp'
        },
        {
            'source': 'VentureBeat (работает)',
            'url': 'https://venturebeat.com/ai/openai-removes-chatgpt-feature-after-private-conversations-leak-to-google-search/'
        }
    ]
    
    async with aiohttp.ClientSession() as session:
        for test in test_urls:
            print(f"\n{'='*60}")
            print(f"Тестируем: {test['source']}")
            print(f"URL: {test['url']}")
            print("="*60)
            
            # Параметры как в нашем парсере
            params = {
                'url': test['url'],
                'formats': ['markdown', 'html'],
                'onlyMainContent': True
            }
            
            headers = {
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            }
            
            try:
                async with session.post(
                    'https://api.firecrawl.dev/v1/scrape',
                    json=params,
                    headers=headers
                ) as response:
                    
                    print(f"HTTP Status: {response.status}")
                    
                    if response.status == 200:
                        result = await response.json()
                        
                        if result.get('success'):
                            data = result.get('data', {})
                            markdown = data.get('markdown', '')
                            html = data.get('html', '')
                            metadata = data.get('metadata', {})
                            
                            print(f"✅ Success: {result.get('success')}")
                            print(f"Credits used: {result.get('creditsUsed')}")
                            print(f"Markdown length: {len(markdown)} символов")
                            print(f"HTML length: {len(html)} символов")
                            
                            if markdown:
                                print(f"\nПервые 500 символов markdown:")
                                print(markdown[:500])
                            else:
                                print("⚠️  Markdown ПУСТОЙ\!")
                                
                            if metadata:
                                print(f"\nМетаданные:")
                                print(json.dumps(metadata, indent=2, ensure_ascii=False)[:300])
                                
                            # Сохраняем полный ответ для анализа
                            filename = f"debug_{test['source'].replace(' ', '_').lower()}_response.json"
                            with open(filename, 'w', encoding='utf-8') as f:
                                json.dump(result, f, ensure_ascii=False, indent=2)
                            print(f"\n💾 Полный ответ сохранен в {filename}")
                        else:
                            print(f"❌ Ошибка: {result.get('error')}")
                    else:
                        error = await response.text()
                        print(f"❌ HTTP Error: {error[:500]}")
                        
            except Exception as e:
                print(f"❌ Exception: {e}")

if __name__ == "__main__":
    asyncio.run(test_firecrawl_scrape())
EOF < /dev/null