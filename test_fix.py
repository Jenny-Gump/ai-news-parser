#!/usr/bin/env python3
"""
Test the fixed article link extraction for 500 Startups AI source
"""
import asyncio
import json
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from firecrawl_service import FirecrawlService
from database import Database

async def test_500_startups():
    """Test the fixed link extraction"""
    
    # Load sources
    with open('sources.json', 'r', encoding='utf-8') as f:
        sources_data = json.load(f)
        sources = sources_data['sources'] if 'sources' in sources_data else sources_data
    
    # Find 500 Startups source
    source_500 = None
    for source in sources:
        if source['id'] == '500_startups_ai':
            source_500 = source
            break
    
    if not source_500:
        print("❌ Source '500_startups_ai' not found in sources.json")
        return
    
    print(f"🎯 Testing source: {source_500['name']}")
    print(f"📍 URL: {source_500['url']}")
    
    async with FirecrawlService() as firecrawl:
        # Test metadata scraping (Phase 1)
        print("\n🔍 Phase 1: Scraping metadata...")
        source_config = {'id': source_500['id']}
        result = await firecrawl.scrape_metadata(source_500['url'], source_config)
        
        if result['success']:
            article_links = result.get('article_links', [])
            print(f"✅ Found {len(article_links)} article links")
            
            # Show first few links
            for i, link in enumerate(article_links[:5], 1):
                print(f"  {i}. {link['title'][:80]}...")
                print(f"     URL: {link['url']}")
                print()
            
            # Check if any of these are image URLs
            image_urls = [link for link in article_links if '_next/image' in link['url'] or any(ext in link['url'].lower() for ext in ['.jpg', '.png', '.gif', '.svg'])]
            if image_urls:
                print(f"❌ Still found {len(image_urls)} image URLs!")
                for img in image_urls:
                    print(f"   Image: {img['url']}")
            else:
                print("✅ No image URLs found - filter is working!")
            
            # Test saving to database
            if article_links:
                print(f"\n💾 Testing database save...")
                db = Database()
                
                test_article = article_links[0]
                article_data = {
                    'url': test_article['url'],
                    'title': test_article['title'][:500],
                    'source_id': source_500['id'],
                    'description': None
                }
                
                # Check if already exists
                if not db.article_exists(test_article['url']):
                    article_id = db.insert_article(article_data)
                    if article_id:
                        print(f"✅ Article saved with ID: {article_id}")
                        print(f"   Title: {test_article['title']}")
                        print(f"   URL: {test_article['url']}")
                    else:
                        print("❌ Failed to save article")
                else:
                    print(f"ℹ️  Article already exists: {test_article['url']}")
            
        else:
            print(f"❌ Failed to scrape: {result.get('error')}")

if __name__ == "__main__":
    asyncio.run(test_500_startups())