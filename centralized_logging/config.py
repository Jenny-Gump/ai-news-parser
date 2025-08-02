"""
Logging configuration module

Handles configuration for the centralized logging system including:
- Log levels and formats
- File rotation policies
- Performance thresholds
- Metric collection settings
"""

import os
import json
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from enum import Enum
import logging.handlers


class LogLevel(Enum):
    """Logging levels with numeric values"""
    DEBUG = 10
    INFO = 20
    WARNING = 30
    ERROR = 40
    CRITICAL = 50
    METRICS = 25  # Custom level for metrics


@dataclass
class LogConfig:
    """Centralized logging configuration"""
    
    # Base configuration
    base_log_dir: str = "logs"
    app_name: str = "ai_news_parser"
    environment: str = "production"
    
    # Log levels
    console_level: LogLevel = LogLevel.INFO
    file_level: LogLevel = LogLevel.DEBUG
    metrics_level: LogLevel = LogLevel.METRICS
    
    # File rotation
    max_bytes: int = 50 * 1024 * 1024  # 50MB
    backup_count: int = 10
    
    # JSON logging
    enable_json_logs: bool = True
    pretty_print_json: bool = False
    
    # Buffering
    enable_buffering: bool = True
    
    # Performance thresholds (in seconds)
    slow_operation_threshold: float = 5.0
    critical_operation_threshold: float = 30.0
    
    # Metrics configuration
    enable_metrics: bool = True
    metrics_flush_interval: int = 60  # seconds
    
    # Cost tracking
    track_api_costs: bool = True
    cost_alert_threshold: float = 10.0  # dollars
    
    # Context fields to always include
    default_context_fields: List[str] = field(default_factory=lambda: [
        'timestamp', 'level', 'logger', 'message', 'environment'
    ])
    
    # Specialized log files
    specialized_logs: Dict[str, Dict[str, Any]] = field(default_factory=lambda: {
        'api': {
            'filename': 'api.log',
            'level': LogLevel.DEBUG,
            'max_bytes': 100 * 1024 * 1024  # 100MB for API logs
        },
        'validation': {
            'filename': 'validation.log',
            'level': LogLevel.INFO,
            'max_bytes': 50 * 1024 * 1024
        },
        'database': {
            'filename': 'database.log',
            'level': LogLevel.INFO,
            'max_bytes': 50 * 1024 * 1024
        },
        'parsing': {
            'filename': 'parsing.log',
            'level': LogLevel.DEBUG,
            'max_bytes': 100 * 1024 * 1024
        },
        'errors': {
            'filename': 'errors.log',
            'level': LogLevel.ERROR,
            'max_bytes': 50 * 1024 * 1024
        },
        'metrics': {
            'filename': 'metrics.log',
            'level': LogLevel.METRICS,
            'max_bytes': 100 * 1024 * 1024
        },
        'costs': {
            'filename': 'api_costs.log',
            'level': LogLevel.INFO,
            'max_bytes': 20 * 1024 * 1024
        }
    })
    
    # Error tracking
    capture_stack_traces: bool = True
    stack_trace_depth: int = 10
    
    # Sensitive data masking
    mask_sensitive_data: bool = True
    sensitive_fields: List[str] = field(default_factory=lambda: [
        'api_key', 'password', 'token', 'secret', 'auth'
    ])
    
    def get_log_path(self, log_type: str = 'main') -> str:
        """Get the full path for a log file"""
        if log_type in self.specialized_logs:
            filename = self.specialized_logs[log_type]['filename']
        else:
            filename = f'{self.app_name}.log'
        
        return os.path.join(self.base_log_dir, filename)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary"""
        return {
            'base_log_dir': self.base_log_dir,
            'app_name': self.app_name,
            'environment': self.environment,
            'console_level': self.console_level.name,
            'file_level': self.file_level.name,
            'metrics_level': self.metrics_level.name,
            'max_bytes': self.max_bytes,
            'backup_count': self.backup_count,
            'enable_json_logs': self.enable_json_logs,
            'pretty_print_json': self.pretty_print_json,
            'slow_operation_threshold': self.slow_operation_threshold,
            'critical_operation_threshold': self.critical_operation_threshold,
            'enable_metrics': self.enable_metrics,
            'metrics_flush_interval': self.metrics_flush_interval,
            'track_api_costs': self.track_api_costs,
            'cost_alert_threshold': self.cost_alert_threshold,
            'capture_stack_traces': self.capture_stack_traces,
            'stack_trace_depth': self.stack_trace_depth,
            'mask_sensitive_data': self.mask_sensitive_data
        }
    
    @classmethod
    def from_file(cls, config_path: str) -> 'LogConfig':
        """Load configuration from JSON file"""
        with open(config_path, 'r') as f:
            data = json.load(f)
        
        # Convert string log levels to enums
        if 'console_level' in data:
            data['console_level'] = LogLevel[data['console_level']]
        if 'file_level' in data:
            data['file_level'] = LogLevel[data['file_level']]
        if 'metrics_level' in data:
            data['metrics_level'] = LogLevel[data['metrics_level']]
        
        # Handle specialized logs
        if 'specialized_logs' in data:
            for log_type, config in data['specialized_logs'].items():
                if 'level' in config:
                    config['level'] = LogLevel[config['level']]
        
        return cls(**data)
    
    def save_to_file(self, config_path: str):
        """Save configuration to JSON file"""
        with open(config_path, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)


def configure_logging(config: Optional[LogConfig] = None) -> LogConfig:
    """
    Configure the logging system with provided or default configuration
    
    Args:
        config: LogConfig instance or None for defaults
        
    Returns:
        LogConfig: The configuration used
    """
    if config is None:
        config = LogConfig()
    
    # Ensure log directory exists
    os.makedirs(config.base_log_dir, exist_ok=True)
    
    # Create subdirectories for organization
    subdirs = ['archive', 'metrics', 'errors']
    for subdir in subdirs:
        os.makedirs(os.path.join(config.base_log_dir, subdir), exist_ok=True)
    
    # Register custom METRICS level
    if not hasattr(logging, 'METRICS'):
        logging.METRICS = LogLevel.METRICS.value
        logging.addLevelName(LogLevel.METRICS.value, 'METRICS')
    
    return config