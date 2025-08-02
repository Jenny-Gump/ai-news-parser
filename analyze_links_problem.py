#!/usr/bin/env python3
"""
Analyze specific problems with article link extraction
"""
import asyncio
import json
import re
from urllib.parse import urljoin
from dotenv import load_dotenv

load_dotenv()

from firecrawl_service import FirecrawlService
from firecrawl_adapter import FirecrawlAdapter

async def deep_analyze_source(source_id: str):
    """Deep analysis of article extraction for a specific source"""
    
    print(f"🔍 DEEP ANALYSIS: {source_id}")
    print("=" * 80)
    
    # Load sources
    with open('sources.json', 'r', encoding='utf-8') as f:
        sources_data = json.load(f)
        sources = sources_data['sources'] if 'sources' in sources_data else sources_data
    
    source = next((s for s in sources if s['id'] == source_id), None)
    if not source:
        print(f"❌ Source {source_id} not found")
        return
        
    print(f"📍 Source: {source['name']}")
    print(f"🌐 URL: {source['url']}")
    
    # Initialize services
    adapter = FirecrawlAdapter()
    
    async with FirecrawlService() as firecrawl:
        try:
            # Get firecrawl config
            firecrawl_config = adapter.convert_mapping_to_firecrawl(source_id)
            
            # Scrape raw content 
            print(f"\n🔄 Scraping content...")
            metadata = await firecrawl.scrape_metadata(source['url'], firecrawl_config)
            
            if not metadata['success']:
                print(f"❌ Failed: {metadata.get('error')}")
                return
                
            raw_content = metadata.get('raw_content', '')
            article_links = metadata.get('article_links', [])
            
            print(f"\n📊 RAW DATA ANALYSIS:")
            print(f"  Content length: {len(raw_content)} chars")
            print(f"  Links found by algorithm: {len(article_links)}")
            
            # Show content preview
            print(f"\n📄 CONTENT PREVIEW (first 800 chars):")
            print("-" * 40)
            print(raw_content[:800])
            print("-" * 40)
            
            # Analyze markdown links manually
            print(f"\n🔗 MANUAL MARKDOWN LINK ANALYSIS:")
            markdown_links = re.findall(r'\[([^\]]+)\]\(([^\)]+)\)', raw_content)
            print(f"  Raw markdown links found: {len(markdown_links)}")
            
            if markdown_links:
                print(f"  First 10 markdown links:")
                for i, (title, url) in enumerate(markdown_links[:10], 1):
                    # Make absolute URL
                    if url.startswith('/'):
                        abs_url = urljoin(source['url'], url)
                    else:
                        abs_url = url
                        
                    print(f"    {i:2d}. [{title[:50]}...] -> {abs_url}")
                    
            # Test article patterns
            print(f"\n🎯 ARTICLE PATTERN TESTING:")
            article_patterns = firecrawl_config.get('article_patterns', [
                r'/\d{4}/\d{2}/',  
                r'/article/',
                r'/post/',
                r'/blog/',
                r'/news/',
                r'/story/',
                r'/content/',
                r'/products/',
                r'/technology/', 
                r'/research/',
                r'/ai/',
                r'/gemini/',
                r'/.+/.+',  # Any path with 2+ segments
            ])
            
            print(f"  Article patterns in use: {len(article_patterns)}")
            for pattern in article_patterns:
                print(f"    {pattern}")
                
            # Test each link against patterns
            matching_links = []
            navigation_links = []
            
            for i, (title, url) in enumerate(markdown_links):
                if url.startswith('/'):
                    full_url = urljoin(source['url'], url)
                elif not url.startswith('http'):
                    continue
                else:
                    full_url = url
                    
                # Test if matches article patterns
                matches_pattern = any(re.search(pattern, full_url) for pattern in article_patterns)
                
                # Test skip patterns
                skip_patterns = [
                    r'/newsletter-subscribe',
                    r'/#',
                    r'/portfolio$',
                    r'/focus/[^/]+$',
                    r'/images/',
                    r'\.(jpg|png|gif|svg|css|js)$',
                ]
                
                is_skipped = any(re.search(skip, full_url) for skip in skip_patterns)
                
                if matches_pattern and not is_skipped:
                    matching_links.append((title, full_url))
                else:
                    navigation_links.append((title, full_url, matches_pattern, is_skipped))
                    
            print(f"\n✅ MATCHING ARTICLE LINKS: {len(matching_links)}")
            for i, (title, url) in enumerate(matching_links[:5], 1):
                print(f"    {i}. {title[:60]} -> {url}")
                
            print(f"\n❌ NON-MATCHING LINKS: {len(navigation_links)}")
            for i, (title, url, matched, skipped) in enumerate(navigation_links[:5], 1):
                reason = "SKIPPED" if skipped else "NO_PATTERN_MATCH" if not matched else "UNKNOWN"
                print(f"    {i}. [{reason}] {title[:60]} -> {url}")
                
            # Analyze specific problems
            print(f"\n🔍 PROBLEM ANALYSIS:")
            
            if len(matching_links) == 0:
                print("  🚨 NO ARTICLE LINKS FOUND!")
                print("  Possible issues:")
                
                # Check if we're getting any URLs at all
                if len(markdown_links) == 0:
                    print("    - No markdown links in content at all")
                    print("    - Site might be JavaScript-heavy")
                    print("    - Content might be blocked/paywalled")
                else:
                    print(f"    - Found {len(markdown_links)} total links but none match article patterns")
                    print("    - Article patterns might be wrong for this site")
                    
                    # Analyze URL structure of found links
                    url_structures = {}
                    for _, url in markdown_links:
                        if url.startswith('/'):
                            abs_url = urljoin(source['url'], url)
                        else:
                            abs_url = url
                            
                        # Extract path structure
                        if abs_url.startswith('http'):
                            path = abs_url.split('/')
                            if len(path) > 3:
                                structure = '/' + '/'.join(['*'] * (len(path) - 3))
                                url_structures[structure] = url_structures.get(structure, 0) + 1
                                
                    if url_structures:
                        print("    - URL structures found:")
                        for structure, count in sorted(url_structures.items(), key=lambda x: x[1], reverse=True)[:5]:
                            print(f"      {structure}: {count} links")
                            
            elif len(matching_links) < 5:
                print("  ⚠️ FEW ARTICLE LINKS FOUND")
                print("  Might need better patterns or skip rules")
                
            else:
                print("  ✅ Good number of article links found")
                
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()

async def main():
    """Main function"""
    import sys
    
    # Test problematic sources
    problematic_sources = [
        "500_startups_ai",  # Finds 0 articles
        "openai",           # Finds navigation links
        "google_ai",        # Finds navigation links
    ]
    
    if len(sys.argv) > 1:
        source_id = sys.argv[1]
        await deep_analyze_source(source_id)
    else:
        for source_id in problematic_sources:
            await deep_analyze_source(source_id)
            print("\n" + "="*100 + "\n")
            await asyncio.sleep(3)  # Rate limiting

if __name__ == "__main__":
    asyncio.run(main())