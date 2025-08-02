#!/usr/bin/env python3
"""
Monitor parsing progress in real-time
"""
import time
import sqlite3
from datetime import datetime, timedelta

def monitor_progress():
    """Monitor real-time parsing progress"""
    print("🔍 AI News Parser - Real-time Progress Monitor")
    print("=" * 60)
    
    prev_stats = None
    
    try:
        while True:
            # Get current stats
            conn = sqlite3.connect('data/ainews.db')
            cursor = conn.cursor()
            
            # Articles count
            cursor.execute("SELECT COUNT(*) FROM articles")
            total_articles = cursor.fetchone()[0]
            
            # Recent articles (last hour)
            cursor.execute("""
                SELECT COUNT(*) FROM articles 
                WHERE created_at > datetime('now', '-1 hour')
            """)
            recent_articles = cursor.fetchone()[0]
            
            # Sources with articles  
            cursor.execute("""
                SELECT COUNT(DISTINCT source_id) FROM articles
            """)
            active_sources = cursor.fetchone()[0]
            
            # Recent activity by source
            cursor.execute("""
                SELECT source_id, COUNT(*) as count, MAX(created_at) as last_article
                FROM articles 
                WHERE created_at > datetime('now', '-1 hour')
                GROUP BY source_id
                ORDER BY count DESC
                LIMIT 5
            """)
            recent_by_source = cursor.fetchall()
            
            conn.close()
            
            # Display stats
            current_time = datetime.now().strftime("%H:%M:%S")
            print(f"\n[{current_time}] 📊 Current Status:")
            print(f"  Total Articles: {total_articles}")
            print(f"  Articles (last hour): {recent_articles}")
            print(f"  Active Sources: {active_sources}")
            
            # Show growth
            if prev_stats:
                growth = total_articles - prev_stats['total']
                if growth > 0:
                    print(f"  📈 Growth: +{growth} articles since last check")
            
            # Show recent activity by source  
            if recent_by_source:
                print(f"\n  🔥 Most Active Sources (last hour):")
                for source_id, count, last_article in recent_by_source:
                    print(f"    {source_id:20} | {count:3d} articles | {last_article}")
            
            prev_stats = {'total': total_articles}
            
            # Wait 30 seconds before next check
            time.sleep(30)
            
    except KeyboardInterrupt:
        print("\n\n👋 Monitoring stopped by user")
    except Exception as e:
        print(f"\n❌ Monitoring error: {e}")

if __name__ == "__main__":
    monitor_progress()