# Centralized Logging System Documentation

## Overview

The centralized logging system provides a comprehensive, production-ready logging infrastructure for the AI News Parser project. It features structured JSON logging, performance metrics collection, contextual logging, and specialized handlers for different components.

## Features

- **Structured JSON Logging**: All logs are output in JSON format for easy parsing and analysis
- **Contextual Logging**: Automatic context propagation (source_id, article_id, operation_id)
- **Performance Metrics**: Built-in timing, cost tracking, and resource monitoring
- **Specialized Loggers**: Dedicated loggers for API, validation, database, and parsing operations
- **Error Aggregation**: Similar errors are grouped and tracked with alerting
- **Cost Tracking**: API cost monitoring with threshold alerts
- **Log Rotation**: Automatic log rotation with compression
- **Buffered Writing**: High-performance buffered log writing
- **System Metrics**: CPU, memory, and resource usage tracking

## Quick Start

### Basic Usage

```python
from logging import get_logger

# Create a logger
logger = get_logger('my_component')

# Basic logging
logger.info("Processing started")
logger.error("An error occurred", exc_info=True)

# Logging with context
logger.info("Article processed", article_id="123", source_id="techcrunch")
```

### With Context Management

```python
from logging import get_logger
from logging.context import LogContext

logger = get_logger('parser')

# Add context that will be included in all logs
with LogContext.source('techcrunch', 'TechCrunch'):
    logger.info("Processing source")
    
    with LogContext.article(article_id='123', article_url='https://...'):
        logger.info("Processing article")
        # All logs here will include source and article context
```

## Configuration

### Default Configuration

The system comes with sensible defaults:

```python
from logging.config import LogConfig

config = LogConfig(
    base_log_dir="logs",
    app_name="ai_news_parser",
    environment="production",
    console_level=LogLevel.INFO,
    file_level=LogLevel.DEBUG,
    enable_json_logs=True,
    enable_metrics=True,
    track_api_costs=True
)
```

### Custom Configuration

```python
from logging.config import LogConfig, LogLevel
from logging import CentralizedLogger

# Create custom config
config = LogConfig(
    base_log_dir="custom_logs",
    environment="development",
    console_level=LogLevel.DEBUG,
    pretty_print_json=True,
    slow_operation_threshold=3.0,
    cost_alert_threshold=5.0
)

# Save configuration
config.save_to_file('logging_config.json')

# Load configuration
config = LogConfig.from_file('logging_config.json')

# Create logger with custom config
logger = CentralizedLogger(config=config)
```

## Log Files Structure

```
logs/
├── ai_news_parser.log      # Main application log (JSON)
├── api.log                 # API calls and responses
├── validation.log          # Content validation results
├── database.log            # Database operations
├── parsing.log             # Article parsing details
├── errors.log              # Error-only log
├── metrics.log             # Performance metrics
├── api_costs.log           # API cost tracking
├── archive/                # Compressed old logs
├── metrics/                # Metrics summaries
└── errors/                 # Error reports
```

## Specialized Logging

### API Logging

```python
# Log API request
logger.log_api_request(
    api_name='firecrawl',
    endpoint='/scrape',
    method='POST',
    payload_size=1024
)

# Log API response
logger.log_api_response(
    api_name='firecrawl',
    endpoint='/scrape',
    status_code=200,
    duration=1.5,
    cost=0.05,
    response_size=4096
)
```

### Validation Logging

```python
logger.log_validation(
    source_id='techcrunch',
    validation_type='content',
    passed=True,
    details={
        'content_length': 1500,
        'has_title': True,
        'language': 'en'
    },
    duration=0.05
)
```

### Database Logging

```python
logger.log_database_operation(
    operation='insert',
    table='articles',
    duration=0.02,
    rows_affected=1,
    success=True
)
```

### Source Processing

```python
logger.log_source_processing(
    source_id='techcrunch',
    source_name='TechCrunch',
    articles_found=15,
    articles_saved=12,
    duration=45.3,
    errors=['Timeout on article 3']
)
```

## Performance Monitoring

### Timing Operations

```python
# Using context manager
with logger.metrics.timer('expensive_operation'):
    # Your code here
    process_data()

# Using decorator
@logger.metrics.time_function()
def process_article(article):
    # Function will be automatically timed
    pass

# Manual timing
start = time.time()
# ... do work ...
duration = time.time() - start
logger.log_performance_warning('slow_operation', duration)
```

### Custom Metrics

```python
# Record a metric
logger.log_metrics('articles_processed', 42, tags={'source': 'techcrunch'})

# Increment counter
logger.metrics.increment('api_calls', tags={'api': 'firecrawl'})

# Set gauge (current value)
logger.metrics.gauge('queue_size', 150)

# Get metrics summary
summary = logger.get_metrics_summary()
```

## Context Management

### Operation Context

```python
with LogContext.operation('bulk_import', source_count=10) as op_id:
    logger.info(f"Starting bulk import {op_id}")
    # All logs will include operation context
```

### API Context

```python
with LogContext.api_call('openai', '/completions', cost=0.02) as call_id:
    # Make API call
    # All logs will include API context
```

### Batch Context

```python
with LogContext.batch(batch_size=100, batch_type='articles'):
    for article in articles:
        # Process articles
        # All logs will include batch context
```

## Error Handling

### Comprehensive Error Logging

```python
try:
    process_article(article)
except Exception as e:
    # Add error context
    LogContext.add_error_context(e, 
        article_id=article.id,
        source_id=source.id
    )
    
    # Log with full context
    logger.error(
        "Failed to process article",
        exc_info=e,
        recovery_action='retry'
    )
```

### Error Aggregation

Similar errors are automatically aggregated. When an error occurs more than 10 times in 5 minutes, an alert is triggered:

```python
# These will be aggregated as the same error
logger.error("Failed to connect to API: timeout")
logger.error("Failed to connect to API: timeout")
# ... repeated errors trigger alert
```

## JSON Log Format

### Standard Log Entry

```json
{
  "timestamp": "2024-01-15T10:30:45.123456",
  "level": "INFO",
  "logger": "ai_news_parser.parser",
  "message": "Article processed successfully",
  "module": "news_parser",
  "function": "parse_article",
  "line": 145,
  "context": {
    "source_id": "techcrunch",
    "article_id": "abc123",
    "operation": "content_extraction",
    "correlation_id": "550e8400-e29b-41d4-a716-446655440000"
  },
  "extra": {
    "processing_time": 1.23,
    "content_length": 1500
  },
  "environment": "production"
}
```

### API Log Entry

```json
{
  "timestamp": "2024-01-15T10:30:45.123456",
  "level": "INFO",
  "logger": "ai_news_parser.api",
  "message": "API response: 200 from /scrape",
  "record_type": "api",
  "api": {
    "request_id": "req_123",
    "method": "POST",
    "url": "https://api.firecrawl.dev/scrape",
    "status_code": 200,
    "response_time": 1.523,
    "cost": 0.05
  }
}
```

### Metrics Log Entry

```json
{
  "timestamp": "2024-01-15T10:30:45.123456",
  "record_type": "metrics",
  "metrics": {
    "name": "api.firecrawl.duration",
    "value": 1.523,
    "tags": {
      "endpoint": "/scrape",
      "success": "true"
    }
  }
}
```

## Best Practices

### 1. Always Use Context

```python
# Good
with LogContext.source(source_id, source_name):
    with LogContext.article(article_id=article.id):
        logger.info("Processing article")

# Bad
logger.info(f"Processing article {article.id} from {source_id}")
```

### 2. Log at Appropriate Levels

- **DEBUG**: Detailed information for diagnosing problems
- **INFO**: General information about application flow
- **WARNING**: Something unexpected but handled
- **ERROR**: Error that prevented an operation
- **CRITICAL**: System-wide failure

### 3. Include Structured Data

```python
# Good
logger.info("API call completed", 
    api_name="firecrawl",
    duration=1.5,
    status_code=200
)

# Bad
logger.info(f"API call to firecrawl completed in 1.5s with status 200")
```

### 4. Track Performance

```python
with logger.metrics.timer('parse_article'):
    # Always time critical operations
    result = parse_article(content)
```

### 5. Handle Errors Properly

```python
try:
    result = api_call()
except APIError as e:
    # Include context and use exc_info
    logger.error("API call failed", 
        exc_info=e,
        api_name="firecrawl",
        retry_count=3
    )
```

## Integration with Existing Code

### Updating Existing Loggers

Replace basic logging with centralized logging:

```python
# Old
from logger import logger
logger.info("Processing source")

# New
from logging import get_logger
logger = get_logger(__name__)

with LogContext.source(source_id):
    logger.info("Processing source")
```

### Migration Example

```python
# Old news_parser.py
def parse_source(self, source):
    logger.info(f"Parsing {source['name']}")
    # ...
    logger.error(f"Failed to parse {url}")

# New news_parser.py
def parse_source(self, source):
    with LogContext.source(source['id'], source['name']):
        self.logger.info("Starting source parsing")
        
        with self.logger.metrics.timer('source_parsing'):
            # ... parsing logic ...
            
        self.logger.log_source_processing(
            source_id=source['id'],
            source_name=source['name'],
            articles_found=found,
            articles_saved=saved,
            duration=duration
        )
```

## Monitoring and Analysis

### Log Analysis Queries

```bash
# Count errors by source
jq 'select(.level=="ERROR") | .context.source_id' logs/ai_news_parser.log | sort | uniq -c

# Average API response times
jq 'select(.record_type=="api") | .api.response_time' logs/api.log | awk '{sum+=$1} END {print sum/NR}'

# Total API costs
jq '.api_cost' logs/api_costs.log | awk '{sum+=$1} END {print sum}'
```

### Metrics Dashboard

The metrics are designed to be consumed by monitoring tools like:
- Grafana (via Loki for logs, Prometheus for metrics)
- ELK Stack (Elasticsearch, Logstash, Kibana)
- CloudWatch Insights
- Datadog

## Troubleshooting

### Common Issues

1. **Logs not appearing**: Check log level configuration
2. **Performance impact**: Enable buffered handlers
3. **Disk space**: Configure rotation and compression
4. **Missing context**: Ensure context managers are used

### Debug Mode

```python
# Enable debug logging
config = LogConfig(
    console_level=LogLevel.DEBUG,
    file_level=LogLevel.DEBUG,
    pretty_print_json=True
)
```

## Advanced Features

### Custom Handlers

```python
from logging.handlers import JSONFileHandler

class CustomHandler(JSONFileHandler):
    def emit(self, record):
        # Custom processing
        super().emit(record)
```

### Custom Formatters

```python
from logging.formatters import JSONFormatter

class CustomFormatter(JSONFormatter):
    def format(self, record):
        # Add custom fields
        data = super().format(record)
        data['custom_field'] = 'value'
        return data
```

### Performance Profiling

```python
# Enable detailed performance profiling
logger.metrics.collect_system_metrics()
summary = logger.get_metrics_summary()

# Will include:
# - CPU usage
# - Memory usage
# - Open files/connections
# - Thread count
# - Operation timings
```

## Conclusion

The centralized logging system provides a robust foundation for monitoring, debugging, and analyzing the AI News Parser. By following the patterns and best practices outlined in this documentation, you can ensure comprehensive visibility into your application's behavior and performance.