#!/usr/bin/env python3
import os
import aiohttp
import asyncio
import json
from dotenv import load_dotenv

load_dotenv()

async def test_adidas():
    api_key = os.getenv('FIRECRAWL_API_KEY')
    
    test_params = {
        'url': 'https://www.adidas-group.com/en/sustainability/managing-sustainability/general-approach/artificial-intelligence/',
        'limit': 5,
        'maxDepth': 5,
        'scrapeOptions': {
            'formats': ['markdown'],
            'onlyMainContent': True
        }
    }
    
    print(f'Тестируем Adidas URL:')
    print(f'URL: {test_params["url"]}')
    print(f'Params: {json.dumps(test_params, indent=2)}')
    
    async with aiohttp.ClientSession(
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        }
    ) as session:
        async with session.post(
            'https://api.firecrawl.dev/v1/crawl',
            json=test_params
        ) as response:
            result = await response.json()
            print(f'\nStatus: {response.status}')
            if response.status != 200:
                print(f'ERROR: {json.dumps(result, indent=2)}')
            else:
                print(f'SUCCESS: {result.get("id")}')

asyncio.run(test_adidas())