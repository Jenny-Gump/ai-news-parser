# Changelog

All notable changes to the AI News Parser project will be documented in this file.

## [Unreleased]

### Added - 2025-08-01
- **Phase 3: Log Integration with Monitoring System**
  - Created `monitoring/log_processor.py` with real-time log monitoring using watchdog
  - Implemented LogDataExtractor class for JSON log parsing and metric extraction
  - Added specialized extractors for 6 different log types (api, errors, metrics, parsing, general, api_costs)
  - Enhanced SourceHealthCollector to consume log-extracted metrics
  - Added error pattern detection and alerting based on log analysis
  - Implemented ErrorContextAggregator for 1-click debugging with full error context
  - Added `/api/monitoring/errors/{error_id}/debug` endpoint for error debugging
  - Added `/api/monitoring/logs/summary` endpoint for log processing status
  - Integrated log processor with monitoring app lifecycle
  - Added batch processing and position tracking for efficient log handling
  - Updated monitoring requirements to include watchdog dependency

### Added - 2025-07-31 (Day 3: Articles & Process Control API)
- **Articles API**
  - GET /api/articles - Browse articles with pagination, search, and filtering
  - GET /api/articles/{id}/content - Get full article content
  - GET /api/articles/sources - Get sources list with article counts
  - GET /api/articles/stats - Get articles statistics summary

- **Process Control API**
  - POST /api/control/start - Start AI News parser
  - POST /api/control/pause - Pause running parser
  - POST /api/control/resume - Resume paused parser
  - POST /api/control/stop - Gracefully stop parser
  - POST /api/control/emergency-stop - Force kill all parser processes
  - GET /api/control/status - Get parser status and progress

- **ProcessManager Implementation**
  - Created monitoring/process_manager.py for parser lifecycle management
  - WebSocket integration for real-time status updates
  - Progress tracking and health monitoring

### Enhanced
- Monitoring collectors now detect error patterns from logs
- AlertManager can create error pattern alerts
- Database operations support log-based metric storage
- Health check endpoint includes log processor status

### Technical Details
- Log processor monitors: api.log, errors.log, metrics.log, parsing.log, ai_news_parser.log, api_costs.log
- Extracts metrics: API response times, error contexts, performance stats, parsing results, costs
- Implements efficient file tailing with position persistence
- Uses threading for concurrent file watching and processing
- Batches metrics updates for database efficiency

## Previous Phases

### Phase 2: Dashboard Implementation
- Created comprehensive monitoring dashboard with real-time updates
- Implemented health scoring system with 7 components
- Added source filtering and search capabilities
- Created alert management system

### Phase 1: Monitoring System Foundation
- Established monitoring database schema
- Created metric collection framework
- Implemented source health tracking
- Set up FastAPI-based monitoring API