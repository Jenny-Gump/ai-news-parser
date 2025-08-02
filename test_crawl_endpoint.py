#!/usr/bin/env python3
"""Test Firecrawl Crawl endpoint to see what data it returns"""
import asyncio
import os
import json
from dotenv import load_dotenv
import aiohttp
from datetime import datetime

load_dotenv()

async def test_crawl_endpoint():
    api_key = os.getenv('FIRECRAWL_API_KEY')
    if not api_key:
        print("ERROR: FIRECRAWL_API_KEY not found")
        return
    
    # Test crawl on a few sources
    test_sources = [
        {
            'name': 'TechCrunch',
            'url': 'https://techcrunch.com',
            'includePaths': ['/2025/*', '/2024/*'],  # Only recent articles
            'limit': 5  # Small limit for testing
        },
        {
            'name': 'Anthropic',
            'url': 'https://www.anthropic.com',
            'includePaths': ['/news/*', '/research/*'],
            'limit': 5
        },
        {
            'name': 'VentureBeat',
            'url': 'https://venturebeat.com/ai/',
            'includePaths': None,  # Test without path filters
            'limit': 5
        }
    ]
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    async with aiohttp.ClientSession() as session:
        for source in test_sources:
            print(f"\n{'='*80}")
            print(f"Testing CRAWL endpoint for {source['name']}")
            print(f"URL: {source['url']}")
            print(f"Include paths: {source['includePaths']}")
            print('='*80)
            
            # Prepare crawl request
            data = {
                'url': source['url'],
                'limit': source['limit'],
                'maxDepth': 2,  # Don't go too deep
                'scrapeOptions': {
                    'onlyMainContent': True,
                    'formats': ['markdown', 'html', 'links']
                }
            }
            
            if source['includePaths']:
                data['includePaths'] = source['includePaths']
            
            try:
                # Start the crawl
                async with session.post(
                    'https://api.firecrawl.dev/v1/crawl',
                    headers=headers,
                    json=data,
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    result = await response.json()
                    
                    print(f"\nInitial Response Status: {response.status}")
                    
                    if response.status == 200 and result.get('success'):
                        crawl_id = result.get('id')
                        print(f"Crawl started with ID: {crawl_id}")
                        
                        # Check crawl status
                        await asyncio.sleep(5)  # Wait a bit for crawl to process
                        
                        # Get crawl results
                        async with session.get(
                            f'https://api.firecrawl.dev/v1/crawl/{crawl_id}',
                            headers={'Authorization': f'Bearer {api_key}'},
                            timeout=aiohttp.ClientTimeout(total=30)
                        ) as status_response:
                            status_result = await status_response.json()
                            
                            print(f"\nCrawl Status Response keys: {list(status_result.keys())}")
                            print(f"Status: {status_result.get('status')}")
                            
                            # Check what data structure we get
                            if 'data' in status_result:
                                data_items = status_result['data']
                                print(f"\nData items found: {len(data_items)}")
                                
                                if data_items:
                                    # Analyze first item structure
                                    first_item = data_items[0]
                                    print(f"\nFirst item keys: {list(first_item.keys())}")
                                    
                                    # Show detailed info for first 2 items
                                    for i, item in enumerate(data_items[:2]):
                                        print(f"\n--- Item {i+1} ---")
                                        print(f"URL: {item.get('url', 'N/A')}")
                                        # Check metadata for URL
                                        if 'metadata' in item and 'sourceURL' in item['metadata']:
                                            print(f"Source URL: {item['metadata']['sourceURL']}")
                                        
                                        # Check for metadata
                                        if 'metadata' in item:
                                            metadata = item['metadata']
                                            print(f"Metadata keys: {list(metadata.keys())}")
                                            print(f"  Title: {metadata.get('title', 'N/A')}")
                                            print(f"  Description: {metadata.get('description', 'N/A')[:100]}...")
                                            print(f"  Published Date: {metadata.get('publishedDate', 'N/A')}")
                                            print(f"  Modified Date: {metadata.get('modifiedDate', 'N/A')}")
                                            print(f"  Author: {metadata.get('author', 'N/A')}")
                                            
                                            # Check for any date fields
                                            date_fields = [k for k in metadata.keys() if 'date' in k.lower() or 'time' in k.lower()]
                                            if date_fields:
                                                print(f"  Date fields found: {date_fields}")
                                                for field in date_fields:
                                                    print(f"    {field}: {metadata.get(field, 'N/A')}")
                                        
                                        # Check content length
                                        if 'markdown' in item:
                                            print(f"  Markdown length: {len(item['markdown'])} chars")
                                        if 'html' in item:
                                            print(f"  HTML length: {len(item['html'])} chars")
                                        if 'links' in item:
                                            print(f"  Links found: {len(item['links'])}")
                                    
                                    # Summary of all items
                                    print(f"\n--- Summary of all {len(data_items)} items ---")
                                    items_with_dates = sum(1 for item in data_items if item.get('metadata', {}).get('publishedDate'))
                                    items_with_content = sum(1 for item in data_items if item.get('markdown'))
                                    
                                    print(f"Items with published dates: {items_with_dates}")
                                    print(f"Items with markdown content: {items_with_content}")
                            
                            elif 'partial_data' in status_result:
                                print("\nPartial data available (crawl still in progress)")
                                partial = status_result['partial_data']
                                print(f"Partial data items: {len(partial) if isinstance(partial, list) else 'N/A'}")
                    
                    else:
                        print(f"Error: {result}")
                        
            except Exception as e:
                print(f"\nException: {type(e).__name__}: {str(e)}")
            
            await asyncio.sleep(3)  # Delay between sources

if __name__ == "__main__":
    asyncio.run(test_crawl_endpoint())