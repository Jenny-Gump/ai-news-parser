#!/usr/bin/env python3
"""
Тест Firecrawl Scrape API для отладки
"""
import os
import asyncio
import aiohttp
import json
from dotenv import load_dotenv

load_dotenv()

async def test_scrape():
    api_key = os.getenv('FIRECRAWL_API_KEY')
    if not api_key:
        print("Error: FIRECRAWL_API_KEY not found")
        return
    
    # Тестируем на конкретном URL
    test_url = "https://openai.com/index/chatgpt-study-mode"
    
    params = {
        'url': test_url,
        'formats': ['markdown', 'html'],
        'onlyMainContent': True
    }
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    async with aiohttp.ClientSession(headers=headers) as session:
        async with session.post(
            "https://api.firecrawl.dev/v1/scrape",
            json=params
        ) as response:
            print(f"Status: {response.status}")
            
            if response.status == 200:
                result = await response.json()
                
                print(f"\nSuccess: {result.get('success')}")
                print(f"Top-level keys: {list(result.keys())}")
                
                if result.get('data'):
                    print(f"Data type: {type(result['data'])}")
                    print(f"Data keys: {list(result['data'].keys()) if isinstance(result['data'], dict) else 'not a dict'}")
                    
                    if isinstance(result['data'], dict):
                        markdown = result['data'].get('markdown', '')
                        print(f"Markdown size: {len(markdown)} chars")
                        print(f"First 200 chars: {markdown[:200]}")
                
                # Сохраним полный ответ для анализа
                with open('scrape_response.json', 'w') as f:
                    json.dump(result, f, indent=2)
                print("\nFull response saved to scrape_response.json")
                
            else:
                error_text = await response.text()
                print(f"Error: {error_text}")

if __name__ == "__main__":
    asyncio.run(test_scrape())