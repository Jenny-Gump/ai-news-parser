#!/usr/bin/env python3
import os
import aiohttp
import asyncio
import json
from dotenv import load_dotenv

load_dotenv()

async def test_abb_detailed():
    api_key = os.getenv('FIRECRAWL_API_KEY')
    
    # Test different depths
    for depth in [1, 2, 3, 4, 5]:
        test_params = {
            'url': 'https://new.abb.com/products/robotics/news-and-media',
            'limit': 5,
            'maxDepth': depth,
            'scrapeOptions': {
                'formats': ['markdown'],
                'onlyMainContent': True
            }
        }
        
        print(f'\nTesting ABB with maxDepth={depth}:')
        
        async with aiohttp.ClientSession(
            headers={
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            }
        ) as session:
            try:
                async with session.post(
                    'https://api.firecrawl.dev/v1/crawl',
                    json=test_params
                ) as response:
                    result = await response.json()
                    
                    if response.status == 200:
                        print(f'  ✅ SUCCESS: Crawl ID = {result.get("id")}')
                        break
                    else:
                        print(f'  ❌ FAILED: {response.status} - {result.get("error")}')
                        if 'details' in result:
                            print(f'  Details: {result["details"]}')
                        
            except Exception as e:
                print(f'  ❌ Exception: {e}')

asyncio.run(test_abb_detailed())