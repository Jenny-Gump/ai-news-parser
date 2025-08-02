#!/usr/bin/env python3
"""
Минимальный тест async парсера
"""
import asyncio
import sys
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from database import Database
from firecrawl_service import FirecrawlService

async def test_minimal():
    db = Database()
    firecrawl = FirecrawlService()
    
    print("Getting pending articles...")
    pending = db.get_pending_articles(limit=1)
    
    if not pending:
        print("No pending articles found")
        return
    
    article = pending[0]
    print(f"Testing article: {article['article_id']}, URL: {article['url'][:50]}...")
    
    try:
        print("Calling scrape_full_content...")
        result = await firecrawl.scrape_full_content(article['url'], {'id': article['source_id']})
        
        print(f"Result received: success={result.get('success')}")
        
        if result and result.get('success'):
            content = result.get('markdown', '') or result.get('content', '')
            print(f"Content length: {len(content)}")
            
            if content:
                print("Updating article content...")
                db.update_article_content(article['article_id'], content, 'completed')
                print("✅ Success!")
            else:
                print("❌ No content extracted")
        else:
            print(f"❌ Scrape failed: {result.get('error', 'Unknown error')}")
            
    except Exception as e:
        print(f"❌ Exception: {e}")
    finally:
        print("Closing firecrawl...")
        await firecrawl.close()
        print("Done")

if __name__ == "__main__":
    asyncio.run(test_minimal())