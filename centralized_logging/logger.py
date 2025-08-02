"""
Centralized logger implementation

Main logger class that integrates all logging components and provides
a unified interface for the application.
"""

import logging
import os
from typing import Dict, Any, Optional, List, Union
from datetime import datetime
import traceback
import inspect

from .config import LogConfig, LogLevel
from .context import LogContext
from .formatters import (
    JSONFormatter, ConsoleFormatter, MetricsFormatter,
    APIFormatter, ValidationFormatter
)
from .handlers import (
    JSONFileHandler, MetricsHandler, ErrorAggregationHandler,
    CostTrackingHandler, BufferedHandler
)
from .metrics import MetricsCollector


class CentralizedLogger:
    """
    Centralized logging system with structured logging, metrics, and context management
    """
    _instances = {}  # Global registry of logger instances
    _cleanup_registered = False
    
    def __new__(cls, config: Optional[LogConfig] = None, name: str = "ai_news_parser"):
        """
        Create or return existing logger instance (singleton pattern)
        """
        # Return existing instance if available
        if name in cls._instances:
            return cls._instances[name]
        
        # Create new instance
        instance = super().__new__(cls)
        cls._instances[name] = instance
        return instance
    
    def __init__(self, config: Optional[LogConfig] = None, name: str = "ai_news_parser"):
        """
        Initialize centralized logger
        
        Args:
            config: Logging configuration
            name: Logger name
        """
        # Skip initialization if already initialized
        if hasattr(self, '_initialized') and self._initialized:
            return
            
        self.config = config or LogConfig()
        self.name = name
        self.logger = logging.getLogger(name)
        self.metrics = MetricsCollector(self.logger)
        self._handlers = []  # Track handlers for cleanup
        self._initialized = True
        
        # Initialize handlers
        self._setup_handlers()
        
        # Register cleanup on first instance
        if not self._cleanup_registered:
            import atexit
            atexit.register(self._cleanup_all_loggers)
            self._cleanup_registered = True
        
        # Track logger creation
        self.info(f"Centralized logger initialized: {name}")
    
    def _setup_handlers(self):
        """Set up all logging handlers based on configuration"""
        # Clear existing handlers
        self.logger.handlers = []
        self.logger.setLevel(logging.DEBUG)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(self.config.console_level.value)
        console_handler.setFormatter(
            ConsoleFormatter(
                config=self.config,
                use_colors=True,
                show_context=True
            )
        )
        self.logger.addHandler(console_handler)
        
        # Main JSON file handler
        if self.config.enable_json_logs:
            main_handler = JSONFileHandler(
                filename=self.config.get_log_path('main'),
                maxBytes=self.config.max_bytes,
                backupCount=self.config.backup_count,
                compress_on_rotate=True
            )
            main_handler.setLevel(self.config.file_level.value)
            main_handler.setFormatter(
                JSONFormatter(
                    config=self.config,
                    pretty_print=self.config.pretty_print_json
                )
            )
            
            # Add buffering for better performance (restored with safety checks)
            if self.config.enable_buffering and not os.environ.get('DISABLE_LOG_BUFFERING'):
                try:
                    buffered_handler = BufferedHandler(
                        target_handler=main_handler,
                        buffer_size=1000,
                        flush_interval=5
                    )
                    self.logger.addHandler(buffered_handler)
                    self._handlers.append(buffered_handler)  # Track for cleanup
                    self.logger.debug("BufferedHandler enabled for better performance")
                except Exception as e:
                    # Fallback to direct handler if buffering fails
                    self.logger.addHandler(main_handler)
                    self.logger.warning(f"Failed to enable BufferedHandler: {e}")
            else:
                # Add main handler directly (without buffering)
                self.logger.addHandler(main_handler)
        
        # Specialized handlers
        self._setup_specialized_handlers()
        
        # Metrics handler
        if self.config.enable_metrics:
            metrics_handler = MetricsHandler(
                flush_interval=self.config.metrics_flush_interval,
                metrics_file=self.config.get_log_path('metrics')
            )
            metrics_handler.setLevel(self.config.metrics_level.value)
            self.logger.addHandler(metrics_handler)
            self._handlers.append(metrics_handler)  # Track for cleanup
        
        # Error aggregation handler
        error_handler = ErrorAggregationHandler(
            aggregation_window=300,
            alert_threshold=10
        )
        error_handler.setLevel(logging.ERROR)
        self.logger.addHandler(error_handler)
        self._handlers.append(error_handler)  # Track for cleanup
        
        # Cost tracking handler
        if self.config.track_api_costs:
            cost_handler = CostTrackingHandler(
                cost_file=self.config.get_log_path('costs'),
                alert_threshold=self.config.cost_alert_threshold
            )
            cost_handler.setLevel(logging.INFO)
            self.logger.addHandler(cost_handler)
            self._handlers.append(cost_handler)  # Track for cleanup
    
    def _setup_specialized_handlers(self):
        """Set up specialized log handlers for different components"""
        specialized_loggers = {}
        
        for log_type, log_config in self.config.specialized_logs.items():
            # Create specialized logger
            specialized_logger = logging.getLogger(f"{self.name}.{log_type}")
            specialized_logger.setLevel(log_config['level'].value)
            specialized_logger.propagate = False
            
            # Create handler
            handler = JSONFileHandler(
                filename=os.path.join(self.config.base_log_dir, log_config['filename']),
                maxBytes=log_config['max_bytes'],
                backupCount=self.config.backup_count,
                compress_on_rotate=True
            )
            handler.setLevel(log_config['level'].value)
            
            # Set appropriate formatter
            if log_type == 'api':
                formatter = APIFormatter(self.config)
            elif log_type == 'validation':
                formatter = ValidationFormatter(self.config)
            elif log_type == 'metrics':
                formatter = MetricsFormatter(self.config)
            else:
                formatter = JSONFormatter(self.config)
            
            handler.setFormatter(formatter)
            specialized_logger.addHandler(handler)
            
            # Store reference
            specialized_loggers[log_type] = specialized_logger
            
            # Create convenience method - fix lambda variable capture
            setattr(self, f"log_{log_type}", 
                    lambda msg, log_type=log_type, **kwargs: self._log_to_specialized(log_type, msg, **kwargs))
        
        self.specialized_loggers = specialized_loggers
    
    def _log_to_specialized(self, log_type: str, message: str, 
                           level: Union[int, str] = logging.INFO, **kwargs):
        """Log to a specialized logger"""
        if log_type in self.specialized_loggers:
            logger = self.specialized_loggers[log_type]
            
            if isinstance(level, str):
                level = getattr(logging, level.upper(), logging.INFO)
            
            logger.log(level, message, extra=kwargs)
    
    def _add_context(self, extra: Dict[str, Any]) -> Dict[str, Any]:
        """Add context information to log extra data"""
        
        # Get current context (now using contextvars, async-safe)
        context = LogContext.get_context()
        
        # Add caller information
        frame = inspect.currentframe()
        if frame and frame.f_back and frame.f_back.f_back:
            caller_frame = frame.f_back.f_back
            extra['caller'] = {
                'file': os.path.basename(caller_frame.f_code.co_filename),
                'function': caller_frame.f_code.co_name,
                'line': caller_frame.f_lineno
            }
        
        # Merge context
        if context:
            extra['context'] = context
        
        return extra
    
    def debug(self, message: str, **kwargs):
        """Log debug message with context"""
        extra = self._add_context(kwargs)
        self.logger.debug(message, extra=extra)
    
    def info(self, message: str, **kwargs):
        """Log info message with context"""
        extra = self._add_context(kwargs)
        self.logger.info(message, extra=extra)
    
    def warning(self, message: str, **kwargs):
        """Log warning message with context"""
        extra = self._add_context(kwargs)
        self.logger.warning(message, extra=extra)
    
    def error(self, message: str, exc_info: Optional[Exception] = None, **kwargs):
        """
        Log error message with context and optional exception
        
        Args:
            message: Error message
            exc_info: Exception object or True to capture current exception
            **kwargs: Additional context
        """
        extra = self._add_context(kwargs)
        
        # Add error context if exception provided
        if exc_info and isinstance(exc_info, Exception):
            LogContext.add_error_context(exc_info)
            extra['exception_details'] = {
                'type': type(exc_info).__name__,
                'message': str(exc_info),
                'args': exc_info.args
            }
        
        self.logger.error(message, exc_info=exc_info, extra=extra)
    
    def critical(self, message: str, exc_info: Optional[Exception] = None, **kwargs):
        """Log critical message with context"""
        extra = self._add_context(kwargs)
        self.logger.critical(message, exc_info=exc_info, extra=extra)
    
    def log_operation_start(self, operation: str, **context):
        """Log the start of an operation"""
        with LogContext.operation(operation, **context):
            self.info(f"Starting operation: {operation}", operation_type='start')
    
    def log_operation_complete(self, operation: str, duration: float, 
                              success: bool = True, **context):
        """Log operation completion"""
        level = logging.INFO if success else logging.ERROR
        status = 'completed' if success else 'failed'
        
        self.logger.log(
            level,
            f"Operation {status}: {operation}",
            extra=self._add_context({
                'operation': operation,
                'duration': duration,
                'success': success,
                'operation_type': 'complete',
                **context
            })
        )
        
        # Track metrics
        self.metrics.record(f"operation.{operation}.duration", duration)
        if success:
            self.metrics.increment(f"operation.{operation}.success")
        else:
            self.metrics.increment(f"operation.{operation}.failure")
    
    def log_api_request(self, api_name: str, endpoint: str, 
                       method: str = 'GET', **kwargs):
        """Log API request"""
        self._log_to_specialized(
            'api',
            f"API request: {method} {endpoint}",
            level=logging.INFO,
            api_name=api_name,
            endpoint=endpoint,
            method=method,
            **kwargs
        )
    
    def log_api_response(self, api_name: str, endpoint: str,
                        status_code: int, duration: float,
                        cost: Optional[float] = None, **kwargs):
        """Log API response"""
        success = 200 <= status_code < 300
        level = logging.INFO if success else logging.ERROR
        
        self._log_to_specialized(
            'api',
            f"API response: {status_code} from {endpoint}",
            level=level,
            api_name=api_name,
            endpoint=endpoint,
            status_code=status_code,
            response_time=duration,
            cost=cost,
            **kwargs
        )
        
        # Track metrics
        self.metrics.track_api_call(
            api_name=api_name,
            endpoint=endpoint,
            duration=duration,
            success=success,
            cost=cost
        )
        
        # Track cost if provided
        if cost is not None:
            # Use a separate thread-safe approach to avoid deadlock
            cost_extra = self._add_context({'api_cost': cost, 'api_name': api_name})
            self.logger.info(
                f"API cost incurred: ${cost:.4f}",
                extra=cost_extra
            )
    
    def log_validation(self, source_id: str, validation_type: str,
                      passed: bool, details: Dict[str, Any], duration: float):
        """Log validation results"""
        level = logging.INFO if passed else logging.WARNING
        
        self._log_to_specialized(
            'validation',
            f"Validation {validation_type}: {'passed' if passed else 'failed'}",
            level=level,
            validation_result={
                'source_id': source_id,
                'type': validation_type,
                'passed': passed,
                'duration': duration,
                'details': details
            }
        )
        
        # Track metrics
        self.metrics.track_validation(
            source_id=source_id,
            validation_type=validation_type,
            success=passed,
            duration=duration,
            details=details
        )
    
    def log_database_operation(self, operation: str, table: str,
                              duration: float, rows_affected: int = 0,
                              success: bool = True, **kwargs):
        """Log database operation"""
        level = logging.INFO if success else logging.ERROR
        
        self._log_to_specialized(
            'database',
            f"Database {operation} on {table}: {rows_affected} rows",
            level=level,
            operation=operation,
            table=table,
            duration=duration,
            rows_affected=rows_affected,
            success=success,
            **kwargs
        )
        
        # Track metrics
        self.metrics.track_database_operation(
            operation=operation,
            table=table,
            duration=duration,
            rows_affected=rows_affected,
            success=success
        )
    
    def log_source_processing(self, source_id: str, source_name: str,
                             articles_found: int, articles_saved: int,
                             duration: float, errors: List[str] = None):
        """Log source processing results"""
        success_rate = (articles_saved / articles_found * 100) if articles_found > 0 else 0
        
        self.info(
            f"Processed source {source_name}: {articles_saved}/{articles_found} articles saved",
            source_id=source_id,
            source_name=source_name,
            articles_found=articles_found,
            articles_saved=articles_saved,
            success_rate=success_rate,
            duration=duration,
            errors=errors or []
        )
        
        # Track metrics
        self.metrics.track_source_processing(
            source_id=source_id,
            articles_found=articles_found,
            articles_saved=articles_saved,
            duration=duration,
            errors=len(errors) if errors else 0
        )
    
    def log_performance_warning(self, operation: str, duration: float,
                               threshold: Optional[float] = None):
        """Log performance warnings for slow operations"""
        threshold = threshold or self.config.slow_operation_threshold
        
        if duration > threshold:
            severity = 'critical' if duration > self.config.critical_operation_threshold else 'slow'
            
            self.warning(
                f"Performance warning: {operation} took {duration:.2f}s",
                performance={
                    'operation': operation,
                    'duration': duration,
                    'threshold': threshold,
                    'severity': severity
                }
            )
    
    def log_metrics(self, metric_name: str, value: float, 
                   tags: Optional[Dict[str, str]] = None):
        """Log a metric value"""
        self.logger.log(
            self.config.metrics_level.value,
            f"Metric: {metric_name}={value}",
            extra={
                'metrics': {
                    'name': metric_name,
                    'value': value,
                    'tags': tags or {}
                }
            }
        )
        
        # Also record in metrics collector
        self.metrics.record(metric_name, value, tags)
    
    def get_child_logger(self, name: str) -> 'CentralizedLogger':
        """Create a child logger with inherited configuration"""
        child_name = f"{self.name}.{name}"
        child_logger = CentralizedLogger(config=self.config, name=child_name)
        return child_logger
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get current metrics summary"""
        return self.metrics.create_summary_report()
    
    def collect_system_metrics(self):
        """Manually trigger system metrics collection"""
        self.metrics.collect_system_metrics()
    
    def __enter__(self):
        """Context manager entry"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - flush all handlers"""
        for handler in self.logger.handlers:
            if hasattr(handler, 'flush'):
                handler.flush()
    
    def close(self):
        """Close logger and clean up all handlers"""
        for handler in self._handlers:
            try:
                if hasattr(handler, 'close'):
                    handler.close()
            except Exception as e:
                print(f"Error closing handler {handler}: {e}")
        
        # Clear handlers
        self.logger.handlers.clear()
        self._handlers.clear()
    
    @classmethod
    def _cleanup_all_loggers(cls):
        """Clean up all registered logger instances"""
        for logger_instance in list(cls._instances.values()):
            try:
                logger_instance.close()
            except Exception as e:
                print(f"Error cleaning up logger {logger_instance.name}: {e}")
        cls._instances.clear()


# Convenience function for getting a logger
def get_logger(name: str, config: Optional[LogConfig] = None) -> CentralizedLogger:
    """
    Get or create a centralized logger
    
    Args:
        name: Logger name
        config: Optional configuration
        
    Returns:
        CentralizedLogger instance
    """
    return CentralizedLogger(config=config, name=name)