#!/usr/bin/env python3
"""
Тест Firecrawl Search API для поиска свежих статей по дате
"""
import asyncio
import aiohttp
import json
import os
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from centralized_logging import get_logger

# Load environment variables
load_dotenv()

class FirecrawlSearchTest:
    def __init__(self):
        self.logger = get_logger('firecrawl_search_test')
        self.api_key = os.getenv('FIRECRAWL_API_KEY')
        if not self.api_key:
            raise ValueError("FIRECRAWL_API_KEY is required")
        self.base_url = "https://api.firecrawl.dev/v1"
        
    async def search_site(self, site_domain, search_terms, time_filter="qdr:w", limit=10):
        """Search specific site with time filter"""
        
        # Build search query
        query = f"site:{site_domain} {search_terms}"
        
        search_params = {
            "query": query,
            "limit": limit,
            "tbs": time_filter,  # qdr:w = past week, qdr:d = past day
            "scrapeOptions": {
                "formats": ["markdown"],
                "onlyMainContent": True
            }
        }
        
        self.logger.info(f"Searching: {query}")
        self.logger.info(f"Time filter: {time_filter}")
        self.logger.info(f"Limit: {limit}")
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.post(
                    f"{self.base_url}/search",
                    headers={
                        'Authorization': f'Bearer {self.api_key}',
                        'Content-Type': 'application/json'
                    },
                    json=search_params,
                    timeout=aiohttp.ClientTimeout(total=120)
                ) as response:
                    
                    if response.status == 200:
                        result = await response.json()
                        return {
                            'success': True,
                            'data': result.get('data', []),
                            'total': len(result.get('data', [])),
                            'query': query
                        }
                    else:
                        error_text = await response.text()
                        self.logger.error(f"Search failed: {response.status} - {error_text}")
                        return {
                            'success': False,
                            'error': f"HTTP {response.status}: {error_text}",
                            'query': query
                        }
                        
            except Exception as e:
                self.logger.error(f"Search exception: {e}")
                return {
                    'success': False,
                    'error': str(e),
                    'query': query
                }
    
    def analyze_search_results(self, results, site_name):
        """Analyze search results for date and content"""
        self.logger.info(f"\n=== ANALYZING {site_name.upper()} SEARCH RESULTS ===")
        
        if not results['success']:
            self.logger.error(f"Search failed: {results['error']}")
            return
            
        data = results['data']
        total = results['total']
        
        self.logger.info(f"Query: {results['query']}")
        self.logger.info(f"Total results: {total}")
        
        if total == 0:
            self.logger.warning("No results found")
            return
            
        # Cutoff date for comparison (7 days ago)
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=7)
        
        fresh_count = 0
        july_2025_count = 0
        
        for i, item in enumerate(data, 1):
            self.logger.info(f"\n--- RESULT {i} ---")
            
            url = item.get('url', 'No URL')
            title = item.get('title', 'No Title')
            
            # Try to get date from metadata
            metadata = item.get('metadata', {})
            published_date = None
            
            # Check various date fields
            date_fields = [
                'publishedTime', 'article:published_time', 
                'datePublished', 'published_time', 'date'
            ]
            
            for field in date_fields:
                if field in metadata and metadata[field]:
                    try:
                        published_date = datetime.fromisoformat(
                            metadata[field].replace('Z', '+00:00')
                        )
                        break
                    except:
                        pass
            
            self.logger.info(f"URL: {url}")
            self.logger.info(f"Title: {title[:100]}...")
            self.logger.info(f"Published Date: {published_date}")
            
            # Show some metadata for debugging
            if metadata:
                self.logger.info("Available metadata fields:")
                for key in list(metadata.keys())[:10]:  # Show first 10 keys
                    value = str(metadata[key])[:50] + "..." if len(str(metadata[key])) > 50 else metadata[key]
                    self.logger.info(f"  {key}: {value}")
            
            # Date analysis
            if published_date:
                # Check if fresh (within 7 days)
                if published_date.tzinfo is None:
                    comparison_cutoff = cutoff_date.replace(tzinfo=None)
                else:
                    comparison_cutoff = cutoff_date
                
                if published_date > comparison_cutoff:
                    fresh_count += 1
                    self.logger.info(f"  ✅ FRESH - newer than {comparison_cutoff.isoformat()}")
                else:
                    self.logger.info(f"  ❌ OLD - older than {comparison_cutoff.isoformat()}")
                
                # Check if July 2025
                if published_date.year == 2025 and published_date.month == 7:
                    july_2025_count += 1
                    self.logger.info(f"  🎯 JULY 2025 ARTICLE!")
            else:
                self.logger.info(f"  ⚠️  NO DATE FOUND")
        
        # Summary
        self.logger.info(f"\n--- SUMMARY FOR {site_name.upper()} ---")
        self.logger.info(f"Total results: {total}")
        self.logger.info(f"Fresh articles (< 7 days): {fresh_count}")
        self.logger.info(f"July 2025 articles: {july_2025_count}")
        
        success_rate = (fresh_count / total * 100) if total > 0 else 0
        self.logger.info(f"Fresh content rate: {success_rate:.1f}%")
        
        if july_2025_count > 0:
            self.logger.info(f"🎉 SUCCESS: Found {july_2025_count} July 2025 articles!")
        else:
            self.logger.warning("⚠️  No July 2025 articles found")

async def main():
    """Test search for both sites"""
    searcher = FirecrawlSearchTest()
    
    # Test configurations
    test_searches = [
        {
            'site': 'ai21.com',
            'name': 'AI21 Labs',
            'search_terms': 'AI blog news',
            'time_filter': 'qdr:w',  # Past week
            'limit': 15
        },
        {
            'site': 'aibusiness.com', 
            'name': 'AI Business',
            'search_terms': 'AI news artificial intelligence',
            'time_filter': 'qdr:w',  # Past week
            'limit': 20
        }
    ]
    
    for test_config in test_searches:
        # Search the site
        results = await searcher.search_site(
            site_domain=test_config['site'],
            search_terms=test_config['search_terms'],
            time_filter=test_config['time_filter'],
            limit=test_config['limit']
        )
        
        # Analyze results
        searcher.analyze_search_results(results, test_config['name'])
        
        print("\n" + "="*80 + "\n")

if __name__ == "__main__":
    asyncio.run(main())