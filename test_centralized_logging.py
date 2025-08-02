#!/usr/bin/env python3
"""
Test script for the centralized logging system

Run this to verify the logging infrastructure is working correctly.
"""

import time
import random
import sys
import os

# Add the project directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import from centralized_logging package
from centralized_logging.logger import get_logger
from centralized_logging.context import LogContext
from centralized_logging.config import LogConfig


def test_basic_logging():
    """Test basic logging functionality"""
    print("\n=== Testing Basic Logging ===")
    logger = get_logger('test.basic')
    
    logger.debug("This is a debug message")
    logger.info("This is an info message")
    logger.warning("This is a warning message")
    logger.error("This is an error message")
    
    # Test with extra data
    logger.info("User action logged", user_id="12345", action="login", ip="192.168.1.1")
    
    print("✓ Basic logging test completed")


def test_context_logging():
    """Test context-aware logging"""
    print("\n=== Testing Context Logging ===")
    logger = get_logger('test.context')
    
    with LogContext.source('techcrunch', 'TechCrunch'):
        logger.info("Processing source")
        
        with LogContext.article(article_id='test-123', article_url='https://example.com'):
            logger.info("Processing article with nested context")
            
            with LogContext.operation('content_extraction'):
                logger.info("Extracting content")
                time.sleep(0.1)
                logger.info("Content extraction completed")
    
    print("✓ Context logging test completed")


def test_api_logging():
    """Test API logging functionality"""
    print("\n=== Testing API Logging ===")
    logger = get_logger('test.api')
    
    # Simulate API call
    with LogContext.api_call('firecrawl', '/scrape', cost=0.05) as call_id:
        logger.log_api_request(
            api_name='firecrawl',
            endpoint='/scrape',
            method='POST',
            request_id=call_id
        )
        
        # Simulate work
        start = time.time()
        time.sleep(0.5)
        duration = time.time() - start
        
        logger.log_api_response(
            api_name='firecrawl',
            endpoint='/scrape',
            status_code=200,
            duration=duration,
            cost=0.05
        )
    
    print("✓ API logging test completed")


def test_performance_monitoring():
    """Test performance monitoring"""
    print("\n=== Testing Performance Monitoring ===")
    logger = get_logger('test.performance')
    
    # Test timer
    with logger.metrics.timer('test_operation'):
        time.sleep(0.2)
    
    # Test metrics
    for i in range(5):
        logger.log_metrics('test.counter', i, tags={'iteration': str(i)})
        logger.metrics.increment('test.increments')
    
    logger.metrics.gauge('test.gauge', 42)
    
    # Test slow operation warning
    logger.log_performance_warning('slow_test', 6.0, threshold=5.0)
    
    print("✓ Performance monitoring test completed")


def test_error_handling():
    """Test error handling and logging"""
    print("\n=== Testing Error Handling ===")
    logger = get_logger('test.errors')
    
    try:
        1 / 0
    except ZeroDivisionError as e:
        LogContext.add_error_context(e, operation='division', values=[1, 0])
        logger.error("Division by zero encountered", exc_info=e)
    
    try:
        raise ValueError("Test error with context")
    except ValueError as e:
        logger.error("Value error test", exc_info=e, error_type='test', recovery='retry')
    
    print("✓ Error handling test completed")


def test_specialized_loggers():
    """Test specialized logging for different components"""
    print("\n=== Testing Specialized Loggers ===")
    logger = get_logger('test.specialized')
    
    # Database logging
    logger.log_database_operation(
        operation='select',
        table='articles',
        duration=0.05,
        rows_affected=100,
        success=True
    )
    
    # Validation logging
    logger.log_validation(
        source_id='test-source',
        validation_type='content',
        passed=True,
        details={'length': 1500, 'has_title': True},
        duration=0.02
    )
    
    # Source processing
    logger.log_source_processing(
        source_id='test-source',
        source_name='Test Source',
        articles_found=10,
        articles_saved=8,
        duration=5.5,
        errors=['Timeout on article 3']
    )
    
    print("✓ Specialized loggers test completed")


def test_metrics_summary():
    """Test metrics summary generation"""
    print("\n=== Testing Metrics Summary ===")
    logger = get_logger('test.metrics')
    
    # Generate some metrics
    for i in range(10):
        with logger.metrics.timer(f'operation_{i % 3}'):
            time.sleep(random.uniform(0.01, 0.05))
    
    # Collect system metrics
    logger.collect_system_metrics()
    
    # Get summary
    summary = logger.get_metrics_summary()
    
    logger.info("Metrics summary generated", summary_keys=list(summary.keys()))
    
    print("✓ Metrics summary test completed")
    print(f"  - Uptime: {summary.get('uptime_seconds', 0):.2f} seconds")
    print(f"  - Metrics collected: {len(summary.get('metrics', {}))}")


def verify_log_files():
    """Verify that log files are created"""
    print("\n=== Verifying Log Files ===")
    import os
    
    log_dir = "logs"
    expected_files = [
        'ai_news_parser.log',
        'api.log',
        'validation.log',
        'database.log',
        'errors.log',
        'metrics.log'
    ]
    
    if os.path.exists(log_dir):
        files = os.listdir(log_dir)
        for expected in expected_files:
            if expected in files:
                size = os.path.getsize(os.path.join(log_dir, expected))
                print(f"  ✓ {expected} ({size} bytes)")
            else:
                print(f"  ✗ {expected} (not found)")
    else:
        print(f"  ✗ Log directory '{log_dir}' not found")


def main():
    """Run all tests"""
    print("Starting Centralized Logging System Tests")
    print("=" * 50)
    
    # Load configuration
    try:
        config = LogConfig.from_file('logging_config.json')
        print("✓ Loaded configuration from logging_config.json")
    except:
        config = LogConfig()
        print("✓ Using default configuration")
    
    # Run tests
    tests = [
        test_basic_logging,
        test_context_logging,
        test_api_logging,
        test_performance_monitoring,
        test_error_handling,
        test_specialized_loggers,
        test_metrics_summary
    ]
    
    for test in tests:
        try:
            test()
        except Exception as e:
            print(f"✗ {test.__name__} failed: {e}")
            import traceback
            traceback.print_exc()
    
    # Verify files
    verify_log_files()
    
    print("\n" + "=" * 50)
    print("Testing completed!")
    print("\nNext steps:")
    print("1. Check the 'logs' directory for generated log files")
    print("2. Inspect JSON formatting in the log files")
    print("3. Run migration.py to update existing code")
    print("4. Review MIGRATION_GUIDE.md for component-specific updates")


if __name__ == '__main__':
    main()