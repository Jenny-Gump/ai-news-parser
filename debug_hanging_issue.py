#!/usr/bin/env python3
"""
Debug script to test and fix the hanging issue after API cost tracking
"""

import asyncio
import time
from centralized_logging import CentralizedLogger, LogConfig
from firecrawl_service import FirecrawlService
from config import Config

def test_extract_article_links():
    """Test the _extract_article_links function specifically"""
    
    # Initialize logger with proper config
    log_config = LogConfig()
    logger = CentralizedLogger(log_config, 'debug_test')
    
    # Mock response data similar to what Firecrawl returns
    mock_data = {
        'markdown': """
        # 500 Startups AI Blog
        
        - [AI Startups: The Future of Innovation](https://500.co/content/ai-startups-future)
        - [Machine Learning in Venture Capital](https://500.co/content/ml-venture-capital)
        - [Deep Tech Investment Trends](https://500.co/content/deep-tech-trends)
        
        [Newsletter](https://500.co/newsletter-subscribe)
        [Portfolio](https://500.co/portfolio)
        """,
        'links': [
            {
                'url': 'https://500.co/content/ai-startups-future',
                'text': 'AI Startups: The Future of Innovation'
            },
            {
                'url': 'https://500.co/content/ml-venture-capital', 
                'text': 'Machine Learning in Venture Capital'
            },
            {
                'url': 'https://500.co/newsletter-subscribe',
                'text': 'Newsletter'
            }
        ]
    }
    
    # Mock source config for 500.co
    source_config = {
        'id': '500_startups_ai',
        'name': '500 Startups AI Blog',
        'article_patterns': ['/content/']
    }
    
    base_url = 'https://500.co/blog/ai-startups/'
    
    print("Testing _extract_article_links function...")
    print(f"Mock data: {len(mock_data.get('markdown', ''))} chars markdown, {len(mock_data.get('links', []))} links")
    
    # Test the function directly without initializing full service
    try:
        print("Calling _extract_article_links...")
        start_time = time.time()
        
        # Import the function directly to avoid API key requirement
        import sys
        import os
        sys.path.append(os.path.dirname(__file__))
        
        # Create a mock FirecrawlService instance just for the method
        class MockFirecrawlService:
            def _extract_article_links(self, result, base_url, source_config):
                """Copy of the actual method from firecrawl_service.py"""
                import re
                from urllib.parse import urljoin
                
                content = result.get('markdown', '')
                links = result.get('links', [])
                
                article_links = []
                seen_urls = set()
                
                # Pattern matching for article URLs - Updated for modern sites
                article_patterns = source_config.get('article_patterns', [
                    r'/\d{4}/\d{2}/',  # Date-based URLs
                    r'/article/',
                    r'/post/',
                    r'/blog/',
                    r'/news/',
                    r'/story/',
                    r'/content/',      # 500.co uses /content/article-name
                    # Modern patterns
                    r'/products/',     # Google Blog uses /products/gemini/...
                    r'/technology/',   # Google Blog uses /technology/ai/...
                    r'/research/',     # Google Blog uses /technology/research/...
                    r'/ai/',           # AI-specific paths
                    r'/gemini/',       # Gemini-specific content
                    # Generic patterns for any path with content
                    r'/.+/.+',         # Any path with at least 2 segments
                ])
                
                # Extract from markdown links
                markdown_links = re.findall(r'\[([^\]]+)\]\(([^\)]+)\)', content)
                for title, url in markdown_links:
                    if url.startswith('/'):
                        url = urljoin(base_url, url)
                    elif not url.startswith('http'):
                        continue
                        
                    # Check if it's an article URL and not navigation
                    if any(re.search(pattern, url) for pattern in article_patterns):
                        # Skip only specific navigation/category pages 
                        skip_patterns = [
                            r'/newsletter-subscribe',   # Newsletter signup
                            r'/#',                      # Fragment links
                            r'/portfolio$',             # Main portfolio page (not articles)
                            r'/focus/[^/]+$',          # Focus pages like /focus/ai (not articles)
                            r'/images/',                # Image files
                            r'\.(jpg|png|gif|svg|css|js)$',  # Static files
                        ]
                        
                        is_navigation = any(re.search(skip, url) for skip in skip_patterns)
                        
                        if not is_navigation and url not in seen_urls and base_url.split('/')[2] in url:
                            seen_urls.add(url)
                            article_links.append({
                                'url': url,
                                'title': title.strip(),
                                'source': 'markdown'
                            })
                            
                # Also check links from API response
                for link in links:
                    if isinstance(link, dict):
                        url = link.get('url', link.get('href', ''))
                        title = link.get('text', '')
                    else:
                        url = str(link)
                        title = ''
                        
                    if url.startswith('/'):
                        url = urljoin(base_url, url)
                        
                    if any(re.search(pattern, url) for pattern in article_patterns):
                        # Skip only specific navigation/category pages 
                        skip_patterns = [
                            r'/newsletter-subscribe',   # Newsletter signup
                            r'/#',                      # Fragment links
                            r'/portfolio$',             # Main portfolio page (not articles)
                            r'/focus/[^/]+$',          # Focus pages like /focus/ai (not articles)
                            r'/images/',                # Image files
                            r'\.(jpg|png|gif|svg|css|js)$',  # Static files
                        ]
                        
                        is_navigation = any(re.search(skip, url) for skip in skip_patterns)
                        
                        if not is_navigation and url not in seen_urls and base_url.split('/')[2] in url:
                            seen_urls.add(url)
                            article_links.append({
                                'url': url,
                                'title': title,
                                'source': 'links'
                            })
                            
                return article_links[:50]  # Limit to 50 most recent articles
        
        service = MockFirecrawlService()
        article_links = service._extract_article_links(mock_data, base_url, source_config)
        
        duration = time.time() - start_time
        print(f"✅ _extract_article_links completed in {duration:.3f}s")
        print(f"Found {len(article_links)} article links:")
        
        for i, link in enumerate(article_links, 1):
            print(f"  {i}. {link['title']} -> {link['url']}")
            
        return True
        
    except Exception as e:
        print(f"❌ _extract_article_links failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_log_metrics():
    """Test if log_metrics is causing the hanging"""
    print("\nTesting log_metrics function...")
    
    log_config = LogConfig()
    logger = CentralizedLogger(log_config, 'debug_test')
    
    try:
        print("Calling log_metrics...")
        start_time = time.time()
        
        logger.log_metrics(
            'test_metric',
            1.23,
            tags={'source': '500_startups_ai'}
        )
        
        duration = time.time() - start_time
        print(f"✅ log_metrics completed in {duration:.3f}s")
        return True
        
    except Exception as e:
        print(f"❌ log_metrics failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_full_metadata_sequence():
    """Test the full sequence that hangs in production"""
    print("\nTesting full metadata sequence...")
    
    config = Config()
    
    async with FirecrawlService() as service:
        # Use a simple source that should work
        source_config = {
            'id': '500_startups_ai',
            'name': '500 Startups AI Blog',
            'url': 'https://500.co/blog/ai-startups/',
            'article_patterns': ['/content/']
        }
        
        try:
            print("Calling scrape_metadata...")
            start_time = time.time()
            
            result = await service.scrape_metadata(
                source_config['url'],
                source_config
            )
            
            duration = time.time() - start_time
            print(f"✅ scrape_metadata completed in {duration:.3f}s")
            print(f"Success: {result['success']}")
            if result['success']:
                print(f"Found {len(result['article_links'])} articles")
            return True
            
        except Exception as e:
            print(f"❌ scrape_metadata failed: {e}")
            import traceback
            traceback.print_exc()
            return False

if __name__ == "__main__":
    print("🔍 Debugging hanging issue after API cost tracking\n")
    
    # Test individual components
    success_1 = test_extract_article_links()
    success_2 = test_log_metrics()
    
    # Test full sequence if components work
    if success_1 and success_2:
        print("\n" + "="*50)
        print("Individual components work, testing full sequence...")
        success_3 = asyncio.run(test_full_metadata_sequence())
        
        if success_3:
            print("\n✅ All tests passed! The hanging issue may be resolved.")
        else:
            print("\n❌ Full sequence still hangs - issue is in async context")
    else:
        print("\n❌ Basic components failed - issue is not in async context")