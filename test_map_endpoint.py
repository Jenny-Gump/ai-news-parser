#!/usr/bin/env python3
"""Test Firecrawl Map endpoint to see what data it returns"""
import asyncio
import os
import json
from dotenv import load_dotenv
import aiohttp

load_dotenv()

async def test_map_endpoint():
    api_key = os.getenv('FIRECRAWL_API_KEY')
    if not api_key:
        print("ERROR: FIRECRAWL_API_KEY not found")
        return
    
    # Test on a few different sites
    test_sites = [
        {
            'name': 'TechCrunch',
            'url': 'https://techcrunch.com',
            'search': 'AI'
        },
        {
            'name': 'The Verge',
            'url': 'https://www.theverge.com',
            'search': 'artificial intelligence'
        },
        {
            'name': 'VentureBeat',
            'url': 'https://venturebeat.com',
            'search': None  # Test without search
        }
    ]
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    async with aiohttp.ClientSession() as session:
        for site in test_sites:
            print(f"\n{'='*60}")
            print(f"Testing MAP endpoint for {site['name']}")
            print(f"URL: {site['url']}")
            print(f"Search: {site['search'] or 'None'}")
            print('='*60)
            
            # Prepare request
            data = {
                'url': site['url'],
                'limit': 100  # Small limit for testing
            }
            
            if site['search']:
                data['search'] = site['search']
            
            try:
                async with session.post(
                    'https://api.firecrawl.dev/v1/map',
                    headers=headers,
                    json=data,
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    result = await response.json()
                    
                    print(f"\nStatus Code: {response.status}")
                    
                    if response.status == 200:
                        # Analyze the response structure
                        print(f"\nResponse keys: {list(result.keys())}")
                        
                        if 'links' in result:
                            links = result['links']
                            print(f"\nTotal links returned: {len(links)}")
                            
                            # Check what type of data we get
                            if links:
                                print(f"\nType of first link: {type(links[0])}")
                                
                                # If it's a string, just URLs
                                if isinstance(links[0], str):
                                    print("\nFirst 10 URLs:")
                                    for i, url in enumerate(links[:10]):
                                        print(f"  {i+1}. {url}")
                                        
                                    # Analyze URL patterns
                                    print("\n\nURL Pattern Analysis:")
                                    date_pattern_count = sum(1 for url in links if any(year in url for year in ['2024', '2025', '2023']))
                                    blog_pattern_count = sum(1 for url in links if '/blog/' in url or '/news/' in url or '/article/' in url)
                                    
                                    print(f"  - URLs with date patterns: {date_pattern_count}")
                                    print(f"  - URLs with blog/news/article patterns: {blog_pattern_count}")
                                
                                # If it's a dict, more structured data
                                elif isinstance(links[0], dict):
                                    print("\nFirst 5 link objects:")
                                    for i, link in enumerate(links[:5]):
                                        print(f"\n  Link {i+1}:")
                                        print(f"    {json.dumps(link, indent=4)}")
                        
                        # Check if there's any other useful data
                        other_keys = [k for k in result.keys() if k != 'links' and k != 'status']
                        if other_keys:
                            print(f"\n\nOther data in response:")
                            for key in other_keys:
                                print(f"  {key}: {result[key]}")
                    
                    else:
                        print(f"\nError response: {json.dumps(result, indent=2)}")
                        
            except Exception as e:
                print(f"\nException occurred: {type(e).__name__}: {str(e)}")
            
            # Small delay between requests
            await asyncio.sleep(2)

if __name__ == "__main__":
    asyncio.run(test_map_endpoint())