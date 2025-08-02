#!/usr/bin/env python3
"""
Runtime Memory Leak Detector - Тест утечки памяти в процессе работы
"""
import asyncio
import psutil
import os
import gc
import time
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from crawl_service import CrawlService
from unified_crawl_parser import UnifiedCrawlParser
from monitoring.integration import MonitoringIntegration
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


async def test_single_source_leak():
    """Тест утечки памяти на одном источнике"""
    print("=== Testing Single Source Memory Leak ===")
    
    # Setup
    configure_logging()
    monitoring = MonitoringIntegration()
    parser = UnifiedCrawlParser(monitoring_integration=monitoring)
    
    baseline = log_memory("BASELINE after setup")
    
    # Test source - небольшой источник для быстрого теста
    test_source = {
        'id': 'adidas_ai',
        'name': 'Adidas News Archive', 
        'url': 'https://www.adidas-group.com/en/media/news-archive/'
    }
    
    for iteration in range(3):  # 3 итерации для выявления утечки
        print(f"\n--- Iteration {iteration + 1} ---")
        
        memory_before = log_memory(f"BEFORE iteration {iteration + 1}")
        
        # Parse single source
        try:
            result = await parser.parse_sources(
                source_ids=[test_source['id']], 
                days_back=3
            )
            
            memory_after = log_memory(f"AFTER iteration {iteration + 1}")
            
            # Check leak
            leak_mb = memory_after - memory_before
            if leak_mb > 50:  # More than 50MB per iteration is suspicious
                print(f"🚨 LEAK DETECTED: {leak_mb:.1f}MB per iteration!")
            else:
                print(f"✅ Memory usage normal: +{leak_mb:.1f}MB")
                
            # Force cleanup
            gc.collect()
            memory_gc = log_memory(f"AFTER GC iteration {iteration + 1}")
            gc_saved = memory_after - memory_gc
            if gc_saved > 10:
                print(f"💾 GC saved {gc_saved:.1f}MB")
                
        except Exception as e:
            print(f"❌ Error in iteration {iteration + 1}: {e}")
            log_memory(f"ERROR iteration {iteration + 1}")
        
        # Small delay between iterations
        await asyncio.sleep(2)
    
    final_memory = log_memory("FINAL MEMORY")
    total_leak = final_memory - baseline
    
    print(f"\n=== LEAK SUMMARY ===")
    print(f"Baseline: {baseline:.1f}MB")
    print(f"Final: {final_memory:.1f}MB") 
    print(f"Total leak: {total_leak:.1f}MB over 3 iterations")
    print(f"Average leak per iteration: {total_leak/3:.1f}MB")
    
    if total_leak > 150:  # More than 150MB total is suspicious
        print(f"🚨 SIGNIFICANT LEAK DETECTED: {total_leak:.1f}MB")
        return True
    else:
        print(f"✅ Memory usage acceptable: {total_leak:.1f}MB")
        return False


async def test_crawl_service_leak():
    """Тест утечки памяти в CrawlService напрямую"""
    print("\n=== Testing CrawlService Memory Leak ===")
                       
    baseline = log_memory("BASELINE CrawlService test")
    
    test_source = {
        'id': 'adidas_ai',
        'name': 'Adidas News Archive',
        'url': 'https://www.adidas-group.com/en/media/news-archive/',
        'crawl_settings': {
            'limit': 5,  # Мало статей для быстрого теста
            'maxDepth': 2
        }
    }
    
    for iteration in range(3):
        print(f"\n--- CrawlService Iteration {iteration + 1} ---")
        
        memory_before = log_memory(f"BEFORE crawl {iteration + 1}")
        
        # Directly test CrawlService
        async with CrawlService() as service:
            try:
                # Start crawl
                crawl_id = await service.start_crawl(test_source)
                
                if crawl_id:
                    # Wait for completion
                    result = await service.wait_for_crawl(crawl_id, timeout=60)
                    
                    if result['success']:
                        print(f"Crawl {iteration + 1} successful: {result.get('total', 0)} items")
                    else:
                        print(f"Crawl {iteration + 1} failed: {result.get('error', 'Unknown')}")
                        
                    # Test cleanup
                    try:
                        await service.cleanup_after_crawl()
                        print(f"✅ Cleanup successful for iteration {iteration + 1}")
                    except Exception as cleanup_err:
                        print(f"❌ Cleanup failed: {cleanup_err}")
                        
                else:
                    print(f"Failed to start crawl {iteration + 1}")
                    
            except Exception as e:
                print(f"❌ Crawl error {iteration + 1}: {e}")
                
        memory_after = log_memory(f"AFTER crawl {iteration + 1}")
        
        # Check individual leak
        leak_mb = memory_after - memory_before  
        if leak_mb > 100:  # More than 100MB per crawl
            print(f"🚨 CRAWL LEAK: {leak_mb:.1f}MB per crawl!")
        else:
            print(f"✅ Crawl memory normal: +{leak_mb:.1f}MB")
            
        # Force GC
        gc.collect()
        await asyncio.sleep(1)
    
    final_memory = log_memory("FINAL CrawlService memory")
    total_leak = final_memory - baseline
    
    print(f"\n=== CRAWL SERVICE LEAK SUMMARY ===")
    print(f"Baseline: {baseline:.1f}MB")
    print(f"Final: {final_memory:.1f}MB")
    print(f"Total leak: {total_leak:.1f}MB over 3 crawls")
    
    if total_leak > 200:  # More than 200MB is definitely a leak
        print(f"🚨 CRAWL SERVICE LEAK CONFIRMED: {total_leak:.1f}MB")
        return True
    else:
        print(f"✅ CrawlService memory acceptable: {total_leak:.1f}MB")
        return False


async def main():
    """Основная функция тестирования утечек"""
    print("🔍 Runtime Memory Leak Detection Started")
    print("=" * 50)
    
    # Test 1: Full parser with single source
    parser_leak = await test_single_source_leak()
    
    # Test 2: CrawlService directly  
    crawl_leak = await test_crawl_service_leak()
    
    print("\n" + "=" * 50)
    print("🔍 FINAL DIAGNOSIS")
    print("=" * 50)
    
    if parser_leak and crawl_leak:
        print("🚨 BOTH parser and CrawlService have memory leaks!")
        print("   Priority: Fix CrawlService first, then parser")
    elif crawl_leak:
        print("🚨 CrawlService has memory leak!")
        print("   Focus: HTTP connections, Firecrawl responses")
    elif parser_leak:
        print("🚨 Parser has memory leak!")
        print("   Focus: Article processing, database operations")
    else:
        print("✅ No significant memory leaks detected")
        print("   The 7GB issue might be from:")
        print("   - Previous runs not cleaned up")
        print("   - Large batch processing")
        print("   - External monitoring processes")


if __name__ == "__main__":
    asyncio.run(main())