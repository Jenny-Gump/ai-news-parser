#!/usr/bin/env python3
"""
Test script to verify all logging fixes are working correctly
"""

from centralized_logging import get_logger, LogContext, configure_logging

def test_basic_logging():
    """Test basic logging functionality with get_logger"""
    print("\n=== Testing Basic Logging ===")
    
    # Configure logging system
    configure_logging()
    
    # Get logger using the new get_logger function
    logger = get_logger('test.basic_logging')
    
    # Test different log levels
    logger.debug("This is a debug message")
    logger.info("This is an info message")
    logger.warning("This is a warning message")
    logger.error("This is an error message")
    
    print("✓ Basic logging test completed")

def test_contextual_logging():
    """Test contextual logging with LogContext"""
    print("\n=== Testing Contextual Logging ===")
    
    logger = get_logger('test.contextual_logging')
    
    # Test source context
    with LogContext.source('test_source', 'Test Source'):
        logger.info("Processing test source")
        
        # Test nested article context
        with LogContext.article(
            article_id='test_123',
            article_url='https://example.com/test',
            article_title='Test Article'
        ):
            logger.info("Processing test article")
            
            # Test operation context
            with LogContext.operation('test_operation') as op_id:
                logger.info(f"Running test operation {op_id}")
    
    print("✓ Contextual logging test completed")

def test_metrics_logging():
    """Test metrics and performance logging"""
    print("\n=== Testing Metrics Logging ===")
    
    logger = get_logger('test.metrics_logging')
    
    # Test metrics logging
    logger.log_metrics('test_metric', 100, tags={'test': 'value'})
    
    # Test performance warning
    logger.log_performance_warning('slow_operation', duration=6.5)
    
    # Test API logging
    logger.log_api_response(
        api_name='test_api',
        endpoint='/test',
        status_code=200,
        duration=1.2,
        cost=0.05
    )
    
    print("✓ Metrics logging test completed")

def test_error_handling():
    """Test error logging with exception info"""
    print("\n=== Testing Error Handling ===")
    
    logger = get_logger('test.error_handling')
    
    try:
        # Intentionally cause an error
        result = 1 / 0
    except Exception as e:
        logger.error("Division by zero error", exc_info=e)
    
    print("✓ Error handling test completed")

def test_validation_logging():
    """Test validation-specific logging"""
    print("\n=== Testing Validation Logging ===")
    
    logger = get_logger('test.validation_logging')
    
    # Test validation result logging
    logger.log_validation_result(
        source_id='test_source',
        validation_type='content',
        is_valid=True,
        reason='Content meets all criteria',
        details={'length': 1500, 'quality_score': 0.85}
    )
    
    print("✓ Validation logging test completed")

def main():
    """Run all logging tests"""
    print("Starting Centralized Logging System Tests")
    print("=" * 50)
    
    tests = [
        test_basic_logging,
        test_contextual_logging,
        test_metrics_logging,
        test_error_handling,
        test_validation_logging
    ]
    
    for test in tests:
        try:
            test()
        except Exception as e:
            print(f"✗ Test {test.__name__} failed: {e}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "=" * 50)
    print("All tests completed!")
    print("\nCheck the following log files:")
    print("- logs/ai_news_parser.log (main log)")
    print("- logs/metrics.log (metrics)")
    print("- logs/api.log (API calls)")
    print("- logs/validation.log (validation results)")
    print("- logs/errors.log (errors)")

if __name__ == "__main__":
    main()