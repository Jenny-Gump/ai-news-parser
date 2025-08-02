# Phase 3: Monitoring & Centralized Logging Integration

## Overview
Integrate the existing centralized logging system with the monitoring system to extract valuable metrics and insights from JSON-formatted logs in real-time.

## Goals
1. Create real-time log processing pipeline for monitoring metrics
2. Extract monitoring data from JSON logs without modifying existing logging
3. Implement 1-click debug info compilation for errors
4. Enhance monitoring collectors with log-based metrics

## Architecture

### Log Processing Flow
```
JSON Logs → LogDataExtractor → Metric Extraction → Monitoring Database
     ↓                               ↓                      ↓
  File Watch                    Parse & Filter         Update Metrics
     ↓                               ↓                      ↓
Real-time Events              Context Mapping          Alert Generation
```

### Key Components

#### 1. LogDataExtractor (monitoring/log_processor.py)
- Real-time log file monitoring using watchdog
- JSON parsing with error handling
- Metric extraction based on log type
- Efficient handling of log rotation

#### 2. Enhanced Collectors (monitoring/collectors.py)
- New methods to consume log-extracted metrics
- Real-time health score updates
- Error pattern detection from logs
- API cost tracking from api.log

#### 3. Debug Info Compilation
- Aggregate error context from multiple logs
- Include stack traces, timestamps, correlation IDs
- Format for easy copying/debugging
- Store in error_logs table with full context

## Implementation Plan

### Phase 3.1: Log Processor Foundation
1. Create `monitoring/log_processor.py` with:
   - LogDataExtractor class
   - File watcher using watchdog library
   - JSON log parsing with validation
   - Log type detection and routing

### Phase 3.2: Metric Extractors
1. Create specialized extractors for each log type:
   - **api.log**: Response times, costs, endpoints, status codes
   - **errors.log**: Error types, frequencies, stack traces, context
   - **metrics.log**: Performance metrics, system stats
   - **parsing.log**: Parse success/failure rates, durations
   - **ai_news_parser.log**: General operations, source processing

2. Extract key metrics:
   - API costs and response times
   - Error patterns and frequencies
   - Parsing performance by source
   - System resource usage

### Phase 3.3: Collector Integration
1. Enhance `monitoring/collectors.py`:
   - Add `consume_log_metrics()` method
   - Update health scores based on log data
   - Create error pattern detection
   - Implement API cost aggregation

### Phase 3.4: Debug Info Compilation
1. Create debug info compiler:
   - Correlate errors across multiple logs
   - Extract full error context
   - Format for easy copying
   - Include recent related logs

### Phase 3.5: Database Integration
1. Update monitoring database:
   - Populate error_logs table
   - Update source_metrics with log data
   - Track API costs per source
   - Store performance trends

## Technical Details

### Log Format
All logs are JSON formatted with standard fields:
```json
{
  "timestamp": "ISO8601",
  "level": "INFO/ERROR/DEBUG",
  "logger": "module.name",
  "message": "human readable",
  "module": "source file",
  "function": "function name",
  "line": 123,
  "thread": 12345,
  "extra": { /* custom fields */ },
  "context": { /* LogContext data */ }
}
```

### Watchdog Configuration
- Monitor logs/ directory
- Handle file rotation events
- Tail new lines efficiently
- Process backlog on startup

### Performance Considerations
- Use async processing for log parsing
- Batch database updates
- Implement log position tracking
- Handle large log files efficiently

## Testing Strategy
1. Unit tests for log parsing
2. Integration tests with sample logs
3. Performance tests with large log files
4. End-to-end monitoring validation

## Success Criteria
- Real-time metric extraction from all log types
- API costs tracked accurately
- Error context readily available
- No performance impact on main application
- Graceful handling of log rotation

## Dependencies
- watchdog (for file monitoring)
- Existing centralized_logging module
- Existing monitoring database schema
- JSON parsing with error handling

## Risk Mitigation
- Handle malformed JSON gracefully
- Implement circuit breaker for processing
- Log position persistence for crash recovery
- Resource limits for memory usage