"""
Simple Circuit Breaker Implementation
Защита от постоянно падающих источников
"""
from datetime import datetime, timedelta
from functools import wraps
from centralized_logging import get_logger
logger = get_logger(__name__)


class CircuitBreaker:
    """Простая реализация circuit breaker"""
    
    def __init__(self, failure_threshold=5, recovery_timeout=300, expected_exception=Exception):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout  # в секундах
        self.expected_exception = expected_exception
        self.failure_count = 0
        self.last_failure_time = None
        self.state = 'CLOSED'  # CLOSED, OPEN, HALF_OPEN
        
    def call(self, func, *args, **kwargs):
        """Вызов функции через circuit breaker"""
        if self.state == 'OPEN':
            if self._should_attempt_reset():
                self.state = 'HALF_OPEN'
            else:
                raise Exception(f"Circuit breaker is OPEN")
                
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except self.expected_exception as e:
            self._on_failure()
            raise e
            
    def _should_attempt_reset(self):
        """Проверяет, пора ли попробовать снова"""
        return (
            self.last_failure_time and
            datetime.now() - self.last_failure_time > timedelta(seconds=self.recovery_timeout)
        )
        
    def _on_success(self):
        """Обработка успешного вызова"""
        self.failure_count = 0
        self.state = 'CLOSED'
        
    def _on_failure(self):
        """Обработка неудачного вызова"""
        self.failure_count += 1
        self.last_failure_time = datetime.now()
        
        if self.failure_count >= self.failure_threshold:
            self.state = 'OPEN'
            logger.warning(f"Circuit breaker opened after {self.failure_count} failures")


# Глобальное хранилище circuit breakers для источников
_circuit_breakers = {}


def circuit_breaker(failure_threshold=5, recovery_timeout=300):
    """
    Декоратор для защиты функций парсинга источников
    
    Args:
        failure_threshold: Количество ошибок до открытия
        recovery_timeout: Время восстановления в секундах
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(source_id, *args, **kwargs):
            # Получаем или создаем circuit breaker для источника
            if source_id not in _circuit_breakers:
                _circuit_breakers[source_id] = CircuitBreaker(
                    failure_threshold=failure_threshold,
                    recovery_timeout=recovery_timeout
                )
                
            breaker = _circuit_breakers[source_id]
            
            try:
                # Вызываем функцию через circuit breaker
                if breaker.state == 'OPEN':
                    if breaker._should_attempt_reset():
                        breaker.state = 'HALF_OPEN'
                        logger.info(f"Circuit breaker for {source_id} is HALF_OPEN, attempting reset")
                    else:
                        logger.warning(f"Circuit breaker for {source_id} is OPEN, skipping")
                        return None
                        
                result = await func(source_id, *args, **kwargs)
                breaker._on_success()
                return result
                
            except Exception as e:
                breaker._on_failure()
                logger.error(f"Circuit breaker recorded failure for {source_id}: {e}")
                
                if breaker.state == 'OPEN':
                    logger.warning(f"Circuit breaker for {source_id} is now OPEN")
                    
                raise e
                
        return wrapper
    return decorator