#!/usr/bin/env python3
"""
Test script for the alerting and automation system
"""
import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent))

from monitoring.database import MonitoringDatabase
from monitoring.alerting import AlertManager
from monitoring.automation import AutomationEngine
from monitoring.models import SourceMetrics, SystemMetrics, PerformanceMetrics, AlertLevel
from datetime import datetime


async def test_alerting_system():
    """Test the alerting and automation system"""
    print("Testing Alerting and Automation System\n")
    
    # Initialize components
    db = MonitoringDatabase("data/monitoring.db")
    alert_manager = AlertManager(db)
    automation_engine = AutomationEngine(db, alert_manager)
    
    # Link automation engine to alert manager
    alert_manager.automation_engine = automation_engine
    
    print("1. Testing Source Alerts")
    print("-" * 50)
    
    # Create a test source with poor metrics
    test_source = SourceMetrics(
        source_id="test_source",
        name="Test Source",
        url="https://example.com",
        type="news",
        has_rss=True,
        last_status="error",
        last_error="Connection timeout",
        success_rate=20.0,  # Low success rate
        last_parsed=datetime.now(),
        total_articles=100,
        recent_articles_24h=2,
        recent_errors_24h=8,  # High error count
        avg_parse_time_ms=45000,  # Slow parsing
        health_score=25.0  # Low health score
    )
    
    # Check for alerts
    source_alerts = alert_manager.check_source_alerts(test_source)
    print(f"Generated {len(source_alerts)} source alerts:")
    for alert in source_alerts:
        print(f"  - [{alert.level.value.upper()}] {alert.title}")
        print(f"    {alert.message}")
    
    # Process alerts
    alert_manager.process_alerts(source_alerts)
    
    print("\n2. Testing System Alerts")
    print("-" * 50)
    
    # Create test system metrics
    test_system = SystemMetrics(
        total_sources=100,
        active_sources=25,  # Only 25% active
        error_sources=60,   # Many error sources
        blocked_sources=15,
        total_articles=10000,
        articles_24h=50,
        articles_7d=350,
        total_media_files=5000,
        media_downloaded=4500,
        media_failed=500,
        avg_article_parse_time_ms=2000,
        avg_media_download_time_ms=1000,
        database_size_mb=4500,  # Large database
        last_update=datetime.now()
    )
    
    system_alerts = alert_manager.check_system_alerts(test_system)
    print(f"Generated {len(system_alerts)} system alerts:")
    for alert in system_alerts:
        print(f"  - [{alert.level.value.upper()}] {alert.title}")
        print(f"    {alert.message}")
    
    alert_manager.process_alerts(system_alerts)
    
    print("\n3. Testing Performance Alerts")
    print("-" * 50)
    
    # Create test performance metrics
    test_performance = PerformanceMetrics(
        timestamp=datetime.now(),
        cpu_usage_percent=85.0,    # High CPU
        memory_usage_mb=3500,      # High memory
        disk_usage_percent=88.0,   # High disk usage
        active_connections=50,
        queue_size=800,           # Large queue
        parse_rate_per_minute=0.3,  # Low parse rate
        error_rate_percent=25.0
    )
    
    performance_alerts = alert_manager.check_performance_alerts(test_performance)
    print(f"Generated {len(performance_alerts)} performance alerts:")
    for alert in performance_alerts:
        print(f"  - [{alert.level.value.upper()}] {alert.title}")
        print(f"    {alert.message}")
    
    alert_manager.process_alerts(performance_alerts)
    
    print("\n4. Testing Alert Summary")
    print("-" * 50)
    
    summary = alert_manager.get_alert_summary()
    print(f"Total active alerts: {summary['total_active']}")
    print(f"By level: {summary['by_level']}")
    print(f"By source: {summary['by_source']}")
    
    print("\n5. Testing Alert Deduplication")
    print("-" * 50)
    
    # Try to generate the same alerts again
    duplicate_alerts = alert_manager.check_source_alerts(test_source)
    print(f"Duplicate alert check generated {len(duplicate_alerts)} alerts (should be 0 due to deduplication)")
    
    print("\n6. Testing Automation Status")
    print("-" * 50)
    
    automation_status = automation_engine.get_automation_status()
    print(f"Automation enabled: {automation_status['enabled']}")
    print(f"Disabled sources: {len(automation_status['disabled_sources'])}")
    print(f"Scheduled jobs: {len(automation_status['scheduled_jobs'])}")
    
    print("\n7. Testing Active Alerts Retrieval")
    print("-" * 50)
    
    active_alerts = db.get_active_alerts()
    print(f"Found {len(active_alerts)} active alerts in database")
    for alert in active_alerts[:5]:  # Show first 5
        print(f"  - {alert.timestamp.strftime('%Y-%m-%d %H:%M')} [{alert.level.value}] {alert.title}")
    
    print("\nTest completed successfully!")


if __name__ == "__main__":
    asyncio.run(test_alerting_system())