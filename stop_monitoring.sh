#!/bin/bash

# Остановка ВСЕХ процессов системы мониторинга

echo "🛑 Остановка ВСЕХ процессов мониторинга..."

# Function to kill processes safely
kill_processes() {
    local pids=("$@")
    local killed=0
    
    for pid in "${pids[@]}"; do
        if ps -p $pid > /dev/null 2>&1; then
            echo "🔪 Stopping process $pid..."
            kill $pid
            sleep 1
            
            # If still running, force kill
            if ps -p $pid > /dev/null 2>&1; then
                echo "💀 Force killing process $pid..."
                kill -9 $pid
            fi
            killed=$((killed + 1))
        fi
    done
    
    return $killed
}

# 1. Try PID file first
if [ -f "monitoring.pid" ]; then
    PID=$(cat monitoring.pid)
    if ps -p $PID > /dev/null 2>&1; then
        echo "✅ Found monitoring process from PID file: $PID"
        kill_processes $PID
        rm monitoring.pid
    else
        echo "⚠️  PID file exists but process $PID not found"
        rm monitoring.pid
    fi
fi

# 2. Find ALL monitoring processes (not just from PID file)
echo "🔍 Searching for ALL monitoring processes..."

MONITORING_PIDS=$(ps aux | grep -E "(monitoring\.app|monitoring/app\.py|uvicorn.*monitoring)" | grep -v grep | awk '{print $2}')

if [ ! -z "$MONITORING_PIDS" ]; then
    echo "🎯 Found monitoring processes: $MONITORING_PIDS"
    kill_processes $MONITORING_PIDS
    echo "✅ All monitoring processes stopped"
else
    echo "ℹ️  No monitoring processes found"
fi

# 3. Find any remaining Python processes in this directory
echo "🧹 Checking for any remaining related processes..."

PROJECT_PIDS=$(ps aux | grep "python.*$(pwd)" | grep -v grep | awk '{print $2}')

if [ ! -z "$PROJECT_PIDS" ]; then
    echo "⚠️  Found related Python processes: $PROJECT_PIDS"
    echo "🔍 Details:"
    ps aux | grep "python.*$(pwd)" | grep -v grep
    
    read -p "❓ Kill these processes too? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        kill_processes $PROJECT_PIDS
        echo "✅ Related processes stopped"
    fi
fi

# 4. Clean up any remaining files
if [ -f "monitoring.pid" ]; then
    rm monitoring.pid
    echo "🧹 Removed PID file"
fi

if [ -f "monitoring.log" ]; then
    echo "📝 Log file monitoring.log preserved"
fi

echo "🎉 Monitoring cleanup completed!"