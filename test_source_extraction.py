#!/usr/bin/env python3
"""Test article extraction for different sources"""
import asyncio
import os
from dotenv import load_dotenv
from news_parser import NewsParser
from firecrawl_service import FirecrawlService
from unified_config import UnifiedConfig
import json

load_dotenv()

async def test_source_directly():
    """Test FirecrawlService directly"""
    print("=== Testing FirecrawlService directly ===")
    service = FirecrawlService()
    
    source_config = {
        'id': '500_startups_ai',
        'name': '500 Startups AI Blog',
        'url': 'https://500.co/content/',
        'metadata_wait': 1000
    }
    
    result = await service.scrape_metadata(source_config['url'], source_config)
    print(f"Direct test result: {len(result.get('article_links', []))} articles found")
    return result

async def test_through_news_parser():
    """Test through NewsParser"""
    print("\n=== Testing through NewsParser ===")
    parser = NewsParser()
    
    # Find the source config
    config = UnifiedConfig()
    source = None
    for s in config.scraping_sources:
        if s['id'] == '500_startups_ai':
            source = s
            break
    
    if not source:
        print("Source not found!")
        return None
        
    print(f"Source config: {json.dumps(source, indent=2)}")
    
    # Use the parser's method
    result = await parser.parse_source(source, limit=1)
    print(f"NewsParser result: {result['articles_found']} articles found, {result['articles_saved']} saved")
    return result

async def main():
    # Test both methods
    direct_result = await test_source_directly()
    parser_result = await test_through_news_parser()
    
    # Compare results
    print("\n=== Comparison ===")
    print(f"Direct: {len(direct_result.get('article_links', []))} articles")
    print(f"Parser: {parser_result['articles_found'] if parser_result else 'N/A'} articles")
    
    # Save for analysis
    with open('test_comparison.json', 'w') as f:
        json.dump({
            'direct': {
                'articles_found': len(direct_result.get('article_links', [])),
                'article_links': direct_result.get('article_links', [])[:3]  # First 3
            },
            'parser': parser_result
        }, f, indent=2)

if __name__ == "__main__":
    asyncio.run(main())