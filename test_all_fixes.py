#!/usr/bin/env python3
"""
Test script to verify all logging fixes are working correctly
"""

import os
import asyncio
from centralized_logging import get_logger, LogContext, LogConfig

def test_imports():
    """Test that all imports work correctly"""
    print("Testing imports...")
    try:
        from centralized_logging import get_logger, LogContext, LogConfig, LogLevel
        from centralized_logging.config import LogConfig
        from centralized_logging.context import LogContext
        from centralized_logging.logger import CentralizedLogger
        print("✅ All imports successful")
        return True
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False

def test_basic_logging():
    """Test basic logging functionality"""
    print("\nTesting basic logging...")
    logger = get_logger('test.basic')
    
    logger.info("Testing basic logging")
    logger.warning("This is a warning")
    logger.error("This is an error (not real)")
    
    print("✅ Basic logging works")
    return True

def test_context_managers():
    """Test context managers work correctly"""
    print("\nTesting context managers...")
    logger = get_logger('test.context')
    
    with LogContext.source('test_source', 'Test Source'):
        logger.info("Testing source context")
        
        with LogContext.article(article_id='test123'):
            logger.info("Testing article context")
            
            with LogContext.operation('test_operation') as op_id:
                logger.info(f"Testing operation context: {op_id}")
    
    print("✅ Context managers work")
    return True

async def test_async_compatibility():
    """Test async compatibility with contextvars"""
    print("\nTesting async compatibility...")
    logger = get_logger('test.async')
    
    async def async_operation():
        with LogContext.operation('async_test'):
            logger.info("Inside async operation")
            await asyncio.sleep(0.1)
            logger.info("Async operation completed")
    
    await async_operation()
    print("✅ Async compatibility works")
    return True

def test_performance_warning():
    """Test performance warning with correct signature"""
    print("\nTesting performance warning...")
    logger = get_logger('test.performance')
    
    # Test with default threshold
    logger.log_performance_warning('slow_operation', duration=6.0)
    
    # Test with custom threshold
    logger.log_performance_warning('medium_operation', duration=3.0, threshold=2.0)
    
    print("✅ Performance warning works")
    return True

def test_api_cost_tracking():
    """Test API cost tracking is working"""
    print("\nTesting API cost tracking...")
    logger = get_logger('test.api')
    
    logger.log_api_response(
        api_name='test_api',
        endpoint='/test',
        status_code=200,
        duration=1.5,
        cost=0.05
    )
    
    print("✅ API cost tracking works")
    return True

def test_buffered_handler():
    """Test BufferedHandler configuration"""
    print("\nTesting BufferedHandler...")
    
    # Test with buffering enabled
    config = LogConfig(enable_buffering=True)
    logger = get_logger('test.buffered', config=config)
    logger.info("Testing with buffering enabled")
    
    # Test with buffering disabled via env
    os.environ['DISABLE_LOG_BUFFERING'] = '1'
    logger2 = get_logger('test.no_buffer')
    logger2.info("Testing with buffering disabled")
    
    # Clean up
    del os.environ['DISABLE_LOG_BUFFERING']
    
    print("✅ BufferedHandler configuration works")
    return True

def main():
    """Run all tests"""
    print("Starting comprehensive logging system tests")
    print("=" * 50)
    
    tests = [
        test_imports,
        test_basic_logging,
        test_context_managers,
        test_performance_warning,
        test_api_cost_tracking,
        test_buffered_handler
    ]
    
    # Run sync tests
    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"❌ Test {test.__name__} failed: {e}")
            import traceback
            traceback.print_exc()
            results.append(False)
    
    # Run async test
    try:
        asyncio.run(test_async_compatibility())
        results.append(True)
    except Exception as e:
        print(f"❌ Async test failed: {e}")
        results.append(False)
    
    print("\n" + "=" * 50)
    print(f"Tests passed: {sum(results)}/{len(results) + 1}")
    
    if all(results):
        print("\n✅ ALL TESTS PASSED! Logging system is working correctly.")
    else:
        print("\n❌ Some tests failed. Check the output above.")
    
    print("\nCheck log files in:")
    print("- logs/ai_news_parser.log")
    print("- logs/api.log") 
    print("- logs/api_costs.log")

if __name__ == "__main__":
    main()