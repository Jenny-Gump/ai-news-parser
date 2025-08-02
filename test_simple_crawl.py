#!/usr/bin/env python3
"""
Simple test script to check if we can read large Firecrawl responses
"""
import os
import asyncio
import aiohttp
import json
from dotenv import load_dotenv

load_dotenv()

async def test_crawl_response():
    """Test reading large JSON response from Firecrawl"""
    api_key = os.getenv('FIRECRAWL_API_KEY')
    if not api_key:
        print("Error: FIRECRAWL_API_KEY not found")
        return
    
    # Start a small crawl
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    crawl_params = {
        'url': 'https://www.anthropic.com/news',
        'limit': 5,
        'maxDepth': 2,
        'scrapeOptions': {
            'formats': ['markdown'],
            'onlyMainContent': True
        }
    }
    
    print("Starting crawl...")
    
    # Use increased timeout and chunked reading
    timeout = aiohttp.ClientTimeout(total=600, connect=30, sock_read=300)
    
    async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
        # Start crawl
        async with session.post("https://api.firecrawl.dev/v1/crawl", json=crawl_params) as response:
            if response.status == 200:
                result = await response.json()
                if result.get('success'):
                    crawl_id = result.get('id')
                    print(f"Crawl started: {crawl_id}")
                    
                    # Wait for completion
                    for attempt in range(60):  # 5 minutes max
                        await asyncio.sleep(5)
                        print(f"Checking status (attempt {attempt + 1})...")
                        
                        try:
                            async with session.get(f"https://api.firecrawl.dev/v1/crawl/{crawl_id}") as status_response:
                                print(f"Status response code: {status_response.status}")
                                print(f"Content type: {status_response.headers.get('content-type', 'unknown')}")
                                
                                if status_response.status == 200:
                                    # Try different reading methods
                                    try:
                                        # Method 1: Simple json()
                                        print("Trying method 1: response.json()...")
                                        result = await status_response.json()
                                        print(f"✅ Method 1 worked! Status: {result.get('status')}")
                                        
                                        if result.get('status') == 'completed':
                                            print(f"Crawl completed! Found {len(result.get('data', []))} items")
                                            return
                                    except Exception as e:
                                        print(f"❌ Method 1 failed: {e}")
                                        
                                        # Method 2: Raw read + json.loads
                                        try:
                                            print("Trying method 2: response.read() + json.loads()...")
                                            content = await status_response.read()
                                            result = json.loads(content.decode('utf-8'))
                                            print(f"✅ Method 2 worked! Status: {result.get('status')}")
                                            
                                            if result.get('status') == 'completed':
                                                print(f"Crawl completed! Found {len(result.get('data', []))} items")
                                                return
                                        except Exception as e2:
                                            print(f"❌ Method 2 failed: {e2}")
                                            
                                            # Method 3: Chunked reading
                                            try:
                                                print("Trying method 3: chunked reading...")
                                                chunks = []
                                                async for chunk in status_response.content.iter_chunked(8192):
                                                    chunks.append(chunk)
                                                content = b''.join(chunks)
                                                result = json.loads(content.decode('utf-8'))
                                                print(f"✅ Method 3 worked! Status: {result.get('status')}")
                                                
                                                if result.get('status') == 'completed':
                                                    print(f"Crawl completed! Found {len(result.get('data', []))} items")
                                                    return
                                            except Exception as e3:
                                                print(f"❌ Method 3 failed: {e3}")
                                                print("All methods failed!")
                                                break
                                else:
                                    print(f"Error status: {status_response.status}")
                                    break
                                    
                        except Exception as e:
                            print(f"Request failed: {e}")
                            
                    print("Crawl didn't complete in time")
                else:
                    print(f"Failed to start crawl: {result}")
            else:
                print(f"Failed to start crawl: {response.status}")

if __name__ == "__main__":
    asyncio.run(test_crawl_response())