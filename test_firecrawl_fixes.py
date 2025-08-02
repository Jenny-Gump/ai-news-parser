#!/usr/bin/env python3
"""
Test script to verify Firecrawl Extract API fixes
"""
import asyncio
import json
from dotenv import load_dotenv
from firecrawl_service import FirecrawlService
from centralized_logging import CentralizedLogger

# Load environment variables
load_dotenv()

logger = CentralizedLogger(name='test_firecrawl_fixes')


async def test_extract_api():
    """Test Extract API with correct parameters"""
    
    async with FirecrawlService() as fc:
        test_url = "https://techcrunch.com"
        
        # Test 1: Test with correct parameters
        logger.info("Test 1: Testing Extract API with correct parameters")
        try:
            result = await fc.extract_articles(test_url, {'id': 'techcrunch'})
            logger.info(f"Success! Found {result.get('valid_articles_count', 0)} articles")
            logger.info(f"Result keys: {list(result.keys())}")
        except Exception as e:
            logger.error(f"Test 1 failed: {e}")
        
        # Test 2: Test parameter validation with old format
        logger.info("\nTest 2: Testing parameter validation with old format")
        old_params = {
            'url': test_url,  # Should be 'urls'
            'systemPrompt': 'Extract articles',  # Should be 'prompt'
            'timeout': 30000  # Should be in scrapeOptions
        }
        
        try:
            validated_params = fc._validate_extract_params(old_params.copy())
            logger.info(f"Old params: {json.dumps(old_params, indent=2)}")
            logger.info(f"Validated params: {json.dumps(validated_params, indent=2)}")
            
            # Check if conversion worked
            assert 'urls' in validated_params and isinstance(validated_params['urls'], list)
            assert 'prompt' in validated_params
            assert 'scrapeOptions' in validated_params and 'timeout' in validated_params['scrapeOptions']
            logger.info("✓ Parameter validation working correctly!")
        except Exception as e:
            logger.error(f"Test 2 failed: {e}")
        
        # Test 3: Test with a site that might not be supported
        logger.info("\nTest 3: Testing error handling for unsupported site")
        try:
            # Using a site that might trigger "website no longer supported"
            test_params = {
                'urls': ['https://example-nonexistent-site.com'],
                'prompt': 'Extract articles',
                'schema': {"type": "object", "properties": {"articles": {"type": "array"}}},
                'scrapeOptions': {'timeout': 10000}
            }
            
            response = await fc._make_request('/extract', json=test_params, source_id='test')
            logger.info(f"Response: {response}")
        except Exception as e:
            logger.info(f"Expected error caught: {e}")
            if 'website' in str(e).lower() and 'supported' in str(e).lower():
                logger.info("✓ Error handling for unsupported websites working!")
            else:
                logger.warning(f"Different error than expected: {e}")
        
        # Test 4: Test Extract API response parsing
        logger.info("\nTest 4: Testing Extract API response structure")
        try:
            # Use a known good site
            test_url = "https://www.theverge.com"
            result = await fc.extract_articles(test_url, {'id': 'theverge'})
            
            # Check response structure
            assert 'success' in result
            assert 'articles' in result
            assert 'timestamp' in result
            
            if result['success'] and result['articles']:
                article = result['articles'][0]
                logger.info(f"Sample article: {json.dumps(article, indent=2)}")
                
                # Check article structure
                assert 'title' in article
                assert 'url' in article
                assert 'is_news_article' in article
                logger.info("✓ Extract API response structure correct!")
            else:
                logger.warning("No articles found, but structure is correct")
                
        except Exception as e:
            logger.error(f"Test 4 failed: {e}")


async def test_article_discovery_service():
    """Test ArticleDiscoveryService with fixes"""
    # from article_discovery_service import ArticleDiscoveryService  # Removed - old system
    
    logger.info("\n\nTesting ArticleDiscoveryService...")
    
    discovery = ArticleDiscoveryService()
    
    # Test with a single source
    test_source = {
        'id': 'techcrunch',
        'name': 'TechCrunch',
        'url': 'https://techcrunch.com'
    }
    
    try:
        result = await discovery.discover_articles_from_source(test_source)
        logger.info(f"Discovery result: {json.dumps(result, indent=2)}")
        
        if result['success']:
            logger.info("✓ ArticleDiscoveryService working with fixed parameters!")
        else:
            logger.warning(f"Discovery failed: {result.get('error')}")
            
    except Exception as e:
        logger.error(f"ArticleDiscoveryService test failed: {e}")


async def main():
    logger.info("Starting Firecrawl Extract API fixes test...\n")
    
    # Test FirecrawlService fixes
    await test_extract_api()
    
    # Test ArticleDiscoveryService fixes
    await test_article_discovery_service()
    
    logger.info("\n\nAll tests completed!")


if __name__ == "__main__":
    asyncio.run(main())