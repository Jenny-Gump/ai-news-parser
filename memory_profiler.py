#!/usr/bin/env python3
"""
Memory Profiler - Анализ потребления памяти при запуске системы
"""
import psutil
import os
import gc
from datetime import datetime


def get_memory_mb():
    """Получить текущее потребление памяти в MB"""
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / (1024 * 1024)


def log_memory(step_name):
    """Логировать потребление памяти для текущего шага"""
    memory_mb = get_memory_mb()
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {step_name}: {memory_mb:.1f}MB")
    return memory_mb


def main():
    """Профилирование памяти по шагам инициализации"""
    print("=== AI News Parser Memory Profiler ===")
    
    # Baseline
    baseline = log_memory("BASELINE (Python startup)")
    
    # Step 1: Basic imports
    log_memory("1. Basic imports...")
    import sys
    import time
    from datetime import datetime
    from dotenv import load_dotenv
    load_dotenv()
    log_memory("1. ✓ Basic imports done")
    
    # Step 2: Centralized logging
    log_memory("2. Loading centralized logging...")
    from centralized_logging import get_logger, LogContext, configure_logging
    configure_logging()  # This might be heavy!
    log_memory("2. ✓ Centralized logging loaded")
    
    # Step 3: Database
    log_memory("3. Loading database...")
    from database import Database
    db = Database()
    log_memory("3. ✓ Database loaded")
    
    # Step 4: Config
    log_memory("4. Loading config...")
    from config import Config
    log_memory("4. ✓ Config loaded")
    
    # Step 5: Monitoring (SUSPECT!)
    log_memory("5. Loading monitoring...")
    from monitoring.integration import MonitoringIntegration
    log_memory("5.1 ✓ MonitoringIntegration imported")
    
    monitoring = MonitoringIntegration()
    current_memory = log_memory("5.2 ✓ MonitoringIntegration initialized")
    
    # Check if monitoring is the culprit
    monitoring_overhead = current_memory - baseline
    if monitoring_overhead > 1000:  # More than 1GB
        print(f"🚨 MONITORING OVERHEAD: {monitoring_overhead:.1f}MB - PROBABLE LEAK!")
    
    # Step 6: Crawl service
    log_memory("6. Loading crawl service...")
    from crawl_service import CrawlService
    service = CrawlService()
    log_memory("6. ✓ CrawlService loaded")
    
    # Step 7: Parser
    log_memory("7. Loading unified parser...")
    from unified_crawl_parser import UnifiedCrawlParser
    parser = UnifiedCrawlParser(monitoring_integration=monitoring)
    log_memory("7. ✓ UnifiedCrawlParser loaded")
    
    # Final memory check
    final_memory = log_memory("FINAL MEMORY")
    total_overhead = final_memory - baseline
    
    print(f"\n=== SUMMARY ===")
    print(f"Baseline memory: {baseline:.1f}MB")
    print(f"Final memory: {final_memory:.1f}MB")
    print(f"Total overhead: {total_overhead:.1f}MB")
    
    if total_overhead > 2000:  # More than 2GB is suspicious
        print(f"🚨 HIGH MEMORY USAGE: {total_overhead:.1f}MB - INVESTIGATE!")
        
        # Force garbage collection and check again
        gc.collect()
        gc_memory = log_memory("AFTER GC")
        gc_saved = final_memory - gc_memory
        if gc_saved > 100:  # Saved more than 100MB
            print(f"💾 GC saved {gc_saved:.1f}MB - possible memory leak!")
    else:
        print(f"✅ Memory usage looks normal: {total_overhead:.1f}MB")


if __name__ == "__main__":
    main()