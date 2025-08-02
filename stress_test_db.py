#!/usr/bin/env python3
"""
Stress test to reproduce the database connection issue
"""
import threading
import time
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent))

from monitoring.database import MonitoringDatabase

def test_get_source_metrics(thread_id, iterations=10):
    """Test source metrics in a thread"""
    try:
        db = MonitoringDatabase("/Users/skynet/Desktop/AI DEV/ainews/ai-news-parser/data/monitoring.db")
        print(f"Thread {thread_id}: Database initialized")
        
        for i in range(iterations):
            try:
                metrics = db.get_source_metrics()
                print(f"Thread {thread_id}, iteration {i}: Got {len(metrics)} source metrics")
                time.sleep(0.1)  # Small delay
            except Exception as e:
                print(f"Thread {thread_id}, iteration {i}: ERROR - {e}")
                return False
                
    except Exception as e:
        print(f"Thread {thread_id}: Failed to initialize - {e}")
        return False
    
    return True

def main():
    print("Starting stress test to reproduce 's.name' error...")
    
    # Test single-threaded first
    print("\n=== Single-threaded test ===")
    success = test_get_source_metrics(0, 20)
    print(f"Single-threaded result: {'SUCCESS' if success else 'FAILED'}")
    
    # Test multi-threaded
    print("\n=== Multi-threaded test ===")
    threads = []
    results = {}
    
    def thread_wrapper(thread_id):
        results[thread_id] = test_get_source_metrics(thread_id, 10)
    
    # Create 5 threads
    for i in range(1, 6):
        thread = threading.Thread(target=thread_wrapper, args=(i,))
        threads.append(thread)
        thread.start()
    
    # Wait for all threads
    for thread in threads:
        thread.join()
    
    # Check results
    successes = sum(1 for success in results.values() if success)
    print(f"\nMulti-threaded results: {successes}/{len(results)} threads succeeded")
    
    if successes < len(results):
        print("❌ Threading issues detected!")
        for thread_id, success in results.items():
            if not success:
                print(f"  Thread {thread_id} failed")
    else:
        print("✅ All threads succeeded")

if __name__ == "__main__":
    main()