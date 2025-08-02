"""
Examples of using the centralized logging system

This module provides examples and patterns for using the centralized
logging system in different scenarios.
"""

from typing import Dict, Any
import time
import random

from .config import LogConfig, LogLevel
from .logger import CentralizedLogger, get_logger
from .context import LogContext


def example_basic_usage():
    """Example of basic logging usage"""
    # Create logger with default configuration
    logger = get_logger('example.basic')
    
    # Basic logging
    logger.debug("Debug message")
    logger.info("Info message")
    logger.warning("Warning message")
    logger.error("Error message")
    
    # Logging with extra context
    logger.info("User logged in", user_id="12345", ip_address="192.168.1.1")
    
    # Logging with exception
    try:
        1 / 0
    except Exception as e:
        logger.error("Division by zero error", exc_info=e)


def example_custom_configuration():
    """Example of custom logging configuration"""
    # Create custom configuration
    config = LogConfig(
        base_log_dir="custom_logs",
        app_name="my_parser",
        environment="development",
        console_level=LogLevel.DEBUG,
        file_level=LogLevel.INFO,
        enable_json_logs=True,
        pretty_print_json=True,
        slow_operation_threshold=3.0,
        track_api_costs=True,
        cost_alert_threshold=5.0
    )
    
    # Create logger with custom config
    logger = CentralizedLogger(config=config, name='custom.logger')
    
    logger.info("Logger with custom configuration initialized")
    
    # Save configuration for reuse
    config.save_to_file('logging_config.json')


def example_context_logging():
    """Example of using logging context"""
    logger = get_logger('example.context')
    
    # Source context
    with LogContext.source('techcrunch', 'TechCrunch'):
        logger.info("Processing source")
        
        # Article context (nested)
        with LogContext.article(
            article_id='abc123',
            article_url='https://techcrunch.com/article',
            article_title='AI News Article'
        ):
            logger.info("Processing article")
            
            # Operation context (further nested)
            with LogContext.operation('content_extraction') as op_id:
                logger.info(f"Extracting content for operation {op_id}")
                time.sleep(0.1)  # Simulate work
                logger.info("Content extraction completed")


def example_api_logging():
    """Example of API call logging"""
    logger = get_logger('example.api')
    
    # Simulate API call with context
    with LogContext.api_call('firecrawl', '/scrape', cost=0.05) as call_id:
        logger.log_api_request(
            api_name='firecrawl',
            endpoint='/scrape',
            method='POST',
            request_id=call_id,
            payload_size=1024
        )
        
        # Simulate API work
        start_time = time.time()
        time.sleep(random.uniform(0.5, 1.5))
        duration = time.time() - start_time
        
        # Log response
        logger.log_api_response(
            api_name='firecrawl',
            endpoint='/scrape',
            status_code=200,
            duration=duration,
            cost=0.05,
            response_size=4096
        )


def example_validation_logging():
    """Example of validation logging"""
    logger = get_logger('example.validation')
    
    # Simulate validation
    with LogContext.source('techcrunch'):
        start_time = time.time()
        
        # Simulate validation checks
        validation_details = {
            'title_check': True,
            'content_length': 1500,
            'min_content_length': 100,
            'has_date': True,
            'language': 'en'
        }
        
        duration = time.time() - start_time
        
        logger.log_validation(
            source_id='techcrunch',
            validation_type='content',
            passed=True,
            details=validation_details,
            duration=duration
        )


def example_database_logging():
    """Example of database operation logging"""
    logger = get_logger('example.database')
    
    # Simulate database operations
    operations = [
        ('select', 'articles', 0.05, 150),
        ('insert', 'articles', 0.02, 1),
        ('update', 'sources', 0.01, 1),
        ('delete', 'old_articles', 0.10, 50)
    ]
    
    for operation, table, duration, rows in operations:
        logger.log_database_operation(
            operation=operation,
            table=table,
            duration=duration,
            rows_affected=rows,
            success=True,
            query_hash='abc123'  # For query plan caching
        )


def example_batch_processing():
    """Example of batch processing with logging"""
    logger = get_logger('example.batch')
    
    # Process batch of sources
    sources = [
        {'id': 'techcrunch', 'name': 'TechCrunch'},
        {'id': 'verge', 'name': 'The Verge'},
        {'id': 'wired', 'name': 'Wired'}
    ]
    
    with LogContext.batch(batch_size=len(sources), batch_type='source_processing'):
        for source in sources:
            with LogContext.source(source['id'], source['name']):
                # Simulate processing
                start_time = time.time()
                articles_found = random.randint(5, 20)
                articles_saved = random.randint(3, articles_found)
                duration = time.time() - start_time
                
                logger.log_source_processing(
                    source_id=source['id'],
                    source_name=source['name'],
                    articles_found=articles_found,
                    articles_saved=articles_saved,
                    duration=duration
                )


def example_performance_monitoring():
    """Example of performance monitoring"""
    logger = get_logger('example.performance')
    
    # Use timer context
    with logger.metrics.timer('heavy_operation'):
        # Simulate heavy operation
        time.sleep(random.uniform(1, 3))
    
    # Manual performance tracking
    start_time = time.time()
    
    # Simulate work
    time.sleep(2.5)
    
    duration = time.time() - start_time
    
    # Log performance warning if slow
    logger.log_performance_warning(
        operation='data_processing',
        duration=duration,
        threshold=2.0
    )
    
    # Record custom metrics
    logger.log_metrics('custom.metric', 42.5, tags={'type': 'example'})
    
    # Increment counter
    logger.metrics.increment('processed_items', 10)
    
    # Set gauge
    logger.metrics.gauge('queue_size', 150)


def example_error_handling():
    """Example of comprehensive error handling"""
    logger = get_logger('example.errors')
    
    # Simulate different error scenarios
    errors = [
        (ValueError("Invalid input"), {'input': 'bad_data', 'validation': 'failed'}),
        (ConnectionError("API timeout"), {'api': 'firecrawl', 'timeout': 30}),
        (KeyError("Missing field"), {'field': 'title', 'source': 'techcrunch'})
    ]
    
    for error, context in errors:
        try:
            raise error
        except Exception as e:
            # Add error context
            LogContext.add_error_context(e, **context)
            
            # Log with full context
            logger.error(
                f"Error in processing: {type(e).__name__}",
                exc_info=e,
                error_context=context
            )


def example_metrics_summary():
    """Example of getting metrics summary"""
    logger = get_logger('example.metrics')
    
    # Simulate some operations to generate metrics
    for i in range(10):
        with logger.metrics.timer(f'operation_{i % 3}'):
            time.sleep(random.uniform(0.01, 0.1))
        
        logger.metrics.increment('items_processed')
        logger.metrics.record('processing_time', random.uniform(0.5, 2.0))
    
    # Collect system metrics
    logger.collect_system_metrics()
    
    # Get summary
    summary = logger.get_metrics_summary()
    
    logger.info("Metrics summary generated", metrics_summary=summary)


def example_specialized_loggers():
    """Example of using specialized loggers"""
    logger = get_logger('example.specialized')
    
    # Direct specialized logging
    logger._log_to_specialized(
        'api',
        'Direct API log message',
        level='INFO',
        api_specific_field='value'
    )
    
    logger._log_to_specialized(
        'validation',
        'Direct validation log',
        level='WARNING',
        validation_specific_field='value'
    )
    
    # Create child logger
    child_logger = logger.get_child_logger('child_component')
    child_logger.info("Message from child logger")


def run_all_examples():
    """Run all logging examples"""
    examples = [
        ("Basic Usage", example_basic_usage),
        ("Custom Configuration", example_custom_configuration),
        ("Context Logging", example_context_logging),
        ("API Logging", example_api_logging),
        ("Validation Logging", example_validation_logging),
        ("Database Logging", example_database_logging),
        ("Batch Processing", example_batch_processing),
        ("Performance Monitoring", example_performance_monitoring),
        ("Error Handling", example_error_handling),
        ("Metrics Summary", example_metrics_summary),
        ("Specialized Loggers", example_specialized_loggers)
    ]
    
    logger = get_logger('examples')
    
    for name, example_func in examples:
        logger.info(f"\n{'='*50}\nRunning example: {name}\n{'='*50}")
        try:
            example_func()
            logger.info(f"Example '{name}' completed successfully")
        except Exception as e:
            logger.error(f"Example '{name}' failed", exc_info=e)
        time.sleep(0.5)  # Brief pause between examples


if __name__ == '__main__':
    run_all_examples()