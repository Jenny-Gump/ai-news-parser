#!/usr/bin/env python3
"""Test Map endpoint on our problematic sources"""
import asyncio
import os
import json
from dotenv import load_dotenv
import aiohttp
from urllib.parse import urlparse

load_dotenv()

async def test_map_on_sources():
    api_key = os.getenv('FIRECRAWL_API_KEY')
    if not api_key:
        print("ERROR: FIRECRAWL_API_KEY not found")
        return
    
    # Test our problematic sources
    test_sources = [
        {
            'id': 'accenture_ai',
            'name': 'Accenture',
            'url': 'https://www.accenture.com/',
            'search': 'artificial intelligence AI'
        },
        {
            'id': 'anthropic',
            'name': 'Anthropic',
            'url': 'https://www.anthropic.com/',
            'search': None
        },
        {
            'id': 'openai',
            'name': 'OpenAI',
            'url': 'https://openai.com/',
            'search': None
        }
    ]
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    async with aiohttp.ClientSession() as session:
        for source in test_sources:
            print(f"\n{'='*80}")
            print(f"Testing {source['name']} ({source['id']})")
            print(f"URL: {source['url']}")
            print('='*80)
            
            # Test with different parameters
            test_configs = [
                {
                    'name': 'With search',
                    'data': {
                        'url': source['url'],
                        'search': source['search'],
                        'limit': 200
                    }
                } if source['search'] else None,
                {
                    'name': 'Without search',
                    'data': {
                        'url': source['url'],
                        'limit': 200,
                        'includeSubdomains': False
                    }
                }
            ]
            
            for config in [c for c in test_configs if c]:
                print(f"\n--- {config['name']} ---")
                
                try:
                    async with session.post(
                        'https://api.firecrawl.dev/v1/map',
                        headers=headers,
                        json=config['data'],
                        timeout=aiohttp.ClientTimeout(total=30)
                    ) as response:
                        result = await response.json()
                        
                        if response.status == 200 and result.get('success'):
                            links = result.get('links', [])
                            print(f"Total links found: {len(links)}")
                            
                            # Analyze link patterns
                            patterns = {
                                'insights': [],
                                'blog': [],
                                'news': [],
                                'research': [],
                                'case-studies': [],
                                'ai-specific': [],
                                'dated': []
                            }
                            
                            for link in links:
                                link_lower = link.lower()
                                path = urlparse(link).path
                                
                                if '/insights/' in link_lower:
                                    patterns['insights'].append(link)
                                if '/blog/' in link_lower:
                                    patterns['blog'].append(link)
                                if '/news/' in link_lower:
                                    patterns['news'].append(link)
                                if '/research/' in link_lower:
                                    patterns['research'].append(link)
                                if '/case-studies/' in link_lower or '/case-study/' in link_lower:
                                    patterns['case-studies'].append(link)
                                if 'ai' in link_lower or 'artificial' in link_lower:
                                    patterns['ai-specific'].append(link)
                                if any(year in link for year in ['2023', '2024', '2025']):
                                    patterns['dated'].append(link)
                            
                            # Show pattern analysis
                            print("\nPattern Analysis:")
                            for pattern, urls in patterns.items():
                                if urls:
                                    print(f"  {pattern}: {len(urls)} URLs")
                                    # Show first 3 examples
                                    for i, url in enumerate(urls[:3]):
                                        print(f"    - {url}")
                                    if len(urls) > 3:
                                        print(f"    ... and {len(urls) - 3} more")
                            
                            # Show some random samples
                            print("\nRandom sample of 10 URLs:")
                            import random
                            sample = random.sample(links, min(10, len(links)))
                            for i, url in enumerate(sample):
                                print(f"  {i+1}. {url}")
                        
                        else:
                            print(f"Error: {result}")
                            
                except Exception as e:
                    print(f"Exception: {type(e).__name__}: {str(e)}")
                
                await asyncio.sleep(2)

if __name__ == "__main__":
    asyncio.run(test_map_on_sources())