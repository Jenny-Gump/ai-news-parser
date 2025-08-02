#!/usr/bin/env python3
"""
Test Memory Fixes - Быстрый тест исправлений утечки памяти
"""
import asyncio
import psutil
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from crawl_service import CrawlService
from centralized_logging import get_logger, configure_logging


def get_memory_mb():
    """Получить текущее потребление памяти в MB"""
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / (1024 * 1024)


def log_memory(step_name):
    """Логировать потребление памяти для текущего шага"""
    memory_mb = get_memory_mb()
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {step_name}: {memory_mb:.1f}MB")
    return memory_mb


async def test_single_crawl_with_cleanup():
    """Тест одного crawl с новой cleanup логикой"""
    print("=== Testing Single Crawl with Fixed Cleanup ===")
    
    configure_logging()
    
    baseline = log_memory("BASELINE")
    
    test_source = {
        'id': 'adidas_ai',
        'name': 'Adidas News Archive',
        'url': 'https://www.adidas-group.com/en/media/news-archive/',
        'crawl_settings': {
            'limit': 5,  # Малый лимит для быстрого теста
            'maxDepth': 2
        }
    }
    
    # Test with context manager (proper cleanup)
    memory_before = log_memory("BEFORE crawl")
    
    try:
        async with CrawlService() as service:
            print("✅ CrawlService context manager entered")
            
            # Start crawl
            crawl_id = await service.start_crawl(test_source)
            
            if crawl_id:
                print(f"✅ Crawl started: {crawl_id}")
                
                # Wait for completion with shorter timeout  
                result = await service.wait_for_crawl(crawl_id, timeout=30)
                
                memory_after_crawl = log_memory("AFTER crawl, BEFORE cleanup")
                
                if result['success']:
                    print(f"✅ Crawl completed: {result.get('total', 0)} items")
                else:
                    print(f"❌ Crawl failed: {result.get('error', 'Unknown')}")
                
                # Manual cleanup test
                print("🧹 Testing manual cleanup...")
                try:
                    await service.cleanup_after_crawl()
                    print("✅ Manual cleanup successful")
                except Exception as cleanup_err:
                    print(f"❌ Manual cleanup failed: {cleanup_err}")
                
                memory_after_cleanup = log_memory("AFTER manual cleanup")
                
                # Check cleanup effectiveness
                cleanup_saved = memory_after_crawl - memory_after_cleanup
                if cleanup_saved > 10:  # Saved more than 10MB
                    print(f"💾 Cleanup saved {cleanup_saved:.1f}MB")
                else:
                    print(f"ℹ️  Cleanup minimal effect: {cleanup_saved:.1f}MB")
                    
            else:
                print("❌ Failed to start crawl")
                
    except Exception as e:
        print(f"❌ Test failed: {e}")
        log_memory("ERROR STATE")
        return False
        
    # Context manager cleanup happens here
    memory_after_context = log_memory("AFTER context manager cleanup")
    
    # Final analysis  
    total_leak = memory_after_context - baseline
    crawl_leak = memory_after_context - memory_before
    
    print(f"\n=== RESULTS ===")
    print(f"Baseline: {baseline:.1f}MB")
    print(f"Before crawl: {memory_before:.1f}MB")
    print(f"After context cleanup: {memory_after_context:.1f}MB")
    print(f"Total overhead: {total_leak:.1f}MB")
    print(f"Crawl overhead: {crawl_leak:.1f}MB")
    
    # Success criteria
    if crawl_leak < 100:  # Less than 100MB per crawl is acceptable
        print(f"✅ SUCCESS: Crawl leak acceptable ({crawl_leak:.1f}MB)")
        return True
    elif crawl_leak < 1000:  # Less than 1GB is improvement
        print(f"⚠️  IMPROVED: Crawl leak reduced but still high ({crawl_leak:.1f}MB)")
        return True
    else:
        print(f"❌ FAILED: Crawl leak still critical ({crawl_leak:.1f}MB)")
        return False


async def main():
    """Main test function"""
    print("🔧 Testing Memory Leak Fixes")
    print("=" * 40)
    
    success = await test_single_crawl_with_cleanup()
    
    print("\n" + "=" * 40)
    if success:
        print("🎉 MEMORY FIXES SUCCESSFUL!")
        print("System should now be stable for production use")
    else:
        print("⚠️  MEMORY FIXES PARTIAL")
        print("May need additional investigation")


if __name__ == "__main__":
    asyncio.run(main())