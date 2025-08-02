"""
Custom log handlers for specialized logging needs

Provides handlers for JSON file output, metrics collection,
error aggregation, and performance monitoring.
"""

import os
import json
import logging
import threading
import queue
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler
from collections import defaultdict, deque
import gzip
import shutil


class JSONFileHandler(RotatingFileHandler):
    """Rotating file handler that ensures valid JSON output"""
    
    def __init__(self, filename: str, mode: str = 'a', 
                 maxBytes: int = 0, backupCount: int = 0,
                 encoding: Optional[str] = 'utf-8',
                 compress_on_rotate: bool = True):
        self.compress_on_rotate = compress_on_rotate
        super().__init__(filename, mode, maxBytes, backupCount, encoding)
    
    def doRollover(self):
        """Override to compress old logs on rotation"""
        # Close the current file
        if self.stream:
            self.stream.close()
            self.stream = None
        
        # Rotate files
        if self.backupCount > 0:
            for i in range(self.backupCount - 1, 0, -1):
                sfn = self.rotation_filename(f"{self.baseFilename}.{i}")
                dfn = self.rotation_filename(f"{self.baseFilename}.{i + 1}")
                
                if os.path.exists(sfn):
                    if os.path.exists(dfn):
                        os.remove(dfn)
                    os.rename(sfn, dfn)
                    
                    # Compress if enabled
                    if self.compress_on_rotate and i == self.backupCount - 1:
                        self._compress_file(dfn)
            
            dfn = self.rotation_filename(f"{self.baseFilename}.1")
            if os.path.exists(dfn):
                os.remove(dfn)
            
            self.rotate(self.baseFilename, dfn)
            
            # Compress the rotated file
            if self.compress_on_rotate:
                self._compress_file(dfn)
        
        # Open new file
        if not self.delay:
            self.stream = self._open()
    
    def _compress_file(self, filepath: str):
        """Compress a log file using gzip"""
        try:
            with open(filepath, 'rb') as f_in:
                with gzip.open(f'{filepath}.gz', 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
            os.remove(filepath)
        except Exception as e:
            # Log compression errors but don't fail
            print(f"Failed to compress log file {filepath}: {e}")


class MetricsHandler(logging.Handler):
    """Handler that collects and aggregates metrics"""
    
    def __init__(self, flush_interval: int = 60, 
                 metrics_file: Optional[str] = None):
        super().__init__()
        self.flush_interval = flush_interval
        self.metrics_file = metrics_file
        self.metrics_lock = threading.Lock()
        self.metrics_buffer = defaultdict(lambda: {
            'count': 0,
            'sum': 0.0,
            'min': float('inf'),
            'max': float('-inf'),
            'values': deque(maxlen=1000)  # Keep last 1000 values
        })
        
        # Start flush thread with shutdown support
        self._shutdown_event = threading.Event()
        self.flush_thread = threading.Thread(target=self._flush_loop, daemon=True)
        self.flush_thread.start()
    
    def emit(self, record: logging.LogRecord):
        """Process metrics records"""
        # Skip if marked to prevent recursion
        if hasattr(record, '_skip_metrics') and record._skip_metrics:
            return
            
        if hasattr(record, 'metrics'):
            with self.metrics_lock:
                metrics = record.metrics
                metric_name = metrics.get('name', 'unknown')
                value = metrics.get('value', 0)
                
                # Update aggregates
                stats = self.metrics_buffer[metric_name]
                stats['count'] += 1
                stats['sum'] += value
                stats['min'] = min(stats['min'], value)
                stats['max'] = max(stats['max'], value)
                stats['values'].append((time.time(), value))
                
                # Add any additional metadata
                if 'tags' in metrics:
                    if 'tags' not in stats:
                        stats['tags'] = set()
                    stats['tags'].update(metrics['tags'])
    
    def _flush_loop(self):
        """Background thread to periodically flush metrics"""
        while not self._shutdown_event.is_set():
            self._shutdown_event.wait(self.flush_interval)
            if not self._shutdown_event.is_set():
                self.flush()
    
    def flush(self):
        """Flush aggregated metrics"""
        with self.metrics_lock:
            if not self.metrics_buffer:
                return
            
            # Calculate statistics
            metrics_data = {
                'timestamp': datetime.utcnow().isoformat(),
                'interval_seconds': self.flush_interval,
                'metrics': {}
            }
            
            for name, stats in self.metrics_buffer.items():
                if stats['count'] > 0:
                    avg = stats['sum'] / stats['count']
                    
                    # Calculate percentiles from recent values
                    recent_values = [v[1] for v in stats['values']]
                    recent_values.sort()
                    
                    percentiles = {}
                    if recent_values:
                        percentiles = {
                            'p50': self._percentile(recent_values, 50),
                            'p90': self._percentile(recent_values, 90),
                            'p95': self._percentile(recent_values, 95),
                            'p99': self._percentile(recent_values, 99)
                        }
                    
                    metrics_data['metrics'][name] = {
                        'count': stats['count'],
                        'sum': stats['sum'],
                        'avg': avg,
                        'min': stats['min'],
                        'max': stats['max'],
                        **percentiles
                    }
                    
                    if 'tags' in stats:
                        metrics_data['metrics'][name]['tags'] = list(stats['tags'])
            
            # Write to file if configured
            if self.metrics_file:
                try:
                    with open(self.metrics_file, 'a') as f:
                        f.write(json.dumps(metrics_data) + '\n')
                except Exception as e:
                    print(f"Failed to write metrics: {e}")
            
            # Clear buffer
            self.metrics_buffer.clear()
    
    def _percentile(self, sorted_values: List[float], percentile: float) -> float:
        """Calculate percentile from sorted values"""
        if not sorted_values:
            return 0.0
        
        index = int(len(sorted_values) * (percentile / 100))
        index = min(index, len(sorted_values) - 1)
        return sorted_values[index]
    
    def close(self):
        """Clean shutdown of metrics handler"""
        self._shutdown_event.set()
        self.flush()  # Final flush
        super().close()


class ErrorAggregationHandler(logging.Handler):
    """Handler that aggregates similar errors"""
    
    def __init__(self, aggregation_window: int = 300,  # 5 minutes
                 alert_threshold: int = 10):
        super().__init__()
        self.aggregation_window = aggregation_window
        self.alert_threshold = alert_threshold
        self.error_buckets = defaultdict(lambda: {
            'count': 0,
            'first_seen': None,
            'last_seen': None,
            'examples': deque(maxlen=5)
        })
        self.lock = threading.Lock()
        
        # Start cleanup thread with shutdown support  
        self._shutdown_event = threading.Event()
        self.cleanup_thread = threading.Thread(target=self._cleanup_loop, daemon=True)
        self.cleanup_thread.start()
    
    def emit(self, record: logging.LogRecord):
        """Process error records"""
        if record.levelno >= logging.ERROR:
            with self.lock:
                # Create error signature
                signature = self._create_signature(record)
                
                # Update bucket
                bucket = self.error_buckets[signature]
                bucket['count'] += 1
                bucket['last_seen'] = time.time()
                
                if bucket['first_seen'] is None:
                    bucket['first_seen'] = time.time()
                
                # Store example
                example = {
                    'timestamp': datetime.fromtimestamp(record.created).isoformat(),
                    'message': record.getMessage(),
                    'module': record.module,
                    'function': record.funcName,
                    'line': record.lineno
                }
                
                if record.exc_info:
                    example['exception'] = {
                        'type': record.exc_info[0].__name__,
                        'message': str(record.exc_info[1])
                    }
                
                bucket['examples'].append(example)
                
                # Check if alert threshold reached
                if bucket['count'] == self.alert_threshold:
                    self._trigger_alert(signature, bucket)
    
    def _create_signature(self, record: logging.LogRecord) -> str:
        """Create a signature for error deduplication"""
        parts = [record.name, record.module, record.funcName]
        
        if record.exc_info:
            parts.append(record.exc_info[0].__name__)
        
        # Add key parts of the message (excluding variable parts)
        message = record.getMessage()
        # Remove numbers, IDs, URLs, etc.
        import re
        cleaned_message = re.sub(r'\b\d+\b', 'N', message)
        cleaned_message = re.sub(r'https?://[^\s]+', 'URL', cleaned_message)
        cleaned_message = re.sub(r'[a-f0-9]{8,}', 'ID', cleaned_message)
        
        parts.append(cleaned_message[:100])
        
        return '|'.join(parts)
    
    def _trigger_alert(self, signature: str, bucket: Dict[str, Any]):
        """Trigger alert for high error rate"""
        alert_data = {
            'alert_type': 'high_error_rate',
            'signature': signature,
            'error_count': bucket['count'],
            'time_window': time.time() - bucket['first_seen'],
            'examples': list(bucket['examples'])
        }
        
        # Log the alert
        logger = logging.getLogger('alerts')
        logger.critical(f"High error rate alert: {json.dumps(alert_data)}")
    
    def _cleanup_loop(self):
        """Remove old error buckets"""
        while not self._shutdown_event.is_set():
            self._shutdown_event.wait(60)  # Check every minute
            
            if not self._shutdown_event.is_set():
                with self.lock:
                    current_time = time.time()
                    expired_signatures = []
                    
                    for signature, bucket in self.error_buckets.items():
                        if current_time - bucket['last_seen'] > self.aggregation_window:
                            expired_signatures.append(signature)
                    
                    for signature in expired_signatures:
                        del self.error_buckets[signature]
    
    def close(self):
        """Clean shutdown of error aggregation handler"""
        self._shutdown_event.set()
        super().close()


class CostTrackingHandler(logging.Handler):
    """Handler that tracks API costs"""
    
    def __init__(self, cost_file: str, alert_threshold: float = 10.0):
        super().__init__()
        self.cost_file = cost_file
        self.alert_threshold = alert_threshold
        self.daily_costs = defaultdict(float)
        self.lock = threading.Lock()
    
    def emit(self, record: logging.LogRecord):
        """Process cost records"""
        if hasattr(record, 'api_cost'):
            with self.lock:
                today = datetime.utcnow().date().isoformat()
                cost = record.api_cost
                
                self.daily_costs[today] += cost
                
                # Log cost entry
                cost_entry = {
                    'timestamp': datetime.utcnow().isoformat(),
                    'api': getattr(record, 'api_name', 'unknown'),
                    'operation': getattr(record, 'operation', 'unknown'),
                    'cost': cost,
                    'daily_total': self.daily_costs[today]
                }
                
                # Write to cost file
                try:
                    with open(self.cost_file, 'a') as f:
                        f.write(json.dumps(cost_entry) + '\n')
                except Exception as e:
                    print(f"Failed to write cost data: {e}")
                
                # Check if alert needed
                if self.daily_costs[today] >= self.alert_threshold:
                    self._trigger_cost_alert(today, self.daily_costs[today])
    
    def _trigger_cost_alert(self, date: str, total_cost: float):
        """Trigger cost threshold alert"""
        alert_data = {
            'alert_type': 'cost_threshold_exceeded',
            'date': date,
            'total_cost': total_cost,
            'threshold': self.alert_threshold
        }
        
        logger = logging.getLogger('alerts')
        logger.warning(f"Daily cost threshold exceeded: {json.dumps(alert_data)}")


class BufferedHandler(logging.Handler):
    """Handler that buffers logs before writing with deadlock protection"""
    
    def __init__(self, target_handler: logging.Handler, 
                 buffer_size: int = 1000,
                 flush_interval: int = 5):
        super().__init__()
        self.target_handler = target_handler
        self.buffer_size = buffer_size
        self.flush_interval = flush_interval
        self.buffer = queue.Queue(maxsize=buffer_size)
        self._flushing = threading.Lock()
        self._shutdown = threading.Event()
        
        # Start flush thread
        self.flush_thread = threading.Thread(target=self._flush_loop, daemon=True)
        self.flush_thread.start()
    
    def emit(self, record: logging.LogRecord):
        """Add record to buffer with timeout protection"""
        try:
            # Try to add to buffer with timeout to prevent deadlock
            self.buffer.put(record, timeout=0.1)
        except queue.Full:
            # If buffer is full, try to flush if not already flushing
            if self._flushing.acquire(blocking=False):
                try:
                    self._do_flush()
                finally:
                    self._flushing.release()
                # Try one more time after flush
                try:
                    self.buffer.put(record, timeout=0.1)
                except queue.Full:
                    # Drop the log if still can't add - prevent deadlock
                    pass
    
    def flush(self):
        """Flush buffer to target handler with lock protection"""
        if self._flushing.acquire(blocking=False):
            try:
                self._do_flush()
            finally:
                self._flushing.release()
    
    def _do_flush(self):
        """Internal flush implementation"""
        records = []
        
        # Drain queue with limit to prevent infinite loop
        max_drain = self.buffer_size * 2
        count = 0
        
        while not self.buffer.empty() and count < max_drain:
            try:
                records.append(self.buffer.get_nowait())
                count += 1
            except queue.Empty:
                break
        
        # Write all records
        for record in records:
            try:
                self.target_handler.emit(record)
            except Exception:
                # Prevent exceptions from breaking the flush
                pass
        
        # Flush target handler
        if hasattr(self.target_handler, 'flush'):
            try:
                self.target_handler.flush()
            except Exception:
                pass
    
    def _flush_loop(self):
        """Periodic flush thread with shutdown support"""
        while not self._shutdown.is_set():
            self._shutdown.wait(self.flush_interval)
            if not self._shutdown.is_set():
                self.flush()
    
    def close(self):
        """Clean shutdown of the handler"""
        self._shutdown.set()
        self.flush()
        super().close()