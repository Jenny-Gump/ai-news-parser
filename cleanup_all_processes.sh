#!/bin/bash

# Универсальный скрипт очистки ВСЕХ процессов AI News Parser

echo "🧹 UNIVERSAL CLEANUP: AI News Parser Processes"
echo "=============================================="

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "📁 Project directory: $PROJECT_DIR"

# Function to safely kill processes
safe_kill() {
    local pid=$1
    local name=$2
    
    if ps -p $pid > /dev/null 2>&1; then
        echo "🔪 Killing $name (PID: $pid)..."
        kill $pid 2>/dev/null
        sleep 2
        
        # Force kill if still running
        if ps -p $pid > /dev/null 2>&1; then
            echo "💀 Force killing $name (PID: $pid)..."
            kill -9 $pid 2>/dev/null
        fi
        
        return 0
    else
        return 1
    fi
}

echo ""
echo "🔍 Searching for AI News Parser processes..."

# 1. Find monitoring processes
MONITORING_PIDS=$(ps aux | grep -E "(monitoring\.app|monitoring/app\.py)" | grep -v grep | awk '{print $2}')
if [ ! -z "$MONITORING_PIDS" ]; then
    echo "🎯 Found monitoring processes:"
    ps aux | grep -E "(monitoring\.app|monitoring/app\.py)" | grep -v grep
    for pid in $MONITORING_PIDS; do
        safe_kill $pid "monitoring"
    done
fi

# 2. Find main.py crawl processes  
CRAWL_PIDS=$(ps aux | grep -E "(main\.py.*--crawl|python.*main\.py)" | grep -v grep | awk '{print $2}')
if [ ! -z "$CRAWL_PIDS" ]; then
    echo "🎯 Found crawl processes:"
    ps aux | grep -E "(main\.py.*--crawl|python.*main\.py)" | grep -v grep
    for pid in $CRAWL_PIDS; do
        safe_kill $pid "crawl"
    done
fi

# 3. Find uvicorn processes (FastAPI servers)
UVICORN_PIDS=$(ps aux | grep -E "uvicorn.*8001|uvicorn.*app" | grep -v grep | awk '{print $2}')
if [ ! -z "$UVICORN_PIDS" ]; then
    echo "🎯 Found uvicorn processes:"
    ps aux | grep -E "uvicorn.*8001|uvicorn.*app" | grep -v grep
    for pid in $UVICORN_PIDS; do
        safe_kill $pid "uvicorn"
    done
fi

# 4. Find any Python processes in this project directory
PYTHON_PIDS=$(ps aux | grep "python.*$PROJECT_DIR" | grep -v grep | awk '{print $2}')
if [ ! -z "$PYTHON_PIDS" ]; then
    echo "⚠️  Found Python processes in project directory:"
    ps aux | grep "python.*$PROJECT_DIR" | grep -v grep
    
    read -p "❓ Kill these processes? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        for pid in $PYTHON_PIDS; do
            safe_kill $pid "python"
        done
    fi
fi

# 5. Clean up PID files
echo ""
echo "🧹 Cleaning up PID files..."
for pidfile in monitoring.pid crawl.pid parser.pid; do
    if [ -f "$pidfile" ]; then
        echo "🗑️  Removing $pidfile"
        rm "$pidfile"
    fi
done

# 6. Final check
echo ""
echo "🔍 Final process check..."
REMAINING=$(ps aux | grep -E "(monitoring|main\.py|uvicorn.*8001)" | grep -v grep | wc -l)

if [ $REMAINING -eq 0 ]; then
    echo "✅ SUCCESS: All AI News Parser processes cleaned up!"
else
    echo "⚠️  Warning: $REMAINING processes still running:"
    ps aux | grep -E "(monitoring|main\.py|uvicorn.*8001)" | grep -v grep
fi

echo ""
echo "🎉 Cleanup completed!"
echo "💡 To prevent future issues:"
echo "   - Always use ./stop_monitoring.sh to stop monitoring"
echo "   - Check for running processes before starting new ones"
echo "   - Use this script if you see multiple duplicate processes"