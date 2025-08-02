#!/usr/bin/env python3
"""
Test System Clean State - Проверка что система стартует с чистой памятью
"""
import psutil
import os
import subprocess
from datetime import datetime


def get_memory_mb():
    """Получить текущее потребление памяти в MB"""
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / (1024 * 1024)


def get_system_memory():
    """Получить общее потребление памяти системой"""
    memory = psutil.virtual_memory()
    return {
        'total': memory.total / (1024**3),  # GB
        'used': memory.used / (1024**3),    # GB
        'percent': memory.percent,
        'available': memory.available / (1024**3)  # GB
    }


def kill_existing_python_processes():
    """Убить существующие Python процессы нашего проекта"""
    killed = 0
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            if proc.info['name'] in ['python', 'python3']:
                cmdline = ' '.join(proc.info['cmdline'] or [])
                if 'ai-news-parser' in cmdline or 'main.py' in cmdline or 'crawl' in cmdline:
                    print(f"🔪 Killing process {proc.info['pid']}: {cmdline[:80]}...")
                    proc.kill()
                    killed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    
    return killed


def main():
    """Main test function"""
    print("🧹 System Clean State Test")
    print("=" * 50)
    
    # 1. Check system memory before cleanup
    sys_mem = get_system_memory()
    print(f"System memory before cleanup:")
    print(f"  Used: {sys_mem['used']:.1f}GB ({sys_mem['percent']:.1f}%)")
    print(f"  Available: {sys_mem['available']:.1f}GB")
    
    # 2. Kill existing processes
    print(f"\n🔪 Killing existing Python processes...")
    killed = kill_existing_python_processes()
    print(f"Killed {killed} processes")
    
    if killed > 0:
        import time
        print("⏳ Waiting 3 seconds for processes to clean up...")
        time.sleep(3)
    
    # 3. Check system memory after cleanup
    sys_mem_after = get_system_memory()
    print(f"\nSystem memory after cleanup:")
    print(f"  Used: {sys_mem_after['used']:.1f}GB ({sys_mem_after['percent']:.1f}%)")
    print(f"  Available: {sys_mem_after['available']:.1f}GB")
    
    memory_freed = sys_mem['used'] - sys_mem_after['used']
    if memory_freed > 0.5:  # More than 500MB freed
        print(f"💾 Freed {memory_freed:.1f}GB of memory!")
    else:
        print(f"ℹ️  Memory change: {memory_freed:.1f}GB")
    
    # 4. Test clean startup
    print(f"\n🚀 Testing clean startup...")
    
    baseline = get_memory_mb()
    print(f"Our process baseline: {baseline:.1f}MB")
    
    # Import basic modules
    from dotenv import load_dotenv
    load_dotenv()
    
    from centralized_logging import configure_logging
    configure_logging()
    
    after_logging = get_memory_mb()
    print(f"After logging setup: {after_logging:.1f}MB (+{after_logging-baseline:.1f}MB)")
    
    from crawl_service import CrawlService
    after_import = get_memory_mb()
    print(f"After CrawlService import: {after_import:.1f}MB (+{after_import-after_logging:.1f}MB)")
    
    # Create instance but don't use it
    service = CrawlService()
    after_create = get_memory_mb()
    print(f"After CrawlService create: {after_create:.1f}MB (+{after_create-after_import:.1f}MB)")
    
    # Check final memory
    final_mem = get_memory_mb()
    total_overhead = final_mem - baseline
    
    print(f"\n=== CLEAN STARTUP RESULTS ===")
    print(f"Baseline: {baseline:.1f}MB")
    print(f"Final: {final_mem:.1f}MB")
    print(f"Total overhead: {total_overhead:.1f}MB")
    
    if total_overhead < 100:  # Less than 100MB
        print("✅ CLEAN STARTUP: Memory usage normal")
    else:
        print(f"⚠️  HEAVY STARTUP: {total_overhead:.1f}MB overhead")
    
    # 5. Final system check
    final_sys_mem = get_system_memory()
    if final_sys_mem['percent'] < 80:
        print(f"✅ SYSTEM HEALTHY: {final_sys_mem['percent']:.1f}% memory used")
    else:
        print(f"⚠️  SYSTEM STRESSED: {final_sys_mem['percent']:.1f}% memory used")


if __name__ == "__main__":
    main()