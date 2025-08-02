"""
Alert management system for AI News Parser monitoring
"""
import asyncio
import json
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import yaml
from centralized_logging import get_logger

from .database import MonitoringDatabase
from .models import Alert, AlertLevel, SourceMetrics, SystemMetrics, PerformanceMetrics


class AlertManager:
    """Manages alerts with smart deduplication and multi-level thresholds"""
    
    def __init__(self, db: MonitoringDatabase, config_path: str = "monitoring/config/alerts.yaml"):
        self.logger = get_logger("monitoring.alerting")
        self.db = db
        self.config_path = config_path
        self.config = self._load_config()
        
        # DISABLE SPAM ALERTING: Set to False to stop automatic alert creation
        self.enabled = False
        # Only critical memory alerts allowed
        self.memory_alerts_only = True
        self.logger.info("AlertManager initialized with alerting DISABLED to prevent spam (only critical memory alerts allowed)")
        
        # FIXED: Alert tracking with limits to prevent memory leaks
        self.active_alerts: Dict[str, Alert] = {}
        self._max_active_alerts = 10000  # Prevent unlimited growth
        self.alert_history: deque = deque(maxlen=1000)  # Already limited ✓
        self.alert_cooldowns: Dict[str, datetime] = {}
        self._max_cooldowns = 5000  # Limit cooldown tracking
        
        # FIXED: Deduplication tracking with source-based limits
        self.alert_windows: Dict[str, deque] = defaultdict(lambda: deque(maxlen=100))  # Already limited ✓
        self._max_alert_windows = 500  # Limit number of tracked sources
        
        # FIXED: Aggregation tracking with limits
        self.pending_aggregations: Dict[str, List[Alert]] = defaultdict(list)
        self._max_pending_per_key = 100  # Max pending alerts per aggregation key
        self._max_aggregation_keys = 200  # Max aggregation keys
        self.last_aggregation = datetime.now()
        
        # Predictive alert tracking (already limited)
        self.metrics_history: deque = deque(maxlen=144)  # 24 hours at 10min intervals ✓
        
        # Cleanup counters
        self._cleanup_counter = 0
        self._cleanup_interval = 50  # Every 50 operations
        
        self.logger.info("Alert manager initialized with configuration")
    
    def _load_config(self) -> Dict[str, Any]:
        """Load alert configuration from YAML file"""
        try:
            config_file = Path(self.config_path)
            if not config_file.exists():
                self.logger.warning(f"Alert config not found at {self.config_path}, using defaults")
                return self._get_default_config()
            
            with open(config_file, 'r') as f:
                config = yaml.safe_load(f)
            
            self.logger.info(f"Loaded alert configuration from {self.config_path}")
            return config
        except Exception as e:
            self.logger.error(f"Failed to load alert config: {e}", exc_info=True)
            return self._get_default_config()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration if file not found"""
        return {
            'thresholds': {
                'source': {
                    'error_rate_critical': 80,
                    'error_rate_warning': 50,
                    'consecutive_failures_critical': 10,
                    'consecutive_failures_warning': 5,
                    'health_score_critical': 20,
                    'health_score_warning': 50
                },
                'system': {
                    'active_sources_critical': 30,
                    'active_sources_warning': 50,
                    'error_sources_critical': 50,
                    'error_sources_warning': 25
                },
                'performance': {
                    'cpu_critical': 90,
                    'cpu_warning': 75,
                    'memory_critical': 2000,  # 2GB for AI News project memory
                    'memory_warning': 1500,   # 1.5GB for AI News project memory
                    'disk_critical': 90,
                    'disk_warning': 80
                }
            },
            'deduplication': {
                'window_minutes': 60,
                'max_alerts_per_window': 3
            },
            'aggregation': {
                'enabled': True,
                'window_minutes': 15,
                'min_alerts': 5
            },
            'channels': {
                'console': {'enabled': True, 'levels': ['warning', 'error', 'critical']},
                'database': {'enabled': True, 'levels': ['info', 'warning', 'error', 'critical']}
            }
        }
    
    def check_source_alerts(self, metrics: SourceMetrics) -> List[Alert]:
        """Check source metrics and generate alerts if needed"""
        if not self.enabled:
            return []  # Skip alert generation when disabled
            
        alerts = []
        now = datetime.now()
        
        # Check error rate
        if metrics.recent_articles_24h > 0:
            error_rate = (metrics.recent_errors_24h / metrics.recent_articles_24h) * 100
            
            if error_rate >= self.config['thresholds']['source']['error_rate_critical']:
                alert = self._create_alert(
                    level=AlertLevel.CRITICAL,
                    source=f"source:{metrics.source_id}",
                    title=f"Critical error rate for {metrics.name}",
                    message=f"Error rate is {error_rate:.1f}% (threshold: {self.config['thresholds']['source']['error_rate_critical']}%)",
                    details={
                        'source_id': metrics.source_id,
                        'error_rate': error_rate,
                        'recent_errors': metrics.recent_errors_24h,
                        'recent_articles': metrics.recent_articles_24h,
                        'rule_id': 'source_high_error_rate'
                    }
                )
                if alert:
                    alerts.append(alert)
            elif error_rate >= self.config['thresholds']['source']['error_rate_warning']:
                alert = self._create_alert(
                    level=AlertLevel.WARNING,
                    source=f"source:{metrics.source_id}",
                    title=f"High error rate for {metrics.name}",
                    message=f"Error rate is {error_rate:.1f}% (threshold: {self.config['thresholds']['source']['error_rate_warning']}%)",
                    details={
                        'source_id': metrics.source_id,
                        'error_rate': error_rate,
                        'recent_errors': metrics.recent_errors_24h,
                        'recent_articles': metrics.recent_articles_24h,
                        'rule_id': 'source_high_error_rate'
                    }
                )
                if alert:
                    alerts.append(alert)
        
        # Check health score ONLY if parsing system is active
        # CRITICAL FIX: Suppress health alerts when parsing is disabled
        parsing_is_active = self._is_parsing_system_active(now)
        
        if parsing_is_active:
            if metrics.health_score <= self.config['thresholds']['source']['health_score_critical']:
                alert = self._create_alert(
                    level=AlertLevel.CRITICAL,
                    source=f"source:{metrics.source_id}",
                    title=f"Critical health score for {metrics.name}",
                    message=f"Health score is {metrics.health_score:.1f} (threshold: {self.config['thresholds']['source']['health_score_critical']})",
                    details={
                        'source_id': metrics.source_id,
                        'health_score': metrics.health_score,
                        'last_status': metrics.last_status,
                        'rule_id': 'source_low_health'
                    }
                )
                if alert:
                    alerts.append(alert)
            elif metrics.health_score <= self.config['thresholds']['source']['health_score_warning']:
                alert = self._create_alert(
                    level=AlertLevel.WARNING,
                    source=f"source:{metrics.source_id}",
                    title=f"Low health score for {metrics.name}",
                    message=f"Health score is {metrics.health_score:.1f} (threshold: {self.config['thresholds']['source']['health_score_warning']})",
                    details={
                        'source_id': metrics.source_id,
                        'health_score': metrics.health_score,
                        'last_status': metrics.last_status,
                        'rule_id': 'source_low_health'
                    }
                )
                if alert:
                    alerts.append(alert)
        else:
            # Clear existing health score alerts when parsing is inactive
            self._clear_health_alerts_for_source(metrics.source_id)
        
        # Check for no recent articles (only for active sources)
        if metrics.last_status == 'active' and metrics.recent_articles_24h == 0:
            # Check if source has been parsed recently
            if metrics.last_parsed and (now - metrics.last_parsed).total_seconds() < 86400:
                alert = self._create_alert(
                    level=AlertLevel.WARNING,
                    source=f"source:{metrics.source_id}",
                    title=f"No recent articles from {metrics.name}",
                    message="Active source has not produced any articles in 24 hours",
                    details={
                        'source_id': metrics.source_id,
                        'last_parsed': metrics.last_parsed.isoformat() if metrics.last_parsed else None,
                        'total_articles': metrics.total_articles,
                        'rule_id': 'source_no_articles'
                    }
                )
                if alert:
                    alerts.append(alert)
        
        # Check parse time
        if metrics.avg_parse_time_ms and metrics.avg_parse_time_ms > 0:
            parse_time_critical = self.config['thresholds']['source'].get('parse_time_critical', 30000)  # Default 30 seconds
            if metrics.avg_parse_time_ms >= parse_time_critical:
                alert = self._create_alert(
                    level=AlertLevel.CRITICAL,
                    source=f"source:{metrics.source_id}",
                    title=f"Critical parse time for {metrics.name}",
                    message=f"Average parse time is {metrics.avg_parse_time_ms/1000:.1f}s (threshold: {parse_time_critical/1000}s)",
                    details={
                        'source_id': metrics.source_id,
                        'avg_parse_time_ms': metrics.avg_parse_time_ms,
                        'rule_id': 'source_slow_parsing'
                    }
                )
                if alert:
                    alerts.append(alert)
            elif metrics.avg_parse_time_ms >= self.config['thresholds']['source']['parse_time_warning']:
                alert = self._create_alert(
                    level=AlertLevel.WARNING,
                    source=f"source:{metrics.source_id}",
                    title=f"Slow parsing for {metrics.name}",
                    message=f"Average parse time is {metrics.avg_parse_time_ms/1000:.1f}s (threshold: {self.config['thresholds']['source']['parse_time_warning']/1000}s)",
                    details={
                        'source_id': metrics.source_id,
                        'avg_parse_time_ms': metrics.avg_parse_time_ms,
                        'rule_id': 'source_slow_parsing'
                    }
                )
                if alert:
                    alerts.append(alert)
        
        return alerts
    
    def check_system_alerts(self, metrics: SystemMetrics) -> List[Alert]:
        """Check system metrics and generate alerts if needed"""
        if not self.enabled:
            return []  # Skip alert generation when disabled
            
        alerts = []
        
        # Check active sources percentage
        if metrics.total_sources > 0:
            active_percent = (metrics.active_sources / metrics.total_sources) * 100
            
            if active_percent < self.config['thresholds']['system']['active_sources_critical']:
                alert = self._create_alert(
                    level=AlertLevel.CRITICAL,
                    source="system",
                    title="Critical: Too few active sources",
                    message=f"Only {active_percent:.1f}% of sources are active ({metrics.active_sources}/{metrics.total_sources})",
                    details={
                        'active_sources': metrics.active_sources,
                        'total_sources': metrics.total_sources,
                        'active_percent': active_percent,
                        'rule_id': 'system_low_active_sources'
                    }
                )
                if alert:
                    alerts.append(alert)
            elif active_percent < self.config['thresholds']['system']['active_sources_warning']:
                alert = self._create_alert(
                    level=AlertLevel.WARNING,
                    source="system",
                    title="Warning: Low active sources",
                    message=f"Only {active_percent:.1f}% of sources are active ({metrics.active_sources}/{metrics.total_sources})",
                    details={
                        'active_sources': metrics.active_sources,
                        'total_sources': metrics.total_sources,
                        'active_percent': active_percent,
                        'rule_id': 'system_low_active_sources'
                    }
                )
                if alert:
                    alerts.append(alert)
        
        # Check error sources count
        if metrics.error_sources > self.config['thresholds']['system']['error_sources_critical']:
            alert = self._create_alert(
                level=AlertLevel.CRITICAL,
                source="system",
                title="Critical: Too many error sources",
                message=f"{metrics.error_sources} sources are in error state (threshold: {self.config['thresholds']['system']['error_sources_critical']})",
                details={
                    'error_sources': metrics.error_sources,
                    'blocked_sources': metrics.blocked_sources,
                    'rule_id': 'system_high_error_count'
                }
            )
            if alert:
                alerts.append(alert)
        elif metrics.error_sources > self.config['thresholds']['system']['error_sources_warning']:
            alert = self._create_alert(
                level=AlertLevel.WARNING,
                source="system",
                title="Warning: High error count",
                message=f"{metrics.error_sources} sources are in error state (threshold: {self.config['thresholds']['system']['error_sources_warning']})",
                details={
                    'error_sources': metrics.error_sources,
                    'blocked_sources': metrics.blocked_sources,
                    'rule_id': 'system_high_error_count'
                }
            )
            if alert:
                alerts.append(alert)
        
        # Check database size
        if metrics.database_size_mb > self.config['thresholds']['system']['database_size_critical']:
            alert = self._create_alert(
                level=AlertLevel.CRITICAL,
                source="system",
                title="Critical: Database size",
                message=f"Database size is {metrics.database_size_mb:.1f}MB (threshold: {self.config['thresholds']['system']['database_size_critical']}MB)",
                details={
                    'database_size_mb': metrics.database_size_mb,
                    'total_articles': metrics.total_articles,
                    'rule_id': 'system_database_size'
                }
            )
            if alert:
                alerts.append(alert)
        elif metrics.database_size_mb > self.config['thresholds']['system']['database_size_warning']:
            alert = self._create_alert(
                level=AlertLevel.WARNING,
                source="system",
                title="Warning: Database size growing",
                message=f"Database size is {metrics.database_size_mb:.1f}MB (threshold: {self.config['thresholds']['system']['database_size_warning']}MB)",
                details={
                    'database_size_mb': metrics.database_size_mb,
                    'total_articles': metrics.total_articles,
                    'rule_id': 'system_database_size'
                }
            )
            if alert:
                alerts.append(alert)
        
        return alerts
    
    def check_performance_alerts(self, metrics: PerformanceMetrics) -> List[Alert]:
        """Check performance metrics and generate alerts if needed"""
        if not self.enabled:
            return []  # Skip alert generation when disabled
            
        alerts = []
        
        # Check CPU usage
        if metrics.cpu_usage_percent > self.config['thresholds']['performance']['cpu_critical']:
            alert = self._create_alert(
                level=AlertLevel.CRITICAL,
                source="performance",
                title="Critical: High CPU usage",
                message=f"CPU usage is {metrics.cpu_usage_percent:.1f}% (threshold: {self.config['thresholds']['performance']['cpu_critical']}%)",
                details={
                    'cpu_usage_percent': metrics.cpu_usage_percent,
                    'rule_id': 'perf_high_cpu'
                }
            )
            if alert:
                alerts.append(alert)
        elif metrics.cpu_usage_percent > self.config['thresholds']['performance']['cpu_warning']:
            alert = self._create_alert(
                level=AlertLevel.WARNING,
                source="performance",
                title="Warning: High CPU usage",
                message=f"CPU usage is {metrics.cpu_usage_percent:.1f}% (threshold: {self.config['thresholds']['performance']['cpu_warning']}%)",
                details={
                    'cpu_usage_percent': metrics.cpu_usage_percent,
                    'rule_id': 'perf_high_cpu'
                }
            )
            if alert:
                alerts.append(alert)
        
        # Check memory usage
        if metrics.memory_usage_mb > self.config['thresholds']['performance']['memory_critical']:
            alert = self._create_alert(
                level=AlertLevel.CRITICAL,
                source="performance",
                title="Critical: High memory usage",
                message=f"Memory usage is {metrics.memory_usage_mb:.1f}MB (threshold: {self.config['thresholds']['performance']['memory_critical']}MB)",
                details={
                    'memory_usage_mb': metrics.memory_usage_mb,
                    'rule_id': 'perf_high_memory'
                }
            )
            if alert:
                alerts.append(alert)
        elif metrics.memory_usage_mb > self.config['thresholds']['performance']['memory_warning']:
            alert = self._create_alert(
                level=AlertLevel.WARNING,
                source="performance",
                title="Warning: High memory usage",
                message=f"Memory usage is {metrics.memory_usage_mb:.1f}MB (threshold: {self.config['thresholds']['performance']['memory_warning']}MB)",
                details={
                    'memory_usage_mb': metrics.memory_usage_mb,
                    'rule_id': 'perf_high_memory'
                }
            )
            if alert:
                alerts.append(alert)
        
        # Check disk usage
        if metrics.disk_usage_percent > self.config['thresholds']['performance']['disk_critical']:
            alert = self._create_alert(
                level=AlertLevel.CRITICAL,
                source="performance",
                title="Critical: High disk usage",
                message=f"Disk usage is {metrics.disk_usage_percent:.1f}% (threshold: {self.config['thresholds']['performance']['disk_critical']}%)",
                details={
                    'disk_usage_percent': metrics.disk_usage_percent,
                    'rule_id': 'perf_high_disk'
                }
            )
            if alert:
                alerts.append(alert)
        elif metrics.disk_usage_percent > self.config['thresholds']['performance']['disk_warning']:
            alert = self._create_alert(
                level=AlertLevel.WARNING,
                source="performance",
                title="Warning: High disk usage",
                message=f"Disk usage is {metrics.disk_usage_percent:.1f}% (threshold: {self.config['thresholds']['performance']['disk_warning']}%)",
                details={
                    'disk_usage_percent': metrics.disk_usage_percent,
                    'rule_id': 'perf_high_disk'
                }
            )
            if alert:
                alerts.append(alert)
        
        # Check queue size
        if hasattr(self.config['thresholds']['performance'], 'queue_size_critical'):
            if metrics.queue_size > self.config['thresholds']['performance']['queue_size_critical']:
                alert = self._create_alert(
                    level=AlertLevel.CRITICAL,
                    source="performance",
                    title="Critical: Large queue size",
                    message=f"Queue size is {metrics.queue_size} (threshold: {self.config['thresholds']['performance']['queue_size_critical']})",
                    details={
                        'queue_size': metrics.queue_size,
                        'rule_id': 'perf_large_queue'
                    }
                )
                if alert:
                    alerts.append(alert)
        
        # Store metrics for predictive analysis
        self.metrics_history.append({
            'timestamp': metrics.timestamp,
            'cpu': metrics.cpu_usage_percent,
            'memory': metrics.memory_usage_mb,
            'disk': metrics.disk_usage_percent,
            'queue': metrics.queue_size,
            'parse_rate': metrics.parse_rate_per_minute,
            'error_rate': metrics.error_rate_percent
        })
        
        return alerts
    
    def check_critical_memory_only(self, metrics: PerformanceMetrics) -> List[Alert]:
        """Check only critical memory alerts - used when main alerting is disabled"""
        alerts = []
        
        # Only check critical memory usage
        if metrics.memory_usage_mb > self.config['thresholds']['performance']['memory_critical']:
            alert = self._create_alert(
                level=AlertLevel.CRITICAL,
                source="performance",
                title="CRITICAL: Memory usage extremely high",
                message=f"Memory usage is {metrics.memory_usage_mb:.1f}MB (critical threshold: {self.config['thresholds']['performance']['memory_critical']}MB)",
                details={
                    'memory_usage_mb': metrics.memory_usage_mb,
                    'rule_id': 'critical_memory_only'
                }
            )
            if alert:
                alerts.append(alert)
                
        return alerts
    
    def _create_alert(self, level: AlertLevel, source: str, title: str, 
                     message: str, details: Dict[str, Any]) -> Optional[Alert]:
        """Create an alert with deduplication"""
        # Check if in maintenance window
        if self._in_maintenance_window():
            self.logger.debug(f"Suppressing alert during maintenance: {title}")
            return None
        
        # Check cooldown
        rule_id = details.get('rule_id', 'unknown')
        cooldown_key = f"{rule_id}:{details.get('source_id', source)}"
        
        if cooldown_key in self.alert_cooldowns:
            if datetime.now() < self.alert_cooldowns[cooldown_key]:
                self.logger.debug(f"Alert in cooldown: {title}")
                return None
        
        # Check deduplication
        dedup_key = self._get_dedup_key(rule_id, details.get('source_id'), level)
        if self._is_duplicate(dedup_key):
            self.logger.debug(f"Duplicate alert suppressed: {title}")
            return None
        
        # Create alert
        alert = Alert(
            id=str(uuid.uuid4()),
            timestamp=datetime.now(),
            level=level,
            source=source,
            title=title,
            message=message,
            details=details
        )
        
        # FIXED: Track alert with size control
        # Check active alerts limit
        if len(self.active_alerts) >= self._max_active_alerts:
            self._cleanup_old_alerts()
        
        self.active_alerts[alert.id] = alert
        self.alert_history.append(alert)  # Already limited by deque maxlen
        self.alert_windows[dedup_key].append(alert.timestamp)  # Already limited by deque maxlen
        
        # FIXED: Set cooldown with limit control
        if rule_id in self.config.get('rules', {}):
            rule_config = next((r for r in self.config['rules'] if r['id'] == rule_id), {})
            cooldown_minutes = rule_config.get('cooldown_minutes', 60)
            
            # Clean up cooldowns if too many
            if len(self.alert_cooldowns) >= self._max_cooldowns:
                self._cleanup_old_cooldowns()
            
            self.alert_cooldowns[cooldown_key] = datetime.now() + timedelta(minutes=cooldown_minutes)
        
        # FIXED: Check if should aggregate with limits
        if self.config.get('aggregation', {}).get('enabled', True):
            # Control pending aggregations size
            if len(self.pending_aggregations) >= self._max_aggregation_keys:
                self._cleanup_old_aggregations()
            
            if len(self.pending_aggregations[rule_id]) >= self._max_pending_per_key:
                # Remove oldest pending alerts for this rule
                self.pending_aggregations[rule_id] = self.pending_aggregations[rule_id][-self._max_pending_per_key//2:]
            
            self.pending_aggregations[rule_id].append(alert)
        
        # FIXED: Periodic cleanup
        self._cleanup_counter += 1
        if self._cleanup_counter >= self._cleanup_interval:
            self._periodic_cleanup()
            self._cleanup_counter = 0
        
        return alert
    
    def _get_dedup_key(self, rule_id: str, source_id: Optional[str], level: AlertLevel) -> str:
        """Generate deduplication key"""
        parts = [rule_id]
        if source_id:
            parts.append(source_id)
        parts.append(level.value)
        return ":".join(parts)
    
    def _is_duplicate(self, dedup_key: str) -> bool:
        """Check if alert is duplicate within window"""
        window_minutes = self.config.get('deduplication', {}).get('window_minutes', 60)
        max_alerts = self.config.get('deduplication', {}).get('max_alerts_per_window', 3)
        
        window_start = datetime.now() - timedelta(minutes=window_minutes)
        recent_alerts = [
            ts for ts in self.alert_windows[dedup_key]
            if ts > window_start
        ]
        
        return len(recent_alerts) >= max_alerts
    
    def _in_maintenance_window(self) -> bool:
        """Check if currently in maintenance window"""
        now = datetime.now()
        maintenance = self.config.get('maintenance_windows', {})
        
        # Check daily windows
        for window in maintenance.get('daily', []):
            if self._time_in_window(now, window):
                return True
        
        # Check weekly windows
        day_name = now.strftime('%A').lower()
        if day_name in maintenance.get('weekly', {}):
            if self._time_in_window(now, maintenance['weekly'][day_name]):
                return True
        
        return False
    
    def _time_in_window(self, dt: datetime, window: str) -> bool:
        """Check if datetime is within time window (HH:MM-HH:MM)"""
        try:
            start_str, end_str = window.split('-')
            start_hour, start_min = map(int, start_str.split(':'))
            end_hour, end_min = map(int, end_str.split(':'))
            
            current_minutes = dt.hour * 60 + dt.minute
            start_minutes = start_hour * 60 + start_min
            end_minutes = end_hour * 60 + end_min
            
            if end_minutes < start_minutes:  # Crosses midnight
                return current_minutes >= start_minutes or current_minutes <= end_minutes
            else:
                return start_minutes <= current_minutes <= end_minutes
        except:
            return False
    
    def process_alerts(self, alerts: List[Alert]):
        """Process and dispatch alerts"""
        for alert in alerts:
            # Save to database
            if self.config.get('channels', {}).get('database', {}).get('enabled', True):
                try:
                    self.db.create_alert(alert)
                except Exception as e:
                    self.logger.error(f"Failed to save alert to database: {e}")
            
            # Log to console
            if self.config.get('channels', {}).get('console', {}).get('enabled', True):
                if alert.level.value in self.config['channels']['console'].get('levels', []):
                    self._log_alert(alert)
            
            # Log to file
            if self.config.get('channels', {}).get('log_file', {}).get('enabled', False):
                if alert.level.value in self.config['channels']['log_file'].get('levels', []):
                    self._log_to_file(alert)
    
    def _log_alert(self, alert: Alert):
        """Log alert to console"""
        log_method = {
            AlertLevel.INFO: self.logger.info,
            AlertLevel.WARNING: self.logger.warning,
            AlertLevel.ERROR: self.logger.error,
            AlertLevel.CRITICAL: self.logger.critical
        }.get(alert.level, self.logger.info)
        
        log_method(f"[{alert.level.value.upper()}] {alert.title}: {alert.message}")
    
    def _log_to_file(self, alert: Alert):
        """Log alert to file"""
        try:
            log_path = Path(self.config['channels']['log_file']['path'])
            log_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(log_path, 'a') as f:
                f.write(f"{alert.timestamp.isoformat()} [{alert.level.value.upper()}] "
                       f"{alert.source} - {alert.title}: {alert.message}\n")
        except Exception as e:
            self.logger.error(f"Failed to write alert to file: {e}")
    
    def check_aggregations(self):
        """Check and process pending aggregations"""
        if not self.config.get('aggregation', {}).get('enabled', True):
            return
        
        window_minutes = self.config['aggregation'].get('window_minutes', 15)
        min_alerts = self.config['aggregation'].get('min_alerts', 5)
        
        now = datetime.now()
        if (now - self.last_aggregation).total_seconds() < window_minutes * 60:
            return
        
        self.last_aggregation = now
        
        for rule_id, alerts in list(self.pending_aggregations.items()):
            if len(alerts) >= min_alerts:
                # Create aggregated alert
                sources_affected = set(a.details.get('source_id', 'unknown') for a in alerts)
                
                aggregated = Alert(
                    id=str(uuid.uuid4()),
                    timestamp=now,
                    level=max((a.level for a in alerts), key=lambda l: ['info', 'warning', 'error', 'critical'].index(l.value)),
                    source="aggregation",
                    title=f"Multiple alerts: {rule_id}",
                    message=f"{len(alerts)} {rule_id} alerts affecting {len(sources_affected)} sources",
                    details={
                        'rule_id': rule_id,
                        'alert_count': len(alerts),
                        'sources_affected': list(sources_affected),
                        'alert_ids': [a.id for a in alerts]
                    }
                )
                
                self.process_alerts([aggregated])
                
                # Clear aggregated alerts
                self.pending_aggregations[rule_id] = []
    
    def generate_predictive_alerts(self) -> List[Alert]:
        """Generate predictive alerts based on trends"""
        if not self.enabled:
            return []  # Skip alert generation when disabled
            
        if not self.config.get('predictive', {}).get('enabled', True):
            return []
        
        if len(self.metrics_history) < self.config['predictive'].get('min_data_points', 24):
            return []
        
        alerts = []
        
        # Analyze trends
        recent_metrics = list(self.metrics_history)[-12:]  # Last 2 hours
        older_metrics = list(self.metrics_history)[-24:-12]  # 2-4 hours ago
        
        # Disk space prediction
        if self.config['predictive'].get('predictions', {}).get('disk_space', {}).get('enabled', True):
            recent_disk = sum(m['disk'] for m in recent_metrics) / len(recent_metrics)
            older_disk = sum(m['disk'] for m in older_metrics) / len(older_metrics)
            
            if recent_disk > older_disk:
                growth_rate = (recent_disk - older_disk) / 2  # Per hour
                hours_to_critical = (self.config['thresholds']['performance']['disk_critical'] - recent_disk) / growth_rate
                
                if 0 < hours_to_critical < 6:
                    alert = Alert(
                        id=str(uuid.uuid4()),
                        timestamp=datetime.now(),
                        level=AlertLevel.WARNING,
                        source="predictive",
                        title="Predicted: Disk space critical",
                        message=f"Disk usage will reach critical level in {hours_to_critical:.1f} hours",
                        details={
                            'current_usage': recent_disk,
                            'growth_rate_per_hour': growth_rate,
                            'hours_to_critical': hours_to_critical,
                            'type': 'disk_space_prediction'
                        }
                    )
                    alerts.append(alert)
        
        # Performance degradation prediction
        if self.config['predictive'].get('predictions', {}).get('performance_degradation', {}).get('enabled', True):
            recent_cpu = sum(m['cpu'] for m in recent_metrics) / len(recent_metrics)
            older_cpu = sum(m['cpu'] for m in older_metrics) / len(older_metrics)
            
            recent_memory = sum(m['memory'] for m in recent_metrics) / len(recent_metrics)
            older_memory = sum(m['memory'] for m in older_metrics) / len(older_metrics)
            
            cpu_trend = (recent_cpu - older_cpu) / older_cpu if older_cpu > 0 else 0
            memory_trend = (recent_memory - older_memory) / older_memory if older_memory > 0 else 0
            
            if cpu_trend > 0.2 or memory_trend > 0.2:  # 20% increase
                alert = Alert(
                    id=str(uuid.uuid4()),
                    timestamp=datetime.now(),
                    level=AlertLevel.WARNING,
                    source="predictive",
                    title="Predicted: Performance degradation",
                    message=f"Performance degradation detected - CPU trend: {cpu_trend*100:.1f}%, Memory trend: {memory_trend*100:.1f}%",
                    details={
                        'cpu_trend_percent': cpu_trend * 100,
                        'memory_trend_percent': memory_trend * 100,
                        'recent_cpu': recent_cpu,
                        'recent_memory': recent_memory,
                        'type': 'performance_degradation_prediction'
                    }
                )
                alerts.append(alert)
        
        return alerts
    
    def get_alert_summary(self) -> Dict[str, Any]:
        """Get summary of current alert state"""
        active_by_level = defaultdict(int)
        active_by_source = defaultdict(int)
        
        for alert in self.active_alerts.values():
            if not alert.resolved:
                active_by_level[alert.level.value] += 1
                active_by_source[alert.source] += 1
        
        return {
            'total_active': len([a for a in self.active_alerts.values() if not a.resolved]),
            'by_level': dict(active_by_level),
            'by_source': dict(active_by_source),
            'recent_alerts': [
                {
                    'id': a.id,
                    'timestamp': a.timestamp.isoformat(),
                    'level': a.level.value,
                    'title': a.title,
                    'source': a.source
                }
                for a in list(self.alert_history)[-10:]
            ]
        }
    
    def resolve_alerts_for_source(self, source_id: str):
        """Resolve all active alerts for a specific source"""
        resolved_count = 0
        for alert_id, alert in list(self.active_alerts.items()):
            if not alert.resolved and alert.details.get('source_id') == source_id:
                alert.resolved = True
                alert.resolved_at = datetime.now()
                self.db.resolve_alert(alert_id)
                resolved_count += 1
        
        if resolved_count > 0:
            self.logger.info(f"Resolved {resolved_count} alerts for source {source_id}")
        
        return resolved_count
    
    def _cleanup_old_alerts(self):
        """Clean up old active alerts"""
        try:
            # Remove resolved alerts older than 1 hour
            now = datetime.now()
            cutoff_time = now - timedelta(hours=1)
            
            alerts_to_remove = []
            for alert_id, alert in self.active_alerts.items():
                if alert.resolved and alert.resolved_at and alert.resolved_at < cutoff_time:
                    alerts_to_remove.append(alert_id)
            
            # If still too many, remove oldest unresolved alerts
            if len(self.active_alerts) - len(alerts_to_remove) >= self._max_active_alerts:
                unresolved_alerts = [
                    (alert_id, alert) for alert_id, alert in self.active_alerts.items()
                    if not alert.resolved and alert_id not in alerts_to_remove
                ]
                # Sort by timestamp and remove oldest
                unresolved_alerts.sort(key=lambda x: x[1].timestamp)
                
                # Remove oldest 20%
                num_to_remove = max(1, len(unresolved_alerts) // 5)
                for alert_id, _ in unresolved_alerts[:num_to_remove]:
                    alerts_to_remove.append(alert_id)
            
            # Remove alerts
            for alert_id in alerts_to_remove:
                if alert_id in self.active_alerts:
                    del self.active_alerts[alert_id]
            
            if alerts_to_remove:
                self.logger.info(f"Cleaned up {len(alerts_to_remove)} old alerts")
                
        except Exception as e:
            self.logger.error(f"Error cleaning up old alerts: {e}")
    
    def _cleanup_old_cooldowns(self):
        """Clean up old cooldown entries"""
        try:
            now = datetime.now()
            expired_cooldowns = [
                key for key, expiry_time in self.alert_cooldowns.items()
                if expiry_time < now
            ]
            
            for key in expired_cooldowns:
                del self.alert_cooldowns[key]
            
            # If still too many, remove oldest entries
            if len(self.alert_cooldowns) >= self._max_cooldowns:
                sorted_cooldowns = sorted(
                    self.alert_cooldowns.items(),
                    key=lambda x: x[1]
                )
                
                # Remove oldest 20%
                num_to_remove = len(self.alert_cooldowns) // 5
                for key, _ in sorted_cooldowns[:num_to_remove]:
                    if key in self.alert_cooldowns:
                        del self.alert_cooldowns[key]
            
            self.logger.debug(f"Cleaned up cooldowns: {len(expired_cooldowns)} expired, {len(self.alert_cooldowns)} remaining")
            
        except Exception as e:
            self.logger.error(f"Error cleaning up cooldowns: {e}")
    
    def _cleanup_old_aggregations(self):
        """Clean up old pending aggregations"""
        try:
            # Remove empty aggregation lists
            empty_keys = [key for key, alerts in self.pending_aggregations.items() if not alerts]
            for key in empty_keys:
                del self.pending_aggregations[key]
            
            # If still too many, remove oldest aggregation keys
            if len(self.pending_aggregations) >= self._max_aggregation_keys:
                # Sort by oldest alert in each aggregation
                sorted_aggregations = sorted(
                    self.pending_aggregations.items(),
                    key=lambda x: min(alert.timestamp for alert in x[1]) if x[1] else datetime.now()
                )
                
                # Remove oldest 20%
                num_to_remove = len(self.pending_aggregations) // 5
                for key, _ in sorted_aggregations[:num_to_remove]:
                    if key in self.pending_aggregations:
                        del self.pending_aggregations[key]
            
            self.logger.debug(f"Cleaned up aggregations: {len(self.pending_aggregations)} keys remaining")
            
        except Exception as e:
            self.logger.error(f"Error cleaning up aggregations: {e}")
    
    def _cleanup_old_alert_windows(self):
        """Clean up old alert windows"""
        try:
            # Remove empty windows
            empty_keys = [key for key, window in self.alert_windows.items() if not window]
            for key in empty_keys:
                del self.alert_windows[key]
            
            # If still too many windows, remove oldest
            if len(self.alert_windows) >= self._max_alert_windows:
                # Sort by oldest timestamp in window
                sorted_windows = sorted(
                    self.alert_windows.items(),
                    key=lambda x: min(x[1]) if x[1] else datetime.min
                )
                
                # Remove oldest 20%
                num_to_remove = len(self.alert_windows) // 5
                for key, _ in sorted_windows[:num_to_remove]:
                    if key in self.alert_windows:
                        del self.alert_windows[key]
            
            self.logger.debug(f"Cleaned up alert windows: {len(self.alert_windows)} windows remaining")
            
        except Exception as e:
            self.logger.error(f"Error cleaning up alert windows: {e}")
    
    def _periodic_cleanup(self):
        """Run periodic cleanup of all data structures"""
        try:
            self._cleanup_old_cooldowns()
            self._cleanup_old_aggregations()
            self._cleanup_old_alert_windows()
            
            # Log current sizes
            self.logger.debug(f"Alert Manager status: "
                            f"active_alerts={len(self.active_alerts)}, "
                            f"cooldowns={len(self.alert_cooldowns)}, "
                            f"aggregations={len(self.pending_aggregations)}, "
                            f"windows={len(self.alert_windows)}")
                            
        except Exception as e:
            self.logger.error(f"Error during periodic cleanup: {e}")
    
    def _cleanup_old_alerts(self):
        """Clean up old alerts - called by memory monitor"""
        try:
            # Clear resolved alerts older than 1 hour
            now = datetime.now()
            cutoff_time = now - timedelta(hours=1)
            
            alerts_before = len(self.active_alerts)
            cooldowns_before = len(self.alert_cooldowns)
            aggregations_before = len(self.pending_aggregations)
            windows_before = len(self.alert_windows)
            
            # Clean up resolved alerts
            resolved_alerts = [
                alert_id for alert_id, alert in self.active_alerts.items()
                if alert.resolved and alert.resolved_at and alert.resolved_at < cutoff_time
            ]
            for alert_id in resolved_alerts:
                del self.active_alerts[alert_id]
            
            # Clear all temporary structures
            self.alert_cooldowns.clear()
            self.pending_aggregations.clear()
            self.alert_windows.clear()
            
            self.logger.info(f"AlertManager cleanup completed:")
            self.logger.info(f"  - Active alerts: {alerts_before} -> {len(self.active_alerts)}")
            self.logger.info(f"  - Cooldowns: {cooldowns_before} -> 0")
            self.logger.info(f"  - Aggregations: {aggregations_before} -> 0")
            self.logger.info(f"  - Windows: {windows_before} -> 0")
            
        except Exception as e:
            self.logger.error(f"Error during AlertManager cleanup: {e}")
    
    def _is_parsing_system_active(self, now: datetime) -> bool:
        """
        Check if the parsing system is currently active.
        Returns True if there has been parsing activity within the last hour.
        """
        try:
            # Check for recent parsing activity in log files or database
            import os
            import json
            from pathlib import Path
            
            # Check main parser log for recent activity (within last hour)
            log_file_path = Path(__file__).parent.parent / 'logs' / 'ai_news_parser.log'
            
            if log_file_path.exists():
                try:
                    with open(log_file_path, 'r') as f:
                        # Read last 100 lines to check for recent activity
                        lines = f.readlines()[-100:]
                        
                    cutoff_time = now - timedelta(hours=1)
                    
                    for line in reversed(lines):
                        try:
                            log_entry = json.loads(line.strip())
                            log_timestamp_str = log_entry.get('timestamp', '')
                            if log_timestamp_str:
                                # Parse timestamp
                                log_timestamp = datetime.fromisoformat(log_timestamp_str.replace('Z', '+00:00'))
                                # Convert to local time for comparison
                                if log_timestamp.tzinfo:
                                    log_timestamp = log_timestamp.replace(tzinfo=None)
                                
                                if log_timestamp > cutoff_time:
                                    # Look for parsing-related activity (exclude monitoring system logs)
                                    message = log_entry.get('message', '').lower()
                                    logger_name = log_entry.get('logger', '').lower()
                                    
                                    # Skip monitoring system logs
                                    if 'monitoring.' in logger_name:
                                        continue
                                    
                                    # Look for actual parsing activity
                                    parsing_keywords = ['crawl', 'parsing', 'processing article', 'firecrawl', 'unified_crawl', 'main.py']
                                    if any(keyword in message or keyword in logger_name for keyword in parsing_keywords):
                                        return True
                                else:
                                    # Older than 1 hour, stop checking
                                    break
                        except (json.JSONDecodeError, ValueError, TypeError):
                            continue
                            
                except (OSError, IOError):
                    pass
            
            # Alternative check: look for any recent articles in database within last hour
            try:
                import sqlite3
                
                db_path = Path(__file__).parent.parent / 'data' / 'ainews.db'
                if db_path.exists():
                    conn = sqlite3.connect(str(db_path))
                    cursor = conn.cursor()
                    
                    # Check for articles created/parsed in last hour
                    cutoff_timestamp = (now - timedelta(hours=1)).isoformat()
                    cursor.execute("""
                        SELECT COUNT(*) FROM articles 
                        WHERE created_at > ? OR parsed_at > ?
                    """, (cutoff_timestamp, cutoff_timestamp))
                    
                    count = cursor.fetchone()[0]
                    conn.close()
                    
                    if count > 0:
                        return True
                        
            except Exception:
                pass
            
            # No recent parsing activity found
            return False
            
        except Exception as e:
            self.logger.warning(f"Error checking parsing system activity: {e}")
            # If we can't determine, assume it's active to avoid suppressing legitimate alerts
            return True
    
    def _clear_health_alerts_for_source(self, source_id: str):
        """Clear existing health score alerts for a specific source when parsing is inactive"""
        try:
            alerts_to_remove = []
            
            for alert_key, alert in self.active_alerts.items():
                if (alert.source == f"source:{source_id}" and 
                    hasattr(alert, 'details') and 
                    alert.details and 
                    alert.details.get('rule_id') == 'source_low_health'):
                    alerts_to_remove.append(alert_key)
            
            for alert_key in alerts_to_remove:
                del self.active_alerts[alert_key]
                self.logger.debug(f"Cleared health alert for inactive source {source_id}")
                
        except Exception as e:
            self.logger.warning(f"Error clearing health alerts for source {source_id}: {e}")
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get memory usage statistics"""
        return {
            'active_alerts': len(self.active_alerts),
            'alert_history': len(self.alert_history),
            'alert_cooldowns': len(self.alert_cooldowns),
            'alert_windows': len(self.alert_windows),
            'pending_aggregations': len(self.pending_aggregations),
            'metrics_history': len(self.metrics_history),
            'limits': {
                'max_active_alerts': self._max_active_alerts,
                'max_cooldowns': self._max_cooldowns,
                'max_alert_windows': self._max_alert_windows,
                'max_aggregation_keys': self._max_aggregation_keys,
                'max_pending_per_key': self._max_pending_per_key
            }
        }