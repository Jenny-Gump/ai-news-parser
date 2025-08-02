# Complete AI News Monitoring API Documentation

## Base URL
```
http://localhost:8001
```

## API Endpoints Overview

### 1. Articles API (День 3) ✅

#### GET /api/articles
Get articles with pagination, search and filtering
```bash
GET /api/articles?page=1&limit=50&search=AI&source_filter=techcrunch&sort_by=created_at&sort_order=desc
```

#### GET /api/articles/{article_id}/content
Get full content of a specific article
```bash
GET /api/articles/abc123/content
```

#### GET /api/articles/sources
Get list of sources with article counts
```bash
GET /api/articles/sources
```

#### GET /api/articles/stats
Get articles statistics summary
```bash
GET /api/articles/stats
```

### 2. Memory API (День 4) ✅

#### GET /api/memory/status
Simple memory status with AI News processes
```bash
GET /api/memory/status
```

#### POST /api/memory/kill-process/{pid}
Kill specific process by PID
```bash
POST /api/memory/kill-process/12345
```

#### POST /api/memory/kill-all-ainews
Kill all AI News processes (emergency cleanup)
```bash
POST /api/memory/kill-all-ainews
```

### 3. Errors API (День 4) ✅

#### GET /api/errors/recent
Get recent errors (ERROR and CRITICAL only)
```bash
GET /api/errors/recent?limit=50
```

#### GET /api/errors/export-all
Export ALL errors for debugging (last 7 days)
```bash
GET /api/errors/export-all
```

#### POST /api/errors/{source_id}/retry
Retry source with errors
```bash
POST /api/errors/techcrunch/retry
```

### 4. Process Control API (День 3) ✅

#### POST /api/control/start
Start the AI News Parser process
```bash
POST /api/control/start?days_back=7
```

#### POST /api/control/pause
Pause the running parser
```bash
POST /api/control/pause
```

#### POST /api/control/resume
Resume the paused parser
```bash
POST /api/control/resume
```

#### POST /api/control/stop
Stop the parser gracefully
```bash
POST /api/control/stop?timeout=30
```

#### POST /api/control/emergency-stop
Emergency stop - force kill all processes
```bash
POST /api/control/emergency-stop
```

#### GET /api/control/status
Get current parser status and progress
```bash
GET /api/control/status
```

### 5. Monitoring API (Core)

#### GET /api/monitoring/dashboard
Get comprehensive dashboard data
```bash
GET /api/monitoring/dashboard
```

#### GET /api/monitoring/sources
Get monitored sources with filtering
```bash
GET /api/monitoring/sources?status=error&problematic=frequent_errors&page=1&limit=50
```

#### GET /api/monitoring/sources/{source_id}
Get detailed monitoring data for a specific source
```bash
GET /api/monitoring/sources/techcrunch
```

#### GET /api/monitoring/alerts
Get system alerts
```bash
GET /api/monitoring/alerts?resolved=false&level=critical&hours=24
```

#### POST /api/monitoring/alerts/{alert_id}/resolve
Mark an alert as resolved
```bash
POST /api/monitoring/alerts/alert123/resolve
```

#### GET /api/monitoring/logs/recent
Get recent log entries with filtering
```bash
GET /api/monitoring/logs/recent?level=error&source=crawler&limit=100
```

#### GET /api/monitoring/error-breakdown
Get detailed breakdown of source errors by type
```bash
GET /api/monitoring/error-breakdown
```

#### GET /api/monitoring/health
Get comprehensive system health status
```bash
GET /api/monitoring/health
```

#### GET /api/monitoring/metrics
Get comprehensive performance metrics
```bash
GET /api/monitoring/metrics
```

### 6. WebSocket API

#### WS /ws
WebSocket endpoint for real-time monitoring updates
```javascript
const ws = new WebSocket('ws://localhost:8001/ws');

// Subscribe to logs
ws.send(JSON.stringify({type: 'subscribe_logs'}));

// Receive updates
ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    console.log('Update:', data);
};
```

## Example Usage

### Check System Status
```bash
# Get memory status
curl http://localhost:8001/api/memory/status

# Get parser status
curl http://localhost:8001/api/control/status

# Get system health
curl http://localhost:8001/api/monitoring/health
```

### Browse Articles
```bash
# Get recent articles
curl http://localhost:8001/api/articles?page=1&limit=50

# Search articles
curl "http://localhost:8001/api/articles?search=OpenAI&sort_by=published_date&sort_order=desc"

# Get article content
curl http://localhost:8001/api/articles/abc123/content
```

### Handle Errors
```bash
# View recent errors
curl http://localhost:8001/api/errors/recent

# Export all errors for debugging
curl http://localhost:8001/api/errors/export-all > errors.txt

# Retry failed source
curl -X POST http://localhost:8001/api/errors/techcrunch/retry
```

### Control Parser
```bash
# Start parser
curl -X POST "http://localhost:8001/api/control/start?days_back=7"

# Check progress
curl http://localhost:8001/api/control/status

# Stop parser
curl -X POST http://localhost:8001/api/control/stop
```

### Emergency Actions
```bash
# Kill problematic process
curl -X POST http://localhost:8001/api/memory/kill-process/12345

# Kill all AI News processes
curl -X POST http://localhost:8001/api/memory/kill-all-ainews

# Emergency stop parser
curl -X POST http://localhost:8001/api/control/emergency-stop
```

## Response Formats

All API responses follow a consistent JSON format:

### Success Response
```json
{
    "success": true,
    "data": {...},
    "timestamp": "2025-08-01T12:00:00"
}
```

### Error Response
```json
{
    "detail": "Error message",
    "status_code": 500
}
```

### Pagination Response
```json
{
    "total": 1000,
    "page": 1,
    "limit": 50,
    "total_pages": 20,
    "has_next": true,
    "has_prev": false,
    "items": [...]
}
```

## Status Codes

- `200 OK` - Successful request
- `400 Bad Request` - Invalid parameters
- `404 Not Found` - Resource not found
- `500 Internal Server Error` - Server error
- `503 Service Unavailable` - Service temporarily unavailable

## Rate Limiting

Currently no rate limiting is implemented. All endpoints are available without restrictions.

## Authentication

Currently no authentication is required. All endpoints are publicly accessible on localhost.

## WebSocket Events

### Incoming Events
- `initial` - Initial system state
- `system_metrics` - System metrics update
- `process_status_change` - Parser status changed
- `process_progress_update` - Parser progress update
- `log_entry` - New log entry (when subscribed)
- `alert` - New alert generated

### Outgoing Events
- `subscribe_logs` - Subscribe to log updates
- `ping` - Keep connection alive

## Notes

1. All timestamps are in ISO 8601 format
2. Memory values are in MB unless specified otherwise
3. Process IDs are system PIDs
4. Source IDs are string identifiers from sources.json
5. Article IDs are UUID strings

## Deployment

The monitoring API runs on port 8001 by default:

```bash
cd monitoring
python app.py
```

Access the web dashboard at: http://localhost:8001