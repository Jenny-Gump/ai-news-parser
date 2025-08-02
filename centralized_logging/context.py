"""
Async-compatible logging context management

Provides context managers and utilities for maintaining logging context
across operations, including source IDs, article IDs, and operation tracking.
Uses contextvars instead of threading.local for async compatibility.
"""

import contextvars
import uuid
from contextlib import contextmanager
from typing import Dict, Any, Optional, List
from datetime import datetime
import time


class LogContext:
    """Async-safe logging context manager using contextvars"""
    
    # Use contextvars instead of threading.local for async compatibility
    _context_var: contextvars.ContextVar[Dict[str, Any]] = contextvars.ContextVar(
        'log_context', 
        default={}
    )
    
    @classmethod
    def get_context(cls) -> Dict[str, Any]:
        """Get the current context"""
        return cls._context_var.get().copy()
    
    @classmethod
    def set_context(cls, **kwargs):
        """Set context values"""
        context = cls.get_context()
        context.update(kwargs)
        cls._context_var.set(context)
    
    @classmethod
    def clear_context(cls):
        """Clear the current context"""
        cls._context_var.set({})
    
    @classmethod
    def remove_from_context(cls, *keys):
        """Remove specific keys from context"""
        context = cls.get_context()
        for key in keys:
            context.pop(key, None)
        cls._context_var.set(context)
    
    @classmethod
    @contextmanager
    def operation(cls, operation_name: str, **extra_context):
        """
        Context manager for tracking operations
        
        Args:
            operation_name: Name of the operation
            **extra_context: Additional context to include
        """
        operation_id = str(uuid.uuid4())[:8]
        start_time = time.time()
        
        # Save current context
        token = cls._context_var.set(cls.get_context())
        
        # Set operation context
        cls.set_context(
            operation=operation_name,
            operation_id=operation_id,
            operation_start=datetime.utcnow().isoformat(),
            **extra_context
        )
        
        try:
            yield operation_id
        finally:
            # Calculate duration
            duration = time.time() - start_time
            
            # Add completion context
            cls.set_context(
                operation_duration=duration,
                operation_end=datetime.utcnow().isoformat()
            )
            
            # Restore original context
            cls._context_var.reset(token)
    
    @classmethod
    @contextmanager
    def source(cls, source_id: str, source_name: Optional[str] = None):
        """
        Context manager for source-specific operations
        
        Args:
            source_id: ID of the news source
            source_name: Optional human-readable source name
        """
        # Save current context
        token = cls._context_var.set(cls.get_context())
        
        context_data = {'source_id': source_id}
        if source_name:
            context_data['source_name'] = source_name
        
        cls.set_context(**context_data)
        
        try:
            yield
        finally:
            # Restore original context
            cls._context_var.reset(token)
    
    @classmethod
    @contextmanager
    def article(cls, article_id: Optional[str] = None, article_url: Optional[str] = None,
                article_title: Optional[str] = None):
        """
        Context manager for article-specific operations
        
        Args:
            article_id: ID of the article
            article_url: URL of the article
            article_title: Title of the article
        """
        # Save current context
        token = cls._context_var.set(cls.get_context())
        
        context_data = {}
        if article_id:
            context_data['article_id'] = article_id
        if article_url:
            context_data['article_url'] = article_url
        if article_title:
            context_data['article_title'] = article_title[:100]  # Truncate long titles
        
        cls.set_context(**context_data)
        
        try:
            yield
        finally:
            # Restore original context
            cls._context_var.reset(token)
    
    @classmethod
    @contextmanager
    def api_call(cls, api_name: str, endpoint: Optional[str] = None,
                 cost: Optional[float] = None):
        """
        Context manager for API calls
        
        Args:
            api_name: Name of the API (e.g., 'firecrawl', 'openai')
            endpoint: Specific endpoint being called
            cost: Estimated cost of the API call
        """
        call_id = str(uuid.uuid4())[:8]
        start_time = time.time()
        
        # Save current context
        token = cls._context_var.set(cls.get_context())
        
        context_data = {
            'api_name': api_name,
            'api_call_id': call_id,
            'api_call_start': datetime.utcnow().isoformat()
        }
        
        if endpoint:
            context_data['api_endpoint'] = endpoint
        if cost is not None:
            context_data['api_estimated_cost'] = cost
        
        cls.set_context(**context_data)
        
        try:
            yield call_id
        finally:
            # Calculate duration
            duration = time.time() - start_time
            
            # Add completion context
            cls.set_context(
                api_call_duration=duration,
                api_call_end=datetime.utcnow().isoformat()
            )
            
            # Restore original context
            cls._context_var.reset(token)
    
    @classmethod
    @contextmanager
    def batch(cls, batch_id: Optional[str] = None, batch_size: Optional[int] = None,
              batch_type: Optional[str] = None):
        """
        Context manager for batch operations
        
        Args:
            batch_id: ID of the batch
            batch_size: Number of items in batch
            batch_type: Type of batch operation
        """
        if batch_id is None:
            batch_id = str(uuid.uuid4())[:8]
        
        # Save current context
        token = cls._context_var.set(cls.get_context())
        
        context_data = {'batch_id': batch_id}
        if batch_size is not None:
            context_data['batch_size'] = batch_size
        if batch_type:
            context_data['batch_type'] = batch_type
        
        cls.set_context(**context_data)
        
        try:
            yield batch_id
        finally:
            # Restore original context
            cls._context_var.reset(token)
    
    @classmethod
    def add_error_context(cls, error: Exception, **extra_context):
        """
        Add error-specific context
        
        Args:
            error: The exception that occurred
            **extra_context: Additional error context
        """
        error_context = {
            'error_type': type(error).__name__,
            'error_message': str(error),
            'error_timestamp': datetime.utcnow().isoformat()
        }
        
        # Add traceback info if available
        if hasattr(error, '__traceback__'):
            import traceback
            error_context['error_traceback'] = traceback.format_tb(error.__traceback__)
        
        error_context.update(extra_context)
        cls.set_context(**error_context)
    
    @classmethod
    def add_performance_context(cls, metrics: Dict[str, Any]):
        """
        Add performance metrics to context
        
        Args:
            metrics: Dictionary of performance metrics
        """
        perf_context = {
            f'perf_{k}': v for k, v in metrics.items()
        }
        cls.set_context(**perf_context)
    
    @classmethod
    def get_correlation_id(cls) -> str:
        """Get or create a correlation ID for request tracking"""
        context = cls.get_context()
        if 'correlation_id' not in context:
            context['correlation_id'] = str(uuid.uuid4())
            cls._context_var.set(context)
        return context['correlation_id']