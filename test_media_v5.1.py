#!/usr/bin/env python3
"""
Quick test for AI News Parser v5.1.0 Media Processing
Tests media extraction without database dependencies
"""
import asyncio
import aiohttp
from async_media_processor import AsyncMediaProcessor
from firecrawl_service import FirecrawlService


async def test_media_extraction():
    """Test media URL extraction from content"""
    
    print("🧪 Testing media extraction...")
    
    processor = AsyncMediaProcessor()
    
    # Test content with various media types
    test_content = """
# AI News Article with Media

This article contains several media types:

![OpenAI Logo](https://cdn.openai.com/API/logo-openai.svg)

![Test Image](https://httpbin.org/image/png)

Some content here...

![Another Image](https://via.placeholder.com/300x200.jpg)
    """
    
    test_html = """
    <div>
        <h1>AI News Article</h1>
        <img src="https://httpbin.org/image/jpeg" alt="Test JPEG" width="400" height="300">
        <p>Some content</p>
        <video src="https://sample-videos.com/zip/10/mp4/SampleVideo_1280x720_1mb.mp4" poster="https://sample-videos.com/img/Sample-jpg-image-1mb.jpg"></video>
        <iframe src="https://www.youtube.com/embed/dQw4w9WgXcQ" width="560" height="315"></iframe>
    </div>
    """
    
    # Extract media URLs
    media_urls = processor._extract_media_urls(test_content, test_html, "https://example.com")
    
    print(f"📊 Found {len(media_urls)} media items:")
    for i, media in enumerate(media_urls, 1):
        print(f"  {i}. {media['type']}: {media['url'][:80]}...")
        if media['alt_text']:
            print(f"     Alt: {media['alt_text']}")
        print(f"     Source: {media['source']}")
    
    # Test media type counting
    type_counts = processor._count_media_types(media_urls)
    print(f"\n📈 Media types: {type_counts}")
    
    return media_urls


def test_firecrawl_media_extraction():
    """Test enhanced media extraction from FirecrawlService"""
    
    print("\n🔥 Testing Firecrawl enhanced media extraction...")
    
    # Simulate Firecrawl API response
    mock_result = {
        'data': {
            'markdown': """
# Test Article

![Main Image](https://example.com/main.jpg)

Some content with an image.
            """,
            'html': """
            <div>
                <h1>Test Article</h1>
                <img src="https://example.com/main.jpg" alt="Main Image" width="600" height="400">
                <picture>
                    <source srcset="https://example.com/hero-desktop.webp" media="(min-width: 768px)">
                    <source srcset="https://example.com/hero-mobile.webp" media="(max-width: 767px)">
                    <img src="https://example.com/hero-fallback.jpg" alt="Hero image">
                </picture>
                <p>Some content</p>
                <iframe src="https://www.youtube.com/embed/test123" width="560" height="315"></iframe>
            </div>
            """,
            'metadata': {
                'title': 'Test Article',
                'image': 'https://example.com/og-image.jpg'
            }
        }
    }
    
    service = FirecrawlService()
    media_items = service.extract_enhanced_media(
        mock_result, 
        mock_result['data']['html'], 
        mock_result['data']['markdown'], 
        'https://example.com'
    )
    
    print(f"📊 Enhanced extraction found {len(media_items)} media items:")
    for i, item in enumerate(media_items, 1):
        print(f"  {i}. {item['type']}: {item['url'][:80]}...")
        if item['alt_text']:
            print(f"     Alt: {item['alt_text']}")
        print(f"     Source: {item['source']}")
        if item.get('metadata'):
            print(f"     Metadata: {item['metadata']}")
    
    return media_items


def test_media_stats():
    """Test media statistics"""
    
    print("\n📊 Testing media statistics...")
    
    processor = AsyncMediaProcessor()
    stats = processor.get_media_stats()
    
    print("Current media stats:")
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    return stats


async def main():
    """Main test function"""
    
    print("🚀 AI News Parser v5.1.0 - Media Processing Test")
    print("=" * 60)
    
    # Test 1: Basic media extraction
    media_urls = await test_media_extraction()
    
    # Test 2: Enhanced Firecrawl extraction
    enhanced_media = test_firecrawl_media_extraction()
    
    # Test 3: Media statistics
    stats = test_media_stats()
    
    print("\n" + "=" * 60)
    print("🎉 All tests completed successfully!")
    print(f"📊 Summary:")
    print(f"  • Basic extraction: {len(media_urls)} items")
    print(f"  • Enhanced extraction: {len(enhanced_media)} items")
    print(f"  • Current DB stats: {stats['total_media']} total media")


if __name__ == "__main__":
    asyncio.run(main())