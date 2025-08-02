#!/usr/bin/env python3
"""
Test script to verify logger fixes for file descriptor leaks
"""
import sys
import os
import time
import subprocess

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from centralized_logging import get_logger

def count_open_files():
    """Count open files for current process"""
    try:
        pid = os.getpid()
        result = subprocess.run(['lsof', '-p', str(pid)], 
                              capture_output=True, text=True)
        if result.returncode == 0:
            lines = result.stdout.strip().split('\n')
            return len([l for l in lines if 'ai_news_parser.log' in l])
        return 0
    except Exception:
        return 0

def test_logger_reuse():
    """Test that logger instances are reused (singleton pattern)"""
    print("Testing logger instance reuse...")
    
    # Create multiple loggers with same name
    logger1 = get_logger("test_logger")
    logger2 = get_logger("test_logger") 
    logger3 = get_logger("test_logger")
    
    # Should be same instance
    if logger1 is logger2 is logger3:
        print("✅ Logger singleton pattern works")
        return True
    else:
        print("❌ Logger singleton pattern failed")
        return False

def test_file_descriptor_leaks():
    """Test for file descriptor leaks"""
    print("Testing file descriptor management...")
    
    initial_count = count_open_files()
    print(f"Initial open files: {initial_count}")
    
    # Create multiple loggers
    loggers = []
    for i in range(10):
        logger = get_logger(f"test_logger_{i}")
        logger.info(f"Test message {i}")
        loggers.append(logger)
    
    mid_count = count_open_files()
    print(f"After creating 10 loggers: {mid_count}")
    
    # Clean up loggers
    for logger in loggers:
        if hasattr(logger, 'close'):
            logger.close()
    
    time.sleep(1)  # Allow cleanup
    final_count = count_open_files()
    print(f"After cleanup: {final_count}")
    
    # Check if file descriptors were cleaned up
    if final_count <= initial_count + 2:  # Allow some margin
        print("✅ File descriptor cleanup works")
        return True
    else:
        print(f"❌ File descriptor leak: {final_count - initial_count} descriptors not cleaned")
        return False

def test_thread_cleanup():
    """Test that background threads are properly stopped"""
    print("Testing thread cleanup...")
    
    import threading
    initial_threads = threading.active_count()
    print(f"Initial thread count: {initial_threads}")
    
    # Create logger with buffered handlers
    logger = get_logger("thread_test")
    logger.info("Test message for thread test")
    
    mid_threads = threading.active_count()
    print(f"After logger creation: {mid_threads}")
    
    # Close logger
    if hasattr(logger, 'close'):
        logger.close()
    
    time.sleep(2)  # Allow threads to stop
    final_threads = threading.active_count()
    print(f"After cleanup: {final_threads}")
    
    # Check if threads were cleaned up
    if final_threads <= initial_threads + 1:  # Allow some margin
        print("✅ Thread cleanup works")
        return True
    else:
        print(f"❌ Thread leak: {final_threads - initial_threads} threads not cleaned")
        return False

def main():
    """Run all tests"""
    print("=" * 50)
    print("Testing Logger Fixes")
    print("=" * 50)
    
    tests = [
        test_logger_reuse,
        test_file_descriptor_leaks,
        test_thread_cleanup
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            if test():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"❌ Test {test.__name__} failed with exception: {e}")
            failed += 1
        print()
    
    print("=" * 50)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 50)
    
    if failed == 0:
        print("🎉 All tests passed! Logger fixes are working.")
        sys.exit(0)
    else:
        print("💥 Some tests failed. Logger fixes need more work.")
        sys.exit(1)

if __name__ == "__main__":
    main()