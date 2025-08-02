"""
Network Configuration Module
Manages network timeouts, retry logic, and circuit breaker patterns for different source categories
"""
import time
from typing import Dict, Optional, Tuple, Any
from datetime import datetime, timedelta
import asyncio
from centralized_logging import get_logger


class NetworkConfig:
    """Centralized network configuration for AI news parser"""
    
    # Source categories with specific timeout requirements
    HEAVY_JS_SITES = [
        'techcrunch', 'techcrunch_ai', 'meta_ai', 'meta_ai_blog', 
        'cohere', 'cohere_blog', 'anthropic', 'openai_blog'
    ]
    
    NEWS_SITES = [
        'bbc_tech', 'reuters_tech', 'theverge', 'wired', 'arstechnica',
        'engadget', 'techreport', 'zdnet', 'cnet', 'mashable'
    ]
    
    ACADEMIC_SITES = [
        'doaj', 'raiclabs', 'arxiv', 'paperswithcode', 'springer',
        'ieee', 'acm', 'nature', 'science', 'plos'
    ]
    
    BLOG_SITES = [
        'huggingface', 'wandb', 'neptune_ai', 'weights_biases',
        'fast_ai', 'distill_pub', 'colah', 'jay_alammar'
    ]
    
    # Timeout configurations (in seconds)
    TIMEOUT_CONFIG = {
        'heavy_js': 180,      # 3 minutes for JavaScript-heavy sites
        'academic': 120,      # 2 minutes for academic sites
        'news': 60,           # 1 minute for news sites
        'blog': 90,           # 1.5 minutes for blog sites
        'default': 30         # 30 seconds default
    }
    
    # Retry configuration
    RETRY_CONFIG = {
        'max_attempts': 3,
        'base_delay': 2.0,
        'backoff_multiplier': 1.5,
        'max_delay': 30.0,
        'timeout_multiplier': 1.5  # Increase timeout on retry
    }
    
    # Circuit breaker configuration
    CIRCUIT_BREAKER_CONFIG = {
        'failure_threshold': 5,      # Failures before opening circuit
        'recovery_timeout': 3600,    # 1 hour recovery period
        'half_open_requests': 1      # Test requests in half-open state
    }
    
    def __init__(self):
        self.logger = get_logger('ai_news_parser.network_config')
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        
    def get_timeout_for_source(self, source_id: str, operation: str = 'default') -> int:
        """
        Get appropriate timeout for a source based on its category
        
        Args:
            source_id: Source identifier
            operation: Type of operation ('metadata', 'content', 'default')
            
        Returns:
            Timeout in seconds
        """
        # Determine source category
        source_lower = source_id.lower()
        
        if any(site in source_lower for site in self.HEAVY_JS_SITES):
            base_timeout = self.TIMEOUT_CONFIG['heavy_js']
        elif any(site in source_lower for site in self.ACADEMIC_SITES):
            base_timeout = self.TIMEOUT_CONFIG['academic']
        elif any(site in source_lower for site in self.NEWS_SITES):
            base_timeout = self.TIMEOUT_CONFIG['news']
        elif any(site in source_lower for site in self.BLOG_SITES):
            base_timeout = self.TIMEOUT_CONFIG['blog']
        else:
            base_timeout = self.TIMEOUT_CONFIG['default']
        
        # Adjust for operation type
        if operation == 'content':
            base_timeout = int(base_timeout * 1.5)  # 50% more time for full content
        elif operation == 'metadata':
            base_timeout = int(base_timeout * 0.7)  # 30% less time for metadata
            
        self.logger.debug(
            f"Timeout configured for {source_id}",
            source_id=source_id,
            operation=operation,
            timeout=base_timeout,
            category=self._get_source_category(source_lower)
        )
        
        return base_timeout
    
    def _get_source_category(self, source_id: str) -> str:
        """Get category name for source"""
        source_lower = source_id.lower()
        
        if any(site in source_lower for site in self.HEAVY_JS_SITES):
            return 'heavy_js'
        elif any(site in source_lower for site in self.ACADEMIC_SITES):
            return 'academic'
        elif any(site in source_lower for site in self.NEWS_SITES):
            return 'news'
        elif any(site in source_lower for site in self.BLOG_SITES):
            return 'blog'
        else:
            return 'default'
    
    def get_retry_config(self, source_id: str, attempt: int, last_error: Optional[Exception] = None) -> Dict[str, Any]:
        """
        Get retry configuration for a specific attempt
        
        Args:
            source_id: Source identifier
            attempt: Current attempt number (0-based)
            last_error: Last exception that occurred
            
        Returns:
            Retry configuration dict
        """
        config = self.RETRY_CONFIG.copy()
        
        # Calculate delay with exponential backoff
        delay = min(
            config['base_delay'] * (config['backoff_multiplier'] ** attempt),
            config['max_delay']
        )
        
        # Check for specific error types
        if last_error:
            error_str = str(last_error).lower()
            
            # Network disconnection - wait longer
            if 'err_internet_disconnected' in error_str or 'connection' in error_str:
                delay = max(delay, 5.0)  # Minimum 5 seconds for connection issues
                
            # Rate limiting - check for Retry-After header
            elif '429' in error_str or 'rate limit' in error_str:
                # If we have retry-after info, use it
                if hasattr(last_error, 'response') and hasattr(last_error.response, 'headers'):
                    retry_after = last_error.response.headers.get('Retry-After')
                    if retry_after:
                        try:
                            delay = max(delay, int(retry_after))
                        except ValueError:
                            pass
                            
            # Server errors - moderate delay
            elif any(code in error_str for code in ['500', '502', '503', '504']):
                delay = max(delay, 3.0)
        
        config['retry_delay'] = delay
        config['current_attempt'] = attempt
        
        self.logger.info(
            f"Retry configuration for {source_id}",
            source_id=source_id,
            attempt=attempt + 1,
            max_attempts=config['max_attempts'],
            retry_delay=delay,
            error_type=type(last_error).__name__ if last_error else None
        )
        
        return config
    
    def should_retry(self, source_id: str, attempt: int, error: Exception) -> bool:
        """
        Determine if operation should be retried
        
        Args:
            source_id: Source identifier
            attempt: Current attempt number (0-based)
            error: Exception that occurred
            
        Returns:
            True if should retry, False otherwise
        """
        if attempt >= self.RETRY_CONFIG['max_attempts'] - 1:
            return False
            
        error_str = str(error).lower()
        error_type = type(error).__name__
        
        # Always retry network/connection errors
        network_errors = [
            'timeout', 'connection', 'err_internet_disconnected',
            'err_network_changed', 'err_name_not_resolved',
            'err_connection_refused', 'err_connection_reset'
        ]
        if any(err in error_str for err in network_errors):
            return True
            
        # Always retry server errors
        server_errors = ['500', '502', '503', '504', '429']
        if any(code in error_str for code in server_errors):
            return True
            
        # Retry timeout errors
        if error_type in ['TimeoutError', 'asyncio.TimeoutError', 'aiohttp.ServerTimeoutError']:
            return True
            
        # Don't retry client errors (4xx except 429)
        client_errors = ['400', '401', '403', '404', '405', '406', '410']
        if any(code in error_str for code in client_errors):
            return False
            
        # Default to retry for unknown errors
        return True
    
    def get_circuit_breaker(self, source_id: str) -> 'CircuitBreaker':
        """Get or create circuit breaker for source"""
        if source_id not in self.circuit_breakers:
            self.circuit_breakers[source_id] = CircuitBreaker(
                source_id,
                self.CIRCUIT_BREAKER_CONFIG,
                self.logger
            )
        return self.circuit_breakers[source_id]
    
    def is_source_available(self, source_id: str) -> bool:
        """Check if source is available (circuit not open)"""
        breaker = self.get_circuit_breaker(source_id)
        return breaker.is_available()
    
    def record_success(self, source_id: str):
        """Record successful operation for source"""
        breaker = self.get_circuit_breaker(source_id)
        breaker.record_success()
        
    def record_failure(self, source_id: str, error: Exception):
        """Record failed operation for source"""
        breaker = self.get_circuit_breaker(source_id)
        breaker.record_failure(error)
    
    def get_unavailable_sources(self) -> Dict[str, Dict]:
        """Get list of currently unavailable sources"""
        unavailable = {}
        for source_id, breaker in self.circuit_breakers.items():
            if not breaker.is_available():
                unavailable[source_id] = {
                    'state': breaker.state,
                    'failures': breaker.failure_count,
                    'last_failure': breaker.last_failure_time.isoformat() if breaker.last_failure_time else None,
                    'recovery_time': breaker.recovery_time.isoformat() if breaker.recovery_time else None
                }
        return unavailable


class CircuitBreaker:
    """Circuit breaker implementation for fault tolerance"""
    
    STATES = {
        'CLOSED': 'closed',      # Normal operation
        'OPEN': 'open',          # Failing, rejecting requests
        'HALF_OPEN': 'half_open' # Testing if recovered
    }
    
    def __init__(self, source_id: str, config: Dict, logger):
        self.source_id = source_id
        self.config = config
        self.logger = logger
        
        self.state = self.STATES['CLOSED']
        self.failure_count = 0
        self.last_failure_time: Optional[datetime] = None
        self.recovery_time: Optional[datetime] = None
        self.half_open_requests = 0
        
    def is_available(self) -> bool:
        """Check if circuit allows requests"""
        if self.state == self.STATES['CLOSED']:
            return True
            
        if self.state == self.STATES['OPEN']:
            # Check if recovery time has passed
            if datetime.now() >= self.recovery_time:
                self._transition_to_half_open()
                return True
            return False
            
        if self.state == self.STATES['HALF_OPEN']:
            # Allow limited requests in half-open state
            return self.half_open_requests < self.config['half_open_requests']
            
        return False
    
    def record_success(self):
        """Record successful operation"""
        if self.state == self.STATES['HALF_OPEN']:
            self._transition_to_closed()
        elif self.state == self.STATES['CLOSED']:
            # Reset failure count on success
            self.failure_count = 0
            
    def record_failure(self, error: Exception):
        """Record failed operation"""
        self.failure_count += 1
        self.last_failure_time = datetime.now()
        
        if self.state == self.STATES['CLOSED']:
            if self.failure_count >= self.config['failure_threshold']:
                self._transition_to_open()
                
        elif self.state == self.STATES['HALF_OPEN']:
            # Single failure in half-open returns to open
            self._transition_to_open()
            
        self.logger.warning(
            f"Circuit breaker failure recorded for {self.source_id}",
            source_id=self.source_id,
            state=self.state,
            failure_count=self.failure_count,
            error=str(error)
        )
    
    def _transition_to_open(self):
        """Transition to open state"""
        self.state = self.STATES['OPEN']
        self.recovery_time = datetime.now() + timedelta(seconds=self.config['recovery_timeout'])
        
        self.logger.error(
            f"Circuit breaker OPENED for {self.source_id}",
            source_id=self.source_id,
            failure_count=self.failure_count,
            recovery_time=self.recovery_time.isoformat()
        )
        
        # Log to database
        try:
            from database import Database
            db = Database()
            db.log_circuit_breaker_event(
                self.source_id,
                'opened',
                {
                    'failure_count': self.failure_count,
                    'recovery_time': self.recovery_time.isoformat(),
                    'last_failure_time': self.last_failure_time.isoformat() if self.last_failure_time else None
                }
            )
        except Exception as e:
            self.logger.error(f"Failed to log circuit breaker event to DB: {e}")
        
    def _transition_to_half_open(self):
        """Transition to half-open state"""
        self.state = self.STATES['HALF_OPEN']
        self.half_open_requests = 0
        
        self.logger.info(
            f"Circuit breaker HALF-OPEN for {self.source_id}",
            source_id=self.source_id,
            testing_recovery=True
        )
        
        # Log to database
        try:
            from database import Database
            db = Database()
            db.log_circuit_breaker_event(
                self.source_id,
                'half_open',
                {
                    'failure_count': self.failure_count,
                    'testing_recovery': True
                }
            )
        except Exception as e:
            self.logger.error(f"Failed to log circuit breaker event to DB: {e}")
        
    def _transition_to_closed(self):
        """Transition to closed state"""
        self.state = self.STATES['CLOSED']
        self.failure_count = 0
        self.recovery_time = None
        self.half_open_requests = 0
        
        self.logger.info(
            f"Circuit breaker CLOSED for {self.source_id}",
            source_id=self.source_id,
            recovered=True
        )
        
        # Log to database
        try:
            from database import Database
            db = Database()
            db.log_circuit_breaker_event(
                self.source_id,
                'closed',
                {
                    'recovered': True,
                    'failure_count': 0
                }
            )
        except Exception as e:
            self.logger.error(f"Failed to log circuit breaker event to DB: {e}")


# Global instance
network_config = NetworkConfig()