#!/bin/bash

# Enhanced AI News Monitoring System Startup Script
# Version 6.1.0 - Enhanced Monitoring & Deployment

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
MONITORING_PORT=8001
LOG_FILE="monitoring/logs/monitoring.log"
PID_FILE="monitoring.pid"
HEALTH_CHECK_TIMEOUT=30
MEMORY_THRESHOLD_MB=7000

echo -e "${BLUE}🚀 AI News Monitoring System v6.1.0${NC}"
echo -e "${BLUE}Enhanced Monitoring & RSS Integration${NC}"
echo ""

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

# Change to script directory
cd "$(dirname "$0")"

# Check if monitoring is already running
if [ -f "$PID_FILE" ]; then
    PID=$(cat $PID_FILE)
    if ps -p $PID > /dev/null 2>&1; then
        log_warning "Monitoring system is already running (PID: $PID)"
        log_info "Dashboard: http://localhost:$MONITORING_PORT"
        log_info "Use ./stop_monitoring.sh to stop the service"
        exit 1
    else
        log_warning "Removing stale PID file"
        rm $PID_FILE
    fi
fi

# Additional process check
EXISTING_PROCESSES=$(ps aux | grep -E "(monitoring\.app|monitoring/app\.py)" | grep -v grep | awk '{print $2}')
if [ ! -z "$EXISTING_PROCESSES" ]; then
    log_warning "Found existing monitoring processes: $EXISTING_PROCESSES"
    log_info "Use ./stop_monitoring.sh to clean up existing processes"
    exit 1
fi

# System Requirements Check
log_info "Checking system requirements..."

# Check available memory
AVAILABLE_MEMORY=$(free -m | awk 'NR==2{printf "%.0f", $7}')
if [ "$AVAILABLE_MEMORY" -lt "$MEMORY_THRESHOLD_MB" ]; then
    log_warning "Low available memory: ${AVAILABLE_MEMORY}MB (recommended: >${MEMORY_THRESHOLD_MB}MB)"
    log_info "Consider freeing up memory or adjusting memory thresholds"
fi

# Check port availability
if lsof -i:$MONITORING_PORT > /dev/null 2>&1; then
    log_error "Port $MONITORING_PORT is already in use"
    log_info "Check what's using the port: lsof -i:$MONITORING_PORT"
    exit 1
fi

# Check database files
log_info "Checking database files..."

if [ ! -f "data/ainews.db" ]; then
    log_error "Main database data/ainews.db not found!"
    log_info "Run the parser first to create the database: python main.py --rss-scrape"
    exit 1
fi

if [ ! -f "monitoring/data/monitoring.db" ]; then
    log_warning "Monitoring database not found, will be created automatically"
fi

# Check log directory
log_info "Setting up logging..."
mkdir -p monitoring/logs
mkdir -p monitoring/logs/archive

# Python environment check
log_info "Checking Python environment..."

# Determine Python interpreter
if [ -f "venv/bin/python" ]; then
    PYTHON="venv/bin/python"
    PIP="venv/bin/pip"
    log_success "Using virtual environment"
elif [ -n "$VIRTUAL_ENV" ]; then
    PYTHON="python"
    PIP="pip"
    log_success "Using active virtual environment: $VIRTUAL_ENV"
else
    log_error "Virtual environment not found!"
    log_info "Create one with: python3 -m venv venv && source venv/bin/activate"
    exit 1
fi

# Check Python version
PYTHON_VERSION=$($PYTHON --version 2>&1 | cut -d' ' -f2)
log_info "Python version: $PYTHON_VERSION"

# Check required packages
log_info "Checking dependencies..."
REQUIRED_PACKAGES="fastapi uvicorn psutil sqlite3 websockets"
MISSING_PACKAGES=""

for package in $REQUIRED_PACKAGES; do
    if ! $PYTHON -c "import $package" 2>/dev/null; then
        MISSING_PACKAGES="$MISSING_PACKAGES $package"
    fi
done

if [ ! -z "$MISSING_PACKAGES" ]; then
    log_warning "Missing packages:$MISSING_PACKAGES"
    log_info "Installing missing dependencies..."
    $PIP install -r monitoring/requirements.txt
fi

# Initialize monitoring database and views
log_info "Initializing monitoring system..."
$PYTHON -c "
import sys
sys.path.append('.')
from monitoring.database import MonitoringDatabase
from monitoring.init_views import initialize_database_views

# Initialize monitoring database
db = MonitoringDatabase()
db.initialize()

# Initialize database views
initialize_database_views()
print('Database initialization completed')
"

# RSS Feed validation
log_info "Validating RSS feed configuration..."
RSS_SOURCES_COUNT=$($PYTHON -c "
import json
with open('sources.json', 'r') as f:
    sources = json.load(f)
rss_count = sum(1 for s in sources if s.get('rss_url'))
print(rss_count)
")
log_info "Found $RSS_SOURCES_COUNT RSS sources configured"

# Pre-start system checks
log_info "Running pre-start system checks..."

# Check disk space (minimum 1GB free)
DISK_SPACE=$(df . | tail -1 | awk '{print $4}')
if [ "$DISK_SPACE" -lt 1048576 ]; then  # 1GB in KB
    log_warning "Low disk space: $(($DISK_SPACE/1024))MB available"
fi

# Memory monitoring setup
log_info "Setting up memory monitoring..."
$PYTHON -c "
from monitoring.memory_monitor import initialize_memory_monitor
monitor = initialize_memory_monitor()
print(f'Memory thresholds - Warning: {monitor.warning_threshold}MB, Critical: {monitor.critical_threshold}MB')
"

# Start the monitoring system
log_info "Starting monitoring system..."

# Set environment variables
export MONITORING_PORT=$MONITORING_PORT
export LOG_LEVEL=INFO
export MEMORY_WARNING_THRESHOLD=$MEMORY_THRESHOLD_MB

# Start monitoring with enhanced logging
nohup $PYTHON -m monitoring.app > monitoring/logs/startup.log 2>&1 &
MONITOR_PID=$!

# Save PID
echo $MONITOR_PID > $PID_FILE

log_info "Monitoring system starting (PID: $MONITOR_PID)..."

# Health check with timeout
log_info "Performing health check..."
HEALTH_CHECK_COUNT=0
while [ $HEALTH_CHECK_COUNT -lt $HEALTH_CHECK_TIMEOUT ]; do
    if curl -s http://localhost:$MONITORING_PORT/api/health > /dev/null 2>&1; then
        log_success "Health check passed"
        break
    fi
    
    # Check if process is still running
    if ! ps -p $MONITOR_PID > /dev/null 2>&1; then
        log_error "Monitoring process died during startup"
        log_info "Check startup.log for errors:"
        tail -20 monitoring/logs/startup.log
        rm -f $PID_FILE
        exit 1
    fi
    
    sleep 1
    HEALTH_CHECK_COUNT=$((HEALTH_CHECK_COUNT + 1))
    echo -n "."
done

echo ""

if [ $HEALTH_CHECK_COUNT -eq $HEALTH_CHECK_TIMEOUT ]; then
    log_error "Health check timeout after ${HEALTH_CHECK_TIMEOUT}s"
    log_info "Process may still be starting. Check manually: curl http://localhost:$MONITORING_PORT/api/health"
else
    log_success "Monitoring system is healthy and ready"
fi

# Display startup information
echo ""
echo -e "${GREEN}🎉 AI News Monitoring System Started Successfully!${NC}"
echo ""
echo -e "${BLUE}📊 Dashboard Features:${NC}"
echo "   • Control Panel - Parser management & last parsed dates"
echo "   • Articles Browser - Search and analyze parsed content"
echo "   • Memory Monitor - Real-time usage with cleanup automation"
echo "   • RSS Health Monitor - Feed status and performance tracking"
echo "   • Error Management - Advanced error analysis and export"
echo "   • Log Viewer - Real-time log streaming and analysis"
echo ""
echo -e "${BLUE}🌐 Access Points:${NC}"
echo "   • Dashboard: http://localhost:$MONITORING_PORT"
echo "   • Health Check: http://localhost:$MONITORING_PORT/api/health"
echo "   • API Docs: http://localhost:$MONITORING_PORT/docs"
echo ""
echo -e "${BLUE}📁 Log Files:${NC}"
echo "   • Main Log: monitoring/logs/monitoring.log"
echo "   • Startup Log: monitoring/logs/startup.log"
echo "   • Error Log: monitoring/logs/errors.log"
echo ""
echo -e "${BLUE}🔧 Management Commands:${NC}"
echo "   • Stop Service: ./stop_monitoring.sh"
echo "   • Background Mode: ./monitoring_background.sh"
echo "   • Check Status: curl http://localhost:$MONITORING_PORT/api/health"
echo ""
echo -e "${YELLOW}⚡ System Information:${NC}"
echo "   • PID: $MONITOR_PID"
echo "   • Port: $MONITORING_PORT"
echo "   • RSS Sources: $RSS_SOURCES_COUNT"
echo "   • Memory Available: ${AVAILABLE_MEMORY}MB"
echo ""
echo -e "${GREEN}✨ Ready for AI News monitoring operations!${NC}"