"""
Metrics collection and performance monitoring

Provides utilities for collecting performance metrics, timing operations,
and tracking resource usage throughout the application.
"""

import time
import psutil
import threading
from contextlib import contextmanager
from typing import Dict, Any, Optional, Callable, List
from datetime import datetime
from collections import defaultdict, deque
import functools
import logging


class MetricsCollector:
    """Centralized metrics collection"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger('metrics')
        self.metrics = defaultdict(lambda: {
            'count': 0,
            'total': 0.0,
            'min': float('inf'),
            'max': float('-inf'),
            'recent': deque(maxlen=100)  # Reduced from 1000 for performance
        })
        self.lock = threading.Lock()
        
        # System resource monitoring
        self.process = psutil.Process()
        self.start_time = time.time()
        
        # Thread-local storage to prevent recursive logging
        self._thread_local = threading.local()
        
        # System metrics caching for performance
        self._system_metrics_cache = {}
        self._system_metrics_cache_time = 0
        self._system_metrics_cache_ttl = 5.0  # Cache for 5 seconds
    
    def record(self, metric_name: str, value: float, 
               tags: Optional[Dict[str, str]] = None):
        """
        Record a metric value
        
        Args:
            metric_name: Name of the metric
            value: Numeric value to record
            tags: Optional tags for categorization
        """
        try:
            with self.lock:
                stats = self.metrics[metric_name]
                stats['count'] += 1
                stats['total'] += value
                stats['min'] = min(stats['min'], value)
                stats['max'] = max(stats['max'], value)
                stats['recent'].append({
                    'value': value,
                    'timestamp': time.time(),
                    'tags': tags or {}
                })
            
            # Log metric with recursion protection
            if not self._is_in_metrics_logging():
                with self._metrics_logging_context():
                    self.logger.info(
                        f"Metric recorded: {metric_name}",
                        extra={
                            'metrics': {
                                'name': metric_name,
                                'value': value,
                                'tags': tags or {}
                            },
                            '_skip_metrics': True
                        }
                    )
        except Exception as e:
            # Silently fail to prevent metrics collection from breaking the application
            if self.logger:
                self.logger.error(f"Failed to record metric {metric_name}: {e}", 
                                  extra={'_skip_metrics': True})
    
    @contextmanager
    def timer(self, operation_name: str, tags: Optional[Dict[str, str]] = None):
        """
        Context manager for timing operations
        
        Args:
            operation_name: Name of the operation being timed
            tags: Optional tags for categorization
        """
        start_time = time.time()
        
        try:
            yield
        finally:
            duration = time.time() - start_time
            self.record(f"{operation_name}_duration", duration, tags)
    
    def time_function(self, metric_name: Optional[str] = None):
        """
        Decorator for timing function execution
        
        Args:
            metric_name: Optional metric name (defaults to function name)
        """
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                name = metric_name or f"{func.__module__}.{func.__name__}"
                
                with self.timer(name):
                    return func(*args, **kwargs)
            
            return wrapper
        return decorator
    
    def increment(self, counter_name: str, value: int = 1,
                  tags: Optional[Dict[str, str]] = None):
        """
        Increment a counter metric
        
        Args:
            counter_name: Name of the counter
            value: Amount to increment by
            tags: Optional tags
        """
        self.record(counter_name, value, tags)
    
    def gauge(self, gauge_name: str, value: float,
              tags: Optional[Dict[str, str]] = None):
        """
        Set a gauge metric (current value)
        
        Args:
            gauge_name: Name of the gauge
            value: Current value
            tags: Optional tags
        """
        try:
            with self.lock:
                # For gauges, we only keep the latest value
                self.metrics[gauge_name] = {
                    'count': 1,
                    'total': value,
                    'min': value,
                    'max': value,
                    'recent': deque([{
                        'value': value,
                        'timestamp': time.time(),
                        'tags': tags or {}
                    }], maxlen=1)
                }
            
            if not self._is_in_metrics_logging():
                with self._metrics_logging_context():
                    self.logger.info(
                        f"Gauge set: {gauge_name}",
                        extra={
                            'metrics': {
                                'name': gauge_name,
                                'value': value,
                                'type': 'gauge',
                                'tags': tags or {}
                            },
                            '_skip_metrics': True
                        }
                    )
        except Exception as e:
            if self.logger:
                self.logger.error(f"Failed to set gauge {gauge_name}: {e}", 
                                  extra={'_skip_metrics': True})
    
    def get_stats(self, metric_name: str) -> Dict[str, Any]:
        """Get statistics for a metric"""
        with self.lock:
            stats = self.metrics.get(metric_name)
            if not stats or stats['count'] == 0:
                return {}
            
            return {
                'count': stats['count'],
                'total': stats['total'],
                'average': stats['total'] / stats['count'],
                'min': stats['min'],
                'max': stats['max'],
                'recent_values': list(stats['recent'])
            }
    
    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get all collected statistics"""
        with self.lock:
            all_stats = {}
            for name, stats in self.metrics.items():
                if stats['count'] > 0:
                    all_stats[name] = {
                        'count': stats['count'],
                        'total': stats['total'],
                        'average': stats['total'] / stats['count'],
                        'min': stats['min'],
                        'max': stats['max']
                    }
            return all_stats
    
    def collect_system_metrics(self):
        """Collect current system resource metrics with caching for performance"""
        # Check cache first
        current_time = time.time()
        if (self._system_metrics_cache and 
            current_time - self._system_metrics_cache_time < self._system_metrics_cache_ttl):
            # Return cached metrics
            for metric_name, value in self._system_metrics_cache.items():
                self.gauge(metric_name, value)
            return
        
        # Collect fresh metrics
        new_cache = {}
        try:
            # CPU usage
            try:
                cpu_percent = self.process.cpu_percent(interval=0.1)
                self.gauge('system.cpu_percent', cpu_percent)
                new_cache['system.cpu_percent'] = cpu_percent
            except Exception as e:
                self.logger.debug(f"Failed to collect CPU metrics: {e}", extra={'_skip_metrics': True})
            
            # Memory usage
            try:
                memory_info = self.process.memory_info()
                self.gauge('system.memory_rss_mb', memory_info.rss / 1024 / 1024)
                self.gauge('system.memory_vms_mb', memory_info.vms / 1024 / 1024)
            except Exception as e:
                self.logger.debug(f"Failed to collect memory info: {e}", extra={'_skip_metrics': True})
            
            # Memory percentage
            try:
                memory_percent = self.process.memory_percent()
                self.gauge('system.memory_percent', memory_percent)
            except Exception as e:
                self.logger.debug(f"Failed to collect memory percentage: {e}", extra={'_skip_metrics': True})
            
            # Open files/connections - these often fail due to permissions
            try:
                open_files = len(self.process.open_files())
                self.gauge('system.open_files', open_files)
            except Exception:
                # Expected to fail on some systems
                pass
            
            try:
                connections = len(self.process.connections())
                self.gauge('system.connections', connections)
            except Exception:
                # Expected to fail on some systems
                pass
            
            # Thread count
            try:
                thread_count = self.process.num_threads()
                self.gauge('system.threads', thread_count)
            except Exception as e:
                self.logger.debug(f"Failed to collect thread count: {e}", extra={'_skip_metrics': True})
            
            # Process uptime
            try:
                uptime = time.time() - self.start_time
                self.gauge('system.uptime_seconds', uptime)
            except Exception as e:
                self.logger.debug(f"Failed to calculate uptime: {e}", extra={'_skip_metrics': True})
            
            # Update cache with collected metrics
            self._system_metrics_cache = new_cache
            self._system_metrics_cache_time = current_time
            
        except Exception as e:
            self.logger.error(f"Failed to collect system metrics: {e}", extra={'_skip_metrics': True})
    
    def track_api_call(self, api_name: str, endpoint: str,
                       duration: float, success: bool,
                       cost: Optional[float] = None,
                       response_size: Optional[int] = None):
        """
        Track API call metrics
        
        Args:
            api_name: Name of the API (e.g., 'firecrawl', 'openai')
            endpoint: API endpoint called
            duration: Call duration in seconds
            success: Whether the call succeeded
            cost: Optional cost of the API call
            response_size: Optional response size in bytes
        """
        tags = {
            'api': api_name,
            'endpoint': endpoint,
            'success': str(success)
        }
        
        # Record duration
        self.record(f"api.{api_name}.duration", duration, tags)
        
        # Record success/failure
        self.increment(f"api.{api_name}.calls", tags=tags)
        if success:
            self.increment(f"api.{api_name}.success", tags=tags)
        else:
            self.increment(f"api.{api_name}.errors", tags=tags)
        
        # Record cost if provided
        if cost is not None:
            self.record(f"api.{api_name}.cost", cost, tags)
            
            # Log cost info with recursion protection
            if not self._is_in_metrics_logging():
                with self._metrics_logging_context():
                    self.logger.info(
                        f"API cost tracked: {api_name}",
                        extra={
                            'api_cost': cost,
                            'api_name': api_name,
                            'endpoint': endpoint,
                            '_skip_metrics': True  # Flag to skip metrics collection for this log
                        }
                    )
        
        # Record response size if provided
        if response_size is not None:
            self.record(f"api.{api_name}.response_size", response_size, tags)
    
    def track_validation(self, source_id: str, validation_type: str,
                        success: bool, duration: float,
                        details: Optional[Dict[str, Any]] = None):
        """
        Track content validation metrics
        
        Args:
            source_id: ID of the news source
            validation_type: Type of validation performed
            success: Whether validation passed
            duration: Validation duration in seconds
            details: Optional validation details
        """
        tags = {
            'source': source_id,
            'type': validation_type,
            'success': str(success)
        }
        
        # Record metrics
        self.record(f"validation.{validation_type}.duration", duration, tags)
        self.increment(f"validation.{validation_type}.total", tags=tags)
        
        if success:
            self.increment(f"validation.{validation_type}.passed", tags=tags)
        else:
            self.increment(f"validation.{validation_type}.failed", tags=tags)
        
        # Log validation result
        self.logger.info(
            f"Validation completed: {validation_type}",
            extra={
                'validation_result': {
                    'source_id': source_id,
                    'type': validation_type,
                    'success': success,
                    'duration': duration,
                    'details': details or {}
                }
            }
        )
    
    def track_database_operation(self, operation: str, table: str,
                                duration: float, rows_affected: int = 0,
                                success: bool = True):
        """
        Track database operation metrics
        
        Args:
            operation: Type of operation (select, insert, update, delete)
            table: Table name
            duration: Operation duration in seconds
            rows_affected: Number of rows affected
            success: Whether operation succeeded
        """
        tags = {
            'operation': operation,
            'table': table,
            'success': str(success)
        }
        
        # Record metrics
        self.record(f"db.{operation}.duration", duration, tags)
        self.increment(f"db.{operation}.count", tags=tags)
        
        if rows_affected > 0:
            self.record(f"db.{operation}.rows", rows_affected, tags)
        
        if not success:
            self.increment(f"db.{operation}.errors", tags=tags)
    
    def track_source_processing(self, source_id: str, articles_found: int,
                               articles_saved: int, duration: float,
                               errors: int = 0):
        """
        Track source processing metrics
        
        Args:
            source_id: ID of the news source
            articles_found: Number of articles found
            articles_saved: Number of articles saved
            duration: Processing duration in seconds
            errors: Number of errors encountered
        """
        tags = {'source': source_id}
        
        # Record metrics
        self.record(f"source.processing.duration", duration, tags)
        self.record(f"source.articles.found", articles_found, tags)
        self.record(f"source.articles.saved", articles_saved, tags)
        
        if errors > 0:
            self.record(f"source.errors", errors, tags)
        
        # Calculate save rate
        if articles_found > 0:
            save_rate = (articles_saved / articles_found) * 100
            self.record(f"source.save_rate", save_rate, tags)
    
    def create_summary_report(self) -> Dict[str, Any]:
        """Create a summary report of all metrics"""
        stats = self.get_all_stats()
        
        # Collect current system metrics
        self.collect_system_metrics()
        
        # Build summary
        summary = {
            'timestamp': datetime.utcnow().isoformat(),
            'uptime_seconds': time.time() - self.start_time,
            'metrics': stats,
            'system': {
                'cpu_percent': stats.get('system.cpu_percent', {}).get('average', 0),
                'memory_mb': stats.get('system.memory_rss_mb', {}).get('average', 0),
                'threads': stats.get('system.threads', {}).get('average', 0)
            },
            'api': self._summarize_api_metrics(stats),
            'validation': self._summarize_validation_metrics(stats),
            'database': self._summarize_db_metrics(stats),
            'sources': self._summarize_source_metrics(stats)
        }
        
        return summary
    
    def _summarize_api_metrics(self, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Summarize API metrics"""
        api_summary = {}
        
        # Extract API metrics
        for metric_name, metric_stats in stats.items():
            if metric_name.startswith('api.'):
                parts = metric_name.split('.')
                if len(parts) >= 3:
                    api_name = parts[1]
                    metric_type = parts[2]
                    
                    if api_name not in api_summary:
                        api_summary[api_name] = {}
                    
                    api_summary[api_name][metric_type] = metric_stats
        
        return api_summary
    
    def _summarize_validation_metrics(self, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Summarize validation metrics"""
        validation_summary = {}
        
        for metric_name, metric_stats in stats.items():
            if metric_name.startswith('validation.'):
                parts = metric_name.split('.')
                if len(parts) >= 3:
                    validation_type = parts[1]
                    metric_type = parts[2]
                    
                    if validation_type not in validation_summary:
                        validation_summary[validation_type] = {}
                    
                    validation_summary[validation_type][metric_type] = metric_stats
        
        return validation_summary
    
    def _summarize_db_metrics(self, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Summarize database metrics"""
        db_summary = {}
        
        for metric_name, metric_stats in stats.items():
            if metric_name.startswith('db.'):
                parts = metric_name.split('.')
                if len(parts) >= 3:
                    operation = parts[1]
                    metric_type = parts[2]
                    
                    if operation not in db_summary:
                        db_summary[operation] = {}
                    
                    db_summary[operation][metric_type] = metric_stats
        
        return db_summary
    
    def _summarize_source_metrics(self, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Summarize source processing metrics"""
        source_summary = {
            'total_processed': 0,
            'total_articles_found': 0,
            'total_articles_saved': 0,
            'average_duration': 0,
            'total_errors': 0
        }
        
        # Aggregate source metrics
        for metric_name, metric_stats in stats.items():
            if metric_name == 'source.processing.duration':
                source_summary['total_processed'] = metric_stats['count']
                source_summary['average_duration'] = metric_stats['average']
            elif metric_name == 'source.articles.found':
                source_summary['total_articles_found'] = metric_stats['total']
            elif metric_name == 'source.articles.saved':
                source_summary['total_articles_saved'] = metric_stats['total']
            elif metric_name == 'source.errors':
                source_summary['total_errors'] = metric_stats['total']
        
        return source_summary
    
    def _is_in_metrics_logging(self) -> bool:
        """Check if we're currently in metrics logging to prevent recursion"""
        return getattr(self._thread_local, 'in_metrics_logging', False)
    
    @contextmanager
    def _metrics_logging_context(self):
        """Context manager to track metrics logging state"""
        old_value = getattr(self._thread_local, 'in_metrics_logging', False)
        self._thread_local.in_metrics_logging = True
        try:
            yield
        finally:
            self._thread_local.in_metrics_logging = old_value