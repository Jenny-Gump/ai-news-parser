#!/usr/bin/env python3
"""
Simple test to reproduce the hanging issue in firecrawl_service.py
"""

import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

from firecrawl_service import FirecrawlService
import json
import asyncio

async def main():
    print("Starting hanging debug test...")
    
    # Load sources
    with open('sources.json', 'r') as f:
        data = json.load(f)
        sources = data.get('sources', [])
    
    # Find techcrunch
    techcrunch = None
    for source in sources:
        if isinstance(source, dict) and source.get('id') == 'techcrunch_ai':
            techcrunch = source
            break
    
    if not techcrunch:
        print("ERROR: techcrunch_ai not found in sources.json")
        return
    
    print(f"Testing source: {techcrunch['name']}")
    print(f"URL: {techcrunch['url']}")
    
    # Create FirecrawlService
    service = FirecrawlService()
    
    # Test metadata scraping - this should hang
    print("About to test metadata scraping...")
    try:
        result = await service.scrape_metadata(techcrunch['url'], techcrunch)
        print(f"SUCCESS: Got result: {result}")
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    print("Test completed!")

if __name__ == "__main__":
    asyncio.run(main())