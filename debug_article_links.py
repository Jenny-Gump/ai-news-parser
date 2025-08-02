#!/usr/bin/env python3
"""
Debug script to analyze article link extraction problems
"""
import asyncio
import json
import os
from dotenv import load_dotenv

load_dotenv()

from firecrawl_service import FirecrawlService
from firecrawl_adapter import FirecrawlAdapter

async def test_article_extraction(source_id: str = "techcrunch_ai"):
    """Test article link extraction for a specific source"""
    
    # Load sources
    with open('sources.json', 'r', encoding='utf-8') as f:
        sources_data = json.load(f)
        sources = sources_data['sources'] if 'sources' in sources_data else sources_data
    
    # Find the source
    source = next((s for s in sources if s['id'] == source_id), None)
    if not source:
        print(f"❌ Source {source_id} not found")
        return
        
    print(f"🔍 Testing: {source['name']}")
    print(f"📍 URL: {source['url']}")
    print("-" * 60)
    
    # Initialize services
    adapter = FirecrawlAdapter()
    
    async with FirecrawlService() as firecrawl:
        try:
            # Get firecrawl config
            firecrawl_config = adapter.convert_mapping_to_firecrawl(source_id)
            print(f"✅ Firecrawl config loaded for {source_id}")
            
            # Scrape metadata
            print(f"🔄 Scraping metadata from {source['url']}...")
            metadata = await firecrawl.scrape_metadata(source['url'], firecrawl_config)
            
            if not metadata['success']:
                print(f"❌ Failed to scrape: {metadata.get('error')}")
                return
                
            print(f"✅ Metadata scraped successfully")
            
            # Get raw content to analyze
            raw_content = metadata.get('raw_content', '')
            article_links = metadata.get('article_links', [])
            
            print(f"\n📊 Results:")
            print(f"  Article links found: {len(article_links)}")
            print(f"  Raw content length: {len(raw_content)} chars")
            
            # Show first few article links
            if article_links:
                print(f"\n🔗 First {min(5, len(article_links))} article links:")
                for i, link in enumerate(article_links[:5], 1):
                    print(f"  {i}. {link.get('title', 'No title')[:80]}")
                    print(f"     URL: {link.get('url', 'No URL')}")
                    print(f"     Source: {link.get('source', 'Unknown')}")
                    print()
            else:
                print("\n❌ No article links found!")
                
                # Analyze raw content for potential issues
                print(f"\n🔍 Analyzing raw content...")
                print(f"  Content preview (first 500 chars):")
                print(f"  {raw_content[:500]}...")
                print()
                
                # Check for common link patterns in content
                import re
                
                # Look for markdown links
                markdown_links = re.findall(r'\[([^\]]+)\]\(([^\)]+)\)', raw_content)
                print(f"  Markdown links found: {len(markdown_links)}")
                
                if markdown_links:
                    print(f"  First 3 markdown links:")
                    for i, (title, url) in enumerate(markdown_links[:3], 1):
                        print(f"    {i}. [{title}]({url})")
                
                # Look for URLs in content
                urls = re.findall(r'https?://[^\s]+', raw_content)
                print(f"  Raw URLs found: {len(urls)}")
                
                if urls:
                    print(f"  First 3 URLs:")
                    for i, url in enumerate(urls[:3], 1):
                        print(f"    {i}. {url}")
                        
                # Analyze why links might not be getting extracted
                print(f"\n🔍 Potential issues:")
                if len(raw_content) < 1000:
                    print("  ⚠️ Content seems very short - might be hitting paywall/blocking")
                if "javascript" in raw_content.lower():
                    print("  ⚠️ Content mentions JavaScript - might need JS rendering")
                if "please enable" in raw_content.lower():
                    print("  ⚠️ Content asks to enable something - possibly blocked")
                if "404" in raw_content or "not found" in raw_content.lower():
                    print("  ⚠️ Content suggests 404 or not found error")
                    
        except Exception as e:
            print(f"❌ Error during testing: {e}")
            import traceback
            traceback.print_exc()

async def test_multiple_sources():
    """Test multiple sources to identify patterns"""
    test_sources = [
        "techcrunch_ai",
        "openai", 
        "google_ai",
        "anthropic",
        "500_startups_ai"
    ]
    
    print("🔍 Testing multiple sources for link extraction...")
    print("=" * 80)
    
    results = {}
    
    for source_id in test_sources:
        print(f"\n🔄 Testing {source_id}...")
        
        try:
            # Load sources to get the source info
            with open('sources.json', 'r', encoding='utf-8') as f:
                sources_data = json.load(f)
                sources = sources_data['sources'] if 'sources' in sources_data else sources_data
            
            source = next((s for s in sources if s['id'] == source_id), None)
            if not source:
                results[source_id] = {"error": "Source not found"}
                continue
                
            adapter = FirecrawlAdapter()
            
            async with FirecrawlService() as firecrawl:
                firecrawl_config = adapter.convert_mapping_to_firecrawl(source_id)
                metadata = await firecrawl.scrape_metadata(source['url'], firecrawl_config)
                
                if metadata['success']:
                    article_links = metadata.get('article_links', [])
                    raw_content_len = len(metadata.get('raw_content', ''))
                    
                    results[source_id] = {
                        "success": True,
                        "articles_found": len(article_links),
                        "content_length": raw_content_len,
                        "url": source['url'],
                        "sample_links": [link.get('url') for link in article_links[:3]]
                    }
                    
                    print(f"  ✅ Found {len(article_links)} articles, {raw_content_len} chars content")
                else:
                    results[source_id] = {
                        "success": False,
                        "error": metadata.get('error'),
                        "url": source['url']
                    }
                    print(f"  ❌ Failed: {metadata.get('error')}")
                    
        except Exception as e:
            results[source_id] = {"error": str(e)}
            print(f"  ❌ Error: {e}")
            
        # Small delay between requests
        await asyncio.sleep(2)
    
    # Summary
    print(f"\n📊 SUMMARY")
    print("=" * 80)
    
    successful = sum(1 for r in results.values() if r.get('success'))
    total = len(results)
    
    print(f"Success rate: {successful}/{total} ({successful/total*100:.1f}%)")
    print()
    
    for source_id, result in results.items():
        if result.get('success'):
            articles = result['articles_found']
            status = "✅" if articles > 0 else "⚠️"
            print(f"{status} {source_id}: {articles} articles found")
            if result.get('sample_links'):
                for link in result['sample_links']:
                    print(f"    {link}")
        else:
            print(f"❌ {source_id}: {result.get('error', 'Unknown error')}")
    
    return results

async def main():
    """Main function"""
    import sys
    
    if len(sys.argv) > 1:
        source_id = sys.argv[1]
        await test_article_extraction(source_id)
    else:
        await test_multiple_sources()

if __name__ == "__main__":
    asyncio.run(main())