#!/bin/bash

# Enhanced AI News Monitoring System - Background Service
# Version 6.1.0 - Production Background Mode

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
MONITORING_PORT=8001
LOG_DIR="monitoring/logs"
MAIN_LOG="$LOG_DIR/monitoring.log"
ERROR_LOG="$LOG_DIR/errors.log"
PID_FILE="monitoring.pid"
RESTART_LOG="$LOG_DIR/restart.log"

# Function to print colored output
log_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

log_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

log_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

log_error() {
    echo -e "${RED}❌ $1${NC}"
}

echo -e "${BLUE}🚀 AI News Monitoring System - Background Mode${NC}"
echo -e "${BLUE}Enhanced Production Deployment v6.1.0${NC}"
echo ""

# Change to script directory
cd "$(dirname "$0")"

# Create log directories
mkdir -p $LOG_DIR
mkdir -p $LOG_DIR/archive

# Check database requirements
log_info "Checking system requirements..."

if [ ! -f "data/ainews.db" ]; then
    log_error "Main database data/ainews.db not found!"
    log_info "Run the parser first: python main.py --rss-scrape"
    exit 1
fi

# Enhanced process checking
if [ -f "$PID_FILE" ]; then
    PID=$(cat $PID_FILE)
    if ps -p $PID > /dev/null 2>&1; then
        log_warning "Monitoring already running (PID: $PID)"
        log_info "Dashboard: http://localhost:$MONITORING_PORT"
        log_info "Use ./stop_monitoring.sh to stop the service"
        exit 1
    else
        log_warning "Removing stale PID file"
        rm $PID_FILE
    fi
fi

# Additional process check with improved pattern matching
EXISTING_PIDS=$(ps aux | grep -E "(monitoring\.app|monitoring/app\.py|uvicorn.*monitoring)" | grep -v grep | awk '{print $2}')
if [ ! -z "$EXISTING_PIDS" ]; then
    log_warning "Found existing monitoring processes: $EXISTING_PIDS"
    log_info "Use ./stop_monitoring.sh for complete cleanup"
    exit 1
fi

# Check port availability
if lsof -i:$MONITORING_PORT > /dev/null 2>&1; then
    log_error "Port $MONITORING_PORT is already in use"
    log_info "Check with: lsof -i:$MONITORING_PORT"
    exit 1
fi

# Python environment check
log_info "Checking Python environment..."

if [ -f "venv/bin/python" ]; then
    PYTHON="venv/bin/python"
    log_success "Using virtual environment"
elif [ -n "$VIRTUAL_ENV" ]; then
    PYTHON="python"
    log_success "Using active virtual environment"
else
    log_error "Virtual environment not found!"
    log_info "Create one with: python3 -m venv venv"
    exit 1
fi

# Initialize monitoring system
log_info "Initializing monitoring components..."

# Set production environment variables
export MONITORING_PORT=$MONITORING_PORT
export LOG_LEVEL=INFO
export ENVIRONMENT=production
export MEMORY_WARNING_THRESHOLD=7000
export MEMORY_CRITICAL_THRESHOLD=8500

# Log rotation setup
if [ -f "$MAIN_LOG" ] && [ $(stat -f%z "$MAIN_LOG" 2>/dev/null || stat -c%s "$MAIN_LOG" 2>/dev/null || echo 0) -gt 10485760 ]; then
    log_info "Rotating large log file..."
    TIMESTAMP=$(date +%Y%m%d_%H%M%S)
    mv "$MAIN_LOG" "$LOG_DIR/archive/monitoring_$TIMESTAMP.log"
    gzip "$LOG_DIR/archive/monitoring_$TIMESTAMP.log" 2>/dev/null || true
fi

# Database initialization
$PYTHON -c "
import sys
sys.path.append('.')
from monitoring.database import MonitoringDatabase
from monitoring.init_views import initialize_database_views

try:
    db = MonitoringDatabase()
    db.initialize()
    initialize_database_views()
    print('✅ Database initialization completed')
except Exception as e:
    print(f'❌ Database initialization error: {e}')
    sys.exit(1)
"

# Start monitoring in background with enhanced logging
log_info "Starting monitoring system in background..."

# Create startup command with proper error handling
STARTUP_CMD="$PYTHON -m monitoring.app"

# Start the service with comprehensive logging
{
    echo "=== Monitoring Service Started ==="
    echo "Timestamp: $(date)"
    echo "PID: $$"
    echo "Command: $STARTUP_CMD"
    echo "Port: $MONITORING_PORT"
    echo "Log Level: $LOG_LEVEL"
    echo "======================================"
} >> "$MAIN_LOG"

# Start with nohup and proper output redirection
nohup $STARTUP_CMD >> "$MAIN_LOG" 2>> "$ERROR_LOG" &
MONITOR_PID=$!

# Save PID with timestamp
echo "$MONITOR_PID" > "$PID_FILE"
echo "$(date): Started monitoring service PID $MONITOR_PID" >> "$RESTART_LOG"

log_success "Monitoring started in background (PID: $MONITOR_PID)"

# Health check with timeout
log_info "Performing startup health check..."
HEALTH_CHECK_COUNT=0
HEALTH_CHECK_TIMEOUT=30

while [ $HEALTH_CHECK_COUNT -lt $HEALTH_CHECK_TIMEOUT ]; do
    if curl -s http://localhost:$MONITORING_PORT/api/health > /dev/null 2>&1; then
        break
    fi
    
    # Check if process is still running
    if ! ps -p $MONITOR_PID > /dev/null 2>&1; then
        log_error "Monitoring process died during startup"
        log_info "Check error log: tail -20 $ERROR_LOG"
        rm -f $PID_FILE
        exit 1
    fi
    
    sleep 1
    HEALTH_CHECK_COUNT=$((HEALTH_CHECK_COUNT + 1))
done

if [ $HEALTH_CHECK_COUNT -eq $HEALTH_CHECK_TIMEOUT ]; then
    log_warning "Health check timeout - service may still be starting"
else
    log_success "Service health check passed"
fi

# Display service information
echo ""
echo -e "${GREEN}🎉 Monitoring Service Deployed Successfully!${NC}"
echo ""
echo -e "${BLUE}📊 Service Details:${NC}"
echo "   • Process ID: $MONITOR_PID"
echo "   • Port: $MONITORING_PORT"
echo "   • Dashboard: http://localhost:$MONITORING_PORT"
echo "   • API Health: http://localhost:$MONITORING_PORT/api/health"
echo ""
echo -e "${BLUE}📁 Log Files:${NC}"
echo "   • Main Log: $MAIN_LOG"
echo "   • Error Log: $ERROR_LOG"
echo "   • Restart Log: $RESTART_LOG"
echo ""
echo -e "${BLUE}🔧 Management:${NC}"
echo "   • Stop Service: ./stop_monitoring.sh"
echo "   • Check Status: curl http://localhost:$MONITORING_PORT/api/health"
echo "   • View Logs: tail -f $MAIN_LOG"
echo "   • Check Errors: tail -f $ERROR_LOG"
echo ""
echo -e "${BLUE}📈 Features Enabled:${NC}"
echo "   • RSS Feed Monitoring (26 sources)"
echo "   • Memory Management & Cleanup"
echo "   • Error Analysis & Export"
echo "   • System Resource Tracking"
echo "   • Automated Health Checks"
echo "   • Log Rotation & Archival"
echo ""
echo -e "${YELLOW}💡 For production use, consider setting up systemd service${NC}"
echo -e "${YELLOW}   Run: sudo cp monitoring/config/ainews-monitoring.service /etc/systemd/system/${NC}"
echo ""
echo -e "${GREEN}✨ Background service is now running!${NC}"