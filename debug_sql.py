#!/usr/bin/env python3
"""
Debug script to test the failing SQL query
"""
import sqlite3
from pathlib import Path

# Database paths
ainews_db_path = str(Path(__file__).parent / "data" / "ainews.db")
monitoring_db_path = str(Path(__file__).parent / "data" / "monitoring.db")

print(f"Testing ainews database: {ainews_db_path}")
print(f"Testing monitoring database: {monitoring_db_path}")

# Test 1: Check if sources table exists in ainews.db
try:
    with sqlite3.connect(ainews_db_path) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Check table structure
        cursor.execute("PRAGMA table_info(sources)")
        columns = cursor.fetchall()
        print("\nSources table columns in ainews.db:")
        for col in columns:
            print(f"  {col['name']} - {col['type']}")
        
        # Test the problematic query
        query = """
            SELECT 
                s.source_id,
                s.name,
                s.url,
                s.type,
                s.has_rss,
                s.last_status,
                s.last_error,
                s.success_rate,
                s.last_parsed,
                s.total_articles,
                COUNT(DISTINCT a24.article_id) as recent_articles_24h,
                COUNT(DISTINCT CASE WHEN a24.content_status = 'failed' THEN a24.article_id END) as recent_errors_24h,
                AVG(CASE 
                    WHEN a24.parsed_at IS NOT NULL AND a24.created_at IS NOT NULL 
                    AND (julianday(a24.parsed_at) - julianday(a24.created_at)) * 86400000 BETWEEN 0 AND 300000
                    THEN (julianday(a24.parsed_at) - julianday(a24.created_at)) * 86400000 
                    ELSE NULL 
                END) as avg_parse_time_ms
            FROM sources s
            LEFT JOIN articles a24 ON s.source_id = a24.source_id 
                AND a24.created_at >= datetime('now', '-24 hours')
            GROUP BY s.source_id
            LIMIT 1
        """
        
        cursor.execute(query)
        result = cursor.fetchone()
        print(f"\nQuery result: {dict(result) if result else 'No results'}")
        print("SUCCESS: Query executed on ainews.db")
        
except Exception as e:
    print(f"ERROR in ainews.db: {e}")

# Test 2: Check if sources table exists in monitoring.db
try:
    with sqlite3.connect(monitoring_db_path) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Check if sources table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sources'")
        sources_table = cursor.fetchone()
        
        if sources_table:
            cursor.execute("PRAGMA table_info(sources)")
            columns = cursor.fetchall()
            print("\nSources table columns in monitoring.db:")
            for col in columns:
                print(f"  {col['name']} - {col['type']}")
        else:
            print("\nSources table does NOT exist in monitoring.db")
            
            # List all tables
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = cursor.fetchall()
            print("Available tables in monitoring.db:")
            for table in tables:
                print(f"  {table['name']}")

except Exception as e:
    print(f"ERROR in monitoring.db: {e}")

print("\nDEBUG: Test complete")