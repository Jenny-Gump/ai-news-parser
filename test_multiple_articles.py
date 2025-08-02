#!/usr/bin/env python3
"""
Test the fixed parser to save multiple articles from 500 Startups AI source
"""
import asyncio
import json
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from firecrawl_service import FirecrawlService
from database import Database

async def test_multiple_articles():
    """Test saving multiple articles from 500 Startups"""
    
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
    
    print(f"🎯 Testing multiple article saves: {source_500['name']}")
    print(f"📍 URL: {source_500['url']}")
    
    async with FirecrawlService() as firecrawl:
        # Test metadata scraping (Phase 1)
        print("\n🔍 Phase 1: Scraping metadata...")
        source_config = {'id': source_500['id']}
        result = await firecrawl.scrape_metadata(source_500['url'], source_config)
        
        if result['success']:
            article_links = result.get('article_links', [])
            print(f"✅ Found {len(article_links)} article links")
            
            # Save up to 5 articles to test multiple saves
            print(f"\n💾 Testing saving up to 5 articles...")
            db = Database()
            saved_count = 0
            
            for i, article_link in enumerate(article_links[:5], 1):
                print(f"\n  📄 Article {i}: {article_link['title'][:60]}...")
                print(f"     URL: {article_link['url']}")
                
                article_data = {
                    'url': article_link['url'],
                    'title': article_link['title'][:500],
                    'source_id': source_500['id'],
                    'description': None
                }
                
                # Check if already exists
                if not db.article_exists(article_link['url']):
                    article_id = db.insert_article(article_data)
                    if article_id:
                        print(f"     ✅ Saved with ID: {article_id}")
                        saved_count += 1
                    else:
                        print(f"     ❌ Failed to save")
                else:
                    print(f"     ℹ️  Already exists")
            
            print(f"\n🎉 Summary: Saved {saved_count} new articles out of {len(article_links)} found")
            
            # Check what's now in the database
            print(f"\n📊 Current database state for 500_startups_ai:")
            all_articles = db.execute_query(
                "SELECT url, title, content_status FROM articles WHERE source_id = ? ORDER BY created_at DESC", 
                (source_500['id'],)
            )
            for i, article in enumerate(all_articles, 1):
                print(f"  {i}. {article[1][:60]}...")
                print(f"     Status: {article[2]}")
                print(f"     URL: {article[0]}")
                print()
            
        else:
            print(f"❌ Failed to scrape: {result.get('error')}")

if __name__ == "__main__":
    asyncio.run(test_multiple_articles())