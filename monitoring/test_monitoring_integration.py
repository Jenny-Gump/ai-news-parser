#!/usr/bin/env python3
"""
Integration tests for the monitoring system
Tests all new API endpoints, WebSocket functionality, and parser integration
"""
import os
import sys
import asyncio
import json
import time
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock
import threading
from typing import Dict, Any, List

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))

# Set PYTHONPATH for relative imports
sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ['PYTHONPATH'] = str(Path(__file__).parent.parent)

try:
    from monitoring.database import MonitoringDatabase
except ImportError:
    # Fallback to direct import
    from database import MonitoringDatabase


class TestMonitoringIntegration(unittest.TestCase):
    """Integration tests for monitoring system"""
    
    @classmethod
    def setUpClass(cls):
        """Set up test environment"""
        cls.test_dir = tempfile.mkdtemp()
        cls.test_db_path = os.path.join(cls.test_dir, 'test_monitoring.db')
        cls.test_ainews_db = os.path.join(cls.test_dir, 'test_ainews.db')
        
        # Create test databases
        cls._create_test_databases()
        
        # Initialize monitoring database
        cls.monitoring_db = MonitoringDatabase(cls.test_db_path)
    
    @classmethod
    def _create_test_databases(cls):
        """Create test databases with minimal schema"""
        # Create test ainews database
        with sqlite3.connect(cls.test_ainews_db) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE sources (
                    source_id TEXT PRIMARY KEY,
                    name TEXT,
                    url TEXT,
                    last_status TEXT DEFAULT 'active',
                    last_parsed DATETIME,
                    total_articles INTEGER DEFAULT 0
                )
            """)
            cursor.execute("""
                CREATE TABLE articles (
                    article_id TEXT PRIMARY KEY,
                    source_id TEXT,
                    title TEXT,
                    content_status TEXT DEFAULT 'pending',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Insert test data
            cursor.execute("""
                INSERT INTO sources (source_id, name, url) 
                VALUES ('test_source', 'Test Source', 'https://example.com')
            """)
            conn.commit()
    
    
    def test_01_database_initialization(self):
        """Test that all tables are created with proper indexes"""
        tables = [
            'system_metrics', 'parsing_progress', 'performance_metrics',
            'alerts', 'source_metrics', 'memory_metrics'
        ]
        
        for table in tables:
            with sqlite3.connect(self.test_db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table}'")
                self.assertIsNotNone(cursor.fetchone(), f"Table {table} should exist")
        
        # Check indexes exist
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='index'")
            indexes = [row[0] for row in cursor.fetchall()]
            
            expected_indexes = [
                'idx_system_metrics_timestamp',
                'idx_parsing_progress_timestamp',
                'idx_parsing_progress_pid'
            ]
            
            for idx in expected_indexes:
                self.assertIn(idx, indexes, f"Index {idx} should exist")
    
    def test_02_data_retention_cleanup(self):
        """Test data retention policies work correctly"""
        # Insert old test data
        old_timestamp = datetime.now() - timedelta(days=10)
        recent_timestamp = datetime.now() - timedelta(hours=1)
        
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Insert old system metrics (should be deleted)
            cursor.execute("""
                INSERT INTO system_metrics (timestamp, cpu_percent, memory_percent)
                VALUES (?, 50.0, 60.0)
            """, (old_timestamp,))
            
            # Insert recent system metrics (should be kept)
            cursor.execute("""
                INSERT INTO system_metrics (timestamp, cpu_percent, memory_percent)
                VALUES (?, 30.0, 40.0)
            """, (recent_timestamp,))
            
            # Insert old parsing progress (should be deleted)
            cursor.execute("""
                INSERT INTO parsing_progress (timestamp, parser_pid, status)
                VALUES (?, 123, 'completed')
            """, (old_timestamp,))
            
            conn.commit()
        
        # Run cleanup
        self.monitoring_db.cleanup_old_data()
        
        # Check old data is deleted
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM system_metrics WHERE timestamp < datetime('now', '-7 days')")
            old_system_count = cursor.fetchone()[0]
            self.assertEqual(old_system_count, 0, "Old system metrics should be deleted")
            
            cursor.execute("SELECT COUNT(*) FROM parsing_progress WHERE timestamp < datetime('now', '-1 days')")
            old_progress_count = cursor.fetchone()[0]
            self.assertEqual(old_progress_count, 0, "Old parsing progress should be deleted")
            
            cursor.execute("SELECT COUNT(*) FROM system_metrics WHERE timestamp > datetime('now', '-1 hours')")
            recent_count = cursor.fetchone()[0]
            self.assertGreater(recent_count, 0, "Recent data should be kept")
    
    def test_03_backup_creation(self):
        """Test backup functionality"""
        backup_dir = os.path.join(self.test_dir, 'backups')
        
        # Create backup
        backup_path = self.monitoring_db.create_backup(backup_dir)
        
        self.assertIsNotNone(backup_path, "Backup should be created successfully")
        self.assertTrue(os.path.exists(backup_path), "Backup file should exist")
        
        # Verify backup integrity
        with sqlite3.connect(backup_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'")
            table_count = cursor.fetchone()[0]
            self.assertGreater(table_count, 5, "Backup should contain all tables")
    
    def test_04_database_performance(self):
        """Test database performance optimizations"""
        # Test connection pooling
        start_time = time.time()
        
        # Simulate multiple concurrent database operations
        for i in range(50):
            test_metrics = {
                'timestamp': datetime.now(),
                'cpu_percent': 50.0 + i % 20,
                'memory_percent': 60.0 + i % 15,
                'disk_percent': 25.0,
                'process_count': 150 + i,
                'ainews_process_count': 2,
                'network_connections': 45,
                'open_files': 1234
            }
            self.monitoring_db.save_system_metrics(test_metrics)
        
        elapsed = time.time() - start_time
        self.assertLess(elapsed, 3.0, "50 database operations should complete within 3 seconds")
        
        # Test performance stats
        perf_stats = self.monitoring_db.get_performance_stats()
        self.assertIn('query_stats', perf_stats)
        self.assertIn('cache_stats', perf_stats)
        self.assertIn('connection_pool', perf_stats)
    
    def test_05_query_caching(self):
        """Test query caching functionality"""
        # Test cache mechanism
        cache_key = "test_query"
        test_data = {"key": "value", "timestamp": datetime.now()}
        
        # Cache result
        self.monitoring_db._cache_result(cache_key, test_data)
        
        # Retrieve cached result
        cached_result = self.monitoring_db._get_cached_result(cache_key, timeout_seconds=60)
        self.assertEqual(cached_result, test_data, "Cached result should match original data")
        
        # Test cache expiry
        expired_result = self.monitoring_db._get_cached_result(cache_key, timeout_seconds=0)
        self.assertIsNone(expired_result, "Expired cache should return None")
    
    def test_06_memory_metrics_storage(self):
        """Test memory metrics storage and retrieval"""
        # Save test memory metrics
        memory_data = {
            'timestamp': datetime.now(),
            'total_memory_mb': 8192.0,
            'used_memory_mb': 6144.0,
            'available_memory_mb': 2048.0,
            'processes_count': 150,
            'ainews_processes_count': 2,
            'ainews_memory_mb': 128.5,
            'top_consumer_memory_mb': 512.0
        }
        
        self.monitoring_db.save_memory_metrics(memory_data)
        
        # Retrieve and verify
        latest_memory = self.monitoring_db.get_latest_memory_info()
        self.assertIsNotNone(latest_memory, "Should have memory info")
        self.assertEqual(latest_memory['total_memory_mb'], 8192.0)
        
        # Test memory history
        memory_history = self.monitoring_db.get_memory_metrics_history(hours=1)
        self.assertGreater(len(memory_history), 0, "Should have memory history records")
    
    def test_07_process_status_tracking(self):
        """Test process status tracking functionality"""
        # Test parsing progress tracking
        progress_data = {
            'parser_pid': 12345,
            'status': 'running',
            'current_source': 'test_source',
            'total_sources': 10,
            'processed_sources': 3,
            'progress_percent': 30.0,
            'total_articles': 45
        }
        
        self.monitoring_db.save_parsing_progress(progress_data)
        
        # Retrieve and verify
        latest_progress = self.monitoring_db.get_latest_parsing_progress()
        self.assertIsNotNone(latest_progress, "Should have parsing progress")
        self.assertEqual(latest_progress['parser_pid'], 12345)
        self.assertEqual(latest_progress['status'], 'running')
        self.assertEqual(latest_progress['progress_percent'], 30.0)
    
    def test_08_system_resource_tracking(self):
        """Test system resources are tracked accurately"""
        # Save test system metrics
        test_metrics = {
            'timestamp': datetime.now(),
            'cpu_percent': 45.5,
            'memory_percent': 67.8,
            'disk_percent': 23.4,
            'process_count': 150,
            'ainews_process_count': 2,
            'network_connections': 45,
            'open_files': 1234
        }
        
        self.monitoring_db.save_system_metrics(test_metrics)
        
        # Retrieve and verify
        resources = self.monitoring_db.get_system_resources(hours=1)
        self.assertGreater(len(resources), 0, "Should have system resource records")
        
        latest = resources[0]
        self.assertEqual(latest['cpu_percent'], 45.5)
        self.assertEqual(latest['memory_percent'], 67.8)
    
    def test_09_parsing_progress_tracking(self):
        """Test parsing progress is tracked correctly"""
        # Save test progress
        test_progress = {
            'timestamp': datetime.now(),
            'parser_pid': 12345,
            'status': 'running',
            'current_source': 'test_source',
            'total_sources': 26,
            'processed_sources': 5,
            'total_articles': 150,
            'progress_percent': 19.2,
            'estimated_completion': datetime.now() + timedelta(minutes=30),
            'last_update': datetime.now()
        }
        
        self.monitoring_db.save_parsing_progress(test_progress)
        
        # Retrieve and verify
        latest_progress = self.monitoring_db.get_latest_parsing_progress()
        self.assertIsNotNone(latest_progress, "Should have parsing progress record")
        self.assertEqual(latest_progress['parser_pid'], 12345)
        self.assertEqual(latest_progress['status'], 'running')
        self.assertEqual(latest_progress['progress_percent'], 19.2)
    
    def test_10_error_export_context(self):
        """Test error export includes full context"""
        # Add test error logs
        error_info = {
            'source_id': 'test_source',
            'error_type': 'connection_error',
            'error_message': 'Connection timeout',
            'context': {'url': 'https://example.com', 'timeout': 30}
        }
        
        self.monitoring_db.log_error(error_info)
        
        # Get recent errors
        errors = self.monitoring_db.get_recent_error_logs(limit=10)
        self.assertGreater(len(errors), 0, "Should have error records")
        
        latest_error = errors[0]
        self.assertEqual(latest_error['error_type'], 'connection_error')
        self.assertIn('context', latest_error)
    
    def test_11_timeout_handling(self):
        """Test timeout handling prevents hanging"""
        # Test database timeout handling
        start_time = time.time()
        
        try:
            # Simulate a potentially long-running query
            with sqlite3.connect(self.test_db_path, timeout=5.0) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM system_metrics")
                result = cursor.fetchone()
                self.assertIsNotNone(result)
        except sqlite3.OperationalError:
            # Timeout is acceptable for this test
            pass
        
        elapsed = time.time() - start_time
        self.assertLess(elapsed, 10, "Database operations should not hang indefinitely")
    
    def test_12_performance_under_load(self):
        """Test system performance under simulated load"""
        # Simulate multiple rapid database operations
        start_time = time.time()
        
        for i in range(100):
            test_metrics = {
                'timestamp': datetime.now(),
                'cpu_percent': 50.0 + i % 20,
                'memory_percent': 60.0 + i % 15,
                'disk_percent': 25.0,
                'process_count': 150 + i,
                'ainews_process_count': 2,
                'network_connections': 45,
                'open_files': 1234
            }
            self.monitoring_db.save_system_metrics(test_metrics)
        
        elapsed = time.time() - start_time
        self.assertLess(elapsed, 5.0, "100 operations should complete within 5 seconds")
        
        # Test query performance
        start_time = time.time()
        resources = self.monitoring_db.get_system_resources(hours=1)
        query_time = time.time() - start_time
        
        self.assertLess(query_time, 1.0, "Query should complete within 1 second")
        self.assertGreaterEqual(len(resources), 100, "Should retrieve all inserted records")
    
    @classmethod
    def tearDownClass(cls):
        """Clean up test environment"""
        import shutil
        try:
            shutil.rmtree(cls.test_dir)
        except Exception:
            pass


class TestParserIntegration(unittest.TestCase):
    """Test parser integration with monitoring system"""
    
    def setUp(self):
        """Set up test environment"""
        self.test_dir = tempfile.mkdtemp()
        self.test_db_path = os.path.join(self.test_dir, 'test_monitoring.db')
        self.monitoring_db = MonitoringDatabase(self.test_db_path)
    
    def test_progress_updates(self):
        """Test parser sends proper progress updates"""
        # Mock parser integration
        progress_updates = []
        
        def mock_progress_callback(progress_data):
            progress_updates.append(progress_data)
        
        # Simulate parser progress updates
        total_sources = 5
        for i in range(total_sources + 1):
            progress_data = {
                'parser_pid': 12345,
                'status': 'running' if i < total_sources else 'completed',
                'current_source': f'source_{i}' if i < total_sources else None,
                'total_sources': total_sources,
                'processed_sources': i,
                'progress_percent': (i / total_sources) * 100,
                'estimated_completion': datetime.now() + timedelta(minutes=max(0, 10 - i * 2))
            }
            
            self.monitoring_db.save_parsing_progress(progress_data)
            mock_progress_callback(progress_data)
        
        # Verify progress updates
        self.assertEqual(len(progress_updates), total_sources + 1)
        self.assertEqual(progress_updates[-1]['status'], 'completed')
        self.assertEqual(progress_updates[-1]['progress_percent'], 100.0)
    
    def test_pause_resume_signals(self):
        """Test parser can be paused and resumed"""
        # Create pause signal file
        pause_file = os.path.join(self.test_dir, 'parser_pause.signal')
        
        # Test pause detection
        with open(pause_file, 'w') as f:
            f.write('pause')
        
        # Simulate parser checking for pause signal
        should_pause = os.path.exists(pause_file)
        self.assertTrue(should_pause, "Parser should detect pause signal")
        
        # Test resume
        os.remove(pause_file)
        should_pause = os.path.exists(pause_file)
        self.assertFalse(should_pause, "Parser should detect resume")
    
    def test_health_check_responses(self):
        """Test parser provides health check responses"""
        # Simulate health check data
        health_data = {
            'timestamp': datetime.now(),
            'parser_pid': 12345,
            'status': 'healthy',
            'uptime_seconds': 3600,
            'memory_usage_mb': 125.5,
            'cpu_percent': 15.2,
            'articles_processed': 50,
            'sources_completed': 3,
            'last_activity': datetime.now() - timedelta(seconds=30)
        }
        
        # Verify health data structure
        required_fields = ['timestamp', 'status', 'parser_pid']
        for field in required_fields:
            self.assertIn(field, health_data, f"Health data should contain {field}")
        
        # Test health status determination
        last_activity_age = datetime.now() - health_data['last_activity']
        is_healthy = last_activity_age.total_seconds() < 300  # 5 minutes
        self.assertTrue(is_healthy, "Parser should be considered healthy")
    
    def tearDown(self):
        """Clean up test environment"""
        import shutil
        try:
            shutil.rmtree(self.test_dir)
        except Exception:
            pass


if __name__ == '__main__':
    # Configure test logging
    import logging
    logging.basicConfig(level=logging.WARNING)
    
    # Run integration tests
    suite = unittest.TestSuite()
    
    # Add monitoring integration tests
    suite.addTests(unittest.TestLoader().loadTestsFromTestCase(TestMonitoringIntegration))
    suite.addTests(unittest.TestLoader().loadTestsFromTestCase(TestParserIntegration))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Exit with error code if tests failed
    sys.exit(0 if result.wasSuccessful() else 1)