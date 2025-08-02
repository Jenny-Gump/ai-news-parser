#!/usr/bin/env python3
"""
Debug script to check the actual path resolution
"""
from pathlib import Path
import os

# Test how MonitoringDatabase calculates the path
monitoring_file = Path(__file__).parent / "monitoring" / "database.py"
ainews_db_path = str(monitoring_file.parent.parent / "data" / "ainews.db")

print(f"Current working directory: {os.getcwd()}")
print(f"Script location: {__file__}")
print(f"Monitoring database.py location: {monitoring_file}")
print(f"Calculated ainews_db_path: {ainews_db_path}")
print(f"Path exists: {Path(ainews_db_path).exists()}")

# Test the actual path calculation used by MonitoringDatabase
monitoring_db_file = "/Users/skynet/Desktop/AI DEV/ainews/ai-news-parser/monitoring/database.py"
actual_path = str(Path(monitoring_db_file).parent.parent / "data" / "ainews.db")
print(f"Actual calculated path: {actual_path}")
print(f"Actual path exists: {Path(actual_path).exists()}")

# Check if we're in the right working directory
import sys
sys.path.append('/Users/skynet/Desktop/AI DEV/ainews/ai-news-parser')
from monitoring.database import MonitoringDatabase

# Initialize and check
try:
    db = MonitoringDatabase("/Users/skynet/Desktop/AI DEV/ainews/ai-news-parser/data/monitoring.db")
    print(f"MonitoringDatabase.ainews_db_path: {db.ainews_db_path}")
    print(f"Path exists: {Path(db.ainews_db_path).exists()}")
    
    # Test direct connection
    import sqlite3
    with sqlite3.connect(db.ainews_db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        print(f"Tables in ainews.db: {[t[0] for t in tables]}")
        
except Exception as e:
    print(f"ERROR: {e}")