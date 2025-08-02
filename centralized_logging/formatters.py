"""
Custom log formatters for structured logging

Provides formatters for JSON output, human-readable console output,
and specialized formats for different log types.
"""

import json
import logging
import traceback
from datetime import datetime
from typing import Dict, Any, Optional, List, Set
import re


class StructuredFormatter(logging.Formatter):
    """Base formatter with structured data support"""
    
    def __init__(self, config: Optional['LogConfig'] = None):
        super().__init__()
        self.config = config
        self.sensitive_pattern = None
        
        if config and config.mask_sensitive_data:
            # Build regex pattern for sensitive fields
            fields = '|'.join(re.escape(field) for field in config.sensitive_fields)
            self.sensitive_pattern = re.compile(
                f'({fields})\\s*[=:]\\s*["\']?([^"\'\\s]+)["\']?',
                re.IGNORECASE
            )
    
    def mask_sensitive_data(self, data: Any) -> Any:
        """Recursively mask sensitive data in logs"""
        if not self.config or not self.config.mask_sensitive_data:
            return data
        
        if isinstance(data, dict):
            masked = {}
            for key, value in data.items():
                if any(sensitive in key.lower() for sensitive in self.config.sensitive_fields):
                    masked[key] = '***MASKED***'
                else:
                    masked[key] = self.mask_sensitive_data(value)
            return masked
        elif isinstance(data, list):
            return [self.mask_sensitive_data(item) for item in data]
        elif isinstance(data, str) and self.sensitive_pattern:
            # Mask sensitive data in strings
            return self.sensitive_pattern.sub(r'\1=***MASKED***', data)
        else:
            return data
    
    def extract_extra_fields(self, record: logging.LogRecord) -> Dict[str, Any]:
        """Extract additional fields from log record"""
        # Standard fields to exclude
        standard_fields = {
            'name', 'msg', 'args', 'created', 'filename', 'funcName',
            'levelname', 'levelno', 'lineno', 'module', 'msecs',
            'pathname', 'process', 'processName', 'relativeCreated',
            'thread', 'threadName', 'getMessage', 'message', 'asctime',
            'exc_info', 'exc_text', 'stack_info', 'taskName', 'caller'
        }
        
        extra = {}
        for key, value in record.__dict__.items():
            if key not in standard_fields and not key.startswith('_'):
                extra[key] = value
        
        return extra


class JSONFormatter(StructuredFormatter):
    """JSON formatter for structured logging"""
    
    def __init__(self, config: Optional['LogConfig'] = None, 
                 pretty_print: bool = False,
                 include_context: bool = True):
        super().__init__(config)
        self.pretty_print = pretty_print
        self.include_context = include_context
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON"""
        from .context import LogContext
        
        # Base log data
        log_data = {
            'timestamp': datetime.fromtimestamp(record.created).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }
        
        # Add thread info for multi-threaded apps
        if record.thread != 0:
            log_data['thread'] = record.thread
            log_data['thread_name'] = record.threadName
        
        # Add process info
        log_data['process'] = record.process
        log_data['process_name'] = record.processName
        
        # Add exception info if present
        if record.exc_info:
            log_data['exception'] = {
                'type': record.exc_info[0].__name__,
                'message': str(record.exc_info[1]),
                'traceback': traceback.format_exception(*record.exc_info)
            }
        
        # Add context from LogContext
        if self.include_context:
            context = LogContext.get_context()
            if context:
                log_data['context'] = context
        
        # Add extra fields from record
        extra = self.extract_extra_fields(record)
        if extra:
            log_data['extra'] = extra
        
        # Add environment if configured
        if self.config and hasattr(self.config, 'environment'):
            log_data['environment'] = self.config.environment
        
        # Mask sensitive data
        log_data = self.mask_sensitive_data(log_data)
        
        # Convert to JSON
        if self.pretty_print:
            return json.dumps(log_data, indent=2, ensure_ascii=False)
        else:
            return json.dumps(log_data, ensure_ascii=False)


class ConsoleFormatter(StructuredFormatter):
    """Human-readable console formatter with color support"""
    
    # Color codes
    COLORS = {
        'DEBUG': '\033[36m',      # Cyan
        'INFO': '\033[32m',       # Green
        'WARNING': '\033[33m',    # Yellow
        'ERROR': '\033[31m',      # Red
        'CRITICAL': '\033[35m',   # Magenta
        'METRICS': '\033[34m',    # Blue
        'RESET': '\033[0m'
    }
    
    def __init__(self, config: Optional['LogConfig'] = None,
                 use_colors: bool = True,
                 show_context: bool = True):
        super().__init__(config)
        self.use_colors = use_colors
        self.show_context = show_context
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record for console output"""
        from .context import LogContext
        
        # Format timestamp
        timestamp = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S')
        
        # Build base message
        if self.use_colors:
            color = self.COLORS.get(record.levelname, '')
            reset = self.COLORS['RESET']
            level = f"{color}{record.levelname:8}{reset}"
        else:
            level = f"{record.levelname:8}"
        
        # Base format
        parts = [
            timestamp,
            level,
            f"[{record.name}]",
            record.getMessage()
        ]
        
        # Add context if available
        if self.show_context:
            context = LogContext.get_context()
            if context:
                # Select important context fields to display
                context_parts = []
                
                # Priority context fields
                priority_fields = ['source_id', 'article_id', 'operation', 'api_name']
                for field in priority_fields:
                    if field in context:
                        context_parts.append(f"{field}={context[field]}")
                
                if context_parts:
                    parts.insert(3, f"({', '.join(context_parts)})")
        
        # Add location info for errors
        if record.levelname in ['ERROR', 'CRITICAL']:
            parts.append(f"@ {record.module}:{record.lineno}")
        
        # Join parts
        message = ' '.join(parts)
        
        # Add exception info if present
        if record.exc_info:
            exc_text = '\n'.join(traceback.format_exception(*record.exc_info))
            message += f"\n{exc_text}"
        
        # Add extra fields if any
        extra = self.extract_extra_fields(record)
        if extra:
            # Format extra fields nicely
            extra_parts = []
            for key, value in extra.items():
                if isinstance(value, (dict, list)):
                    value = json.dumps(value, indent=2)
                extra_parts.append(f"  {key}: {value}")
            
            if extra_parts:
                message += "\nExtra:\n" + '\n'.join(extra_parts)
        
        return message


class MetricsFormatter(JSONFormatter):
    """Specialized formatter for metrics logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format metrics record with additional calculations"""
        # Get base JSON format
        base_data = json.loads(super().format(record))
        
        # Add metrics-specific fields
        if hasattr(record, 'metrics'):
            metrics = record.metrics
            
            # Calculate rates if duration is available
            if 'duration' in metrics and metrics['duration'] > 0:
                duration = metrics['duration']
                
                if 'count' in metrics:
                    metrics['rate_per_second'] = metrics['count'] / duration
                
                if 'bytes_processed' in metrics:
                    metrics['throughput_mbps'] = (metrics['bytes_processed'] / 1024 / 1024) / duration
            
            base_data['metrics'] = metrics
        
        # Ensure metrics records are easily identifiable
        base_data['record_type'] = 'metrics'
        
        return json.dumps(base_data, ensure_ascii=False)


class APIFormatter(JSONFormatter):
    """Specialized formatter for API logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format API record with request/response details"""
        # Get base JSON format
        base_data = json.loads(super().format(record))
        
        # Add API-specific fields
        api_fields = ['request_id', 'method', 'url', 'status_code', 
                      'response_time', 'cost', 'error_code']
        
        api_data = {}
        for field in api_fields:
            if hasattr(record, field):
                api_data[field] = getattr(record, field)
        
        if api_data:
            base_data['api'] = api_data
        
        # Mark as API record
        base_data['record_type'] = 'api'
        
        return json.dumps(base_data, ensure_ascii=False)


class ValidationFormatter(JSONFormatter):
    """Specialized formatter for validation logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format validation record with validation details"""
        # Get base JSON format
        base_data = json.loads(super().format(record))
        
        # Add validation-specific fields
        if hasattr(record, 'validation_result'):
            base_data['validation'] = record.validation_result
        
        # Mark as validation record
        base_data['record_type'] = 'validation'
        
        return json.dumps(base_data, ensure_ascii=False)