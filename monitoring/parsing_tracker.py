"""
Parsing Progress Tracker for real-time monitoring of parsing operations
"""
import sqlite3
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Callable
from pathlib import Path
import json

try:
    from centralized_logging import get_logger
except ImportError:
    import logging
    def get_logger(name):
        return logging.getLogger(name)

from .database import MonitoringDatabase
from .process_manager import ProcessStatus


class ParsingProgressTracker:
    """
    Tracks real-time progress of parsing operations
    
    Features:
    - Current source being parsed
    - Article count and parsing speed
    - Progress persistence in database
    - WebSocket broadcast integration
    - Visual pipeline representation data
    """
    
    def __init__(self, monitoring_db: MonitoringDatabase):
        self.logger = get_logger('monitoring.parsing_tracker')
        self.monitoring_db = monitoring_db
        
        # Current parsing state
        self._current_state = {
            'parser_pid': None,
            'status': 'idle',
            'current_source': None,
            'current_source_name': None,
            'total_sources': 0,
            'processed_sources': 0,
            'total_articles': 0,
            'start_time': None,
            'last_update': None,
            'articles_per_minute': 0,
            'estimated_completion': None,
            'pipeline_stage': 'idle'  # idle, fetching, parsing, storing, complete
        }
        
        # Performance tracking
        self._source_timings = {}  # source_id -> start_time
        self._article_counts = {}  # source_id -> count
        self._speed_history = []  # List of (timestamp, articles_per_minute)
        self._max_speed_history = 60  # Keep last 60 measurements
        
        # Callbacks for WebSocket updates
        self._update_callbacks: List[Callable[[Dict], None]] = []
        
        # Thread safety
        self._lock = threading.Lock()
        
        # Persistence thread
        self._persist_thread = None
        self._persist_interval = 5  # Save to DB every 5 seconds
        self._running = False
        
        self.logger.info("ParsingProgressTracker initialized")
    
    def register_update_callback(self, callback: Callable[[Dict], None]):
        """Register callback for progress updates"""
        self._update_callbacks.append(callback)
    
    def start(self):
        """Start the progress tracker"""
        self._running = True
        self._persist_thread = threading.Thread(target=self._persist_loop, daemon=True)
        self._persist_thread.start()
        self.logger.info("Progress tracking started")
    
    def stop(self):
        """Stop the progress tracker"""
        self._running = False
        if self._persist_thread:
            self._persist_thread.join(timeout=5)
        self._save_to_database()
        self.logger.info("Progress tracking stopped")
    
    def start_parsing(self, parser_pid: int, total_sources: int):
        """Mark the start of a parsing session"""
        with self._lock:
            self._current_state.update({
                'parser_pid': parser_pid,
                'status': 'running',
                'total_sources': total_sources,
                'processed_sources': 0,
                'total_articles': 0,
                'start_time': datetime.now(),
                'last_update': datetime.now(),
                'pipeline_stage': 'initializing'
            })
            
            # Clear previous session data
            self._source_timings.clear()
            self._article_counts.clear()
            self._speed_history.clear()
        
        self._broadcast_update()
        self._save_to_database()
        
        self.logger.info(f"Started tracking parser PID {parser_pid} with {total_sources} sources")
    
    def update_source(self, source_id: str, source_name: str = None):
        """Update current source being processed"""
        with self._lock:
            # Mark previous source as complete
            if self._current_state['current_source'] and self._current_state['current_source'] != source_id:
                self._complete_source(self._current_state['current_source'])
            
            self._current_state['current_source'] = source_id
            self._current_state['current_source_name'] = source_name or source_id
            self._current_state['pipeline_stage'] = 'fetching'
            self._current_state['last_update'] = datetime.now()
            
            # Track source start time
            self._source_timings[source_id] = datetime.now()
        
        self._broadcast_update()
    
    def update_pipeline_stage(self, stage: str):
        """Update current pipeline stage"""
        valid_stages = ['idle', 'initializing', 'fetching', 'parsing', 'storing', 'complete', 'error']
        if stage not in valid_stages:
            self.logger.warning(f"Invalid pipeline stage: {stage}")
            return
        
        with self._lock:
            self._current_state['pipeline_stage'] = stage
            self._current_state['last_update'] = datetime.now()
        
        self._broadcast_update()
    
    def add_articles(self, source_id: str, article_count: int):
        """Add articles processed for a source"""
        with self._lock:
            # Update article counts
            if source_id not in self._article_counts:
                self._article_counts[source_id] = 0
            self._article_counts[source_id] += article_count
            self._current_state['total_articles'] += article_count
            self._current_state['last_update'] = datetime.now()
            
            # Update parsing speed
            self._update_parsing_speed()
        
        self._broadcast_update()
    
    def complete_source(self, source_id: str, success: bool = True):
        """Mark a source as completed"""
        with self._lock:
            self._complete_source(source_id)
            self._current_state['pipeline_stage'] = 'idle' if success else 'error'
        
        self._broadcast_update()
        self._save_to_database()
    
    def complete_parsing(self):
        """Mark parsing session as complete"""
        with self._lock:
            self._current_state['status'] = 'complete'
            self._current_state['pipeline_stage'] = 'complete'
            self._current_state['current_source'] = None
            self._current_state['estimated_completion'] = None
            self._current_state['last_update'] = datetime.now()
        
        self._broadcast_update()
        self._save_to_database()
        
        total_time = (datetime.now() - self._current_state['start_time']).total_seconds() / 60
        self.logger.info(
            f"Parsing complete: {self._current_state['processed_sources']} sources, "
            f"{self._current_state['total_articles']} articles in {total_time:.1f} minutes"
        )
    
    def pause_parsing(self):
        """Mark parsing as paused"""
        with self._lock:
            self._current_state['status'] = 'paused'
            self._current_state['pipeline_stage'] = 'paused'
        
        self._broadcast_update()
        self._save_to_database()
    
    def resume_parsing(self):
        """Mark parsing as resumed"""
        with self._lock:
            self._current_state['status'] = 'running'
            self._current_state['pipeline_stage'] = 'fetching'
        
        self._broadcast_update()
    
    def error_parsing(self, error_message: str):
        """Mark parsing as errored"""
        with self._lock:
            self._current_state['status'] = 'error'
            self._current_state['pipeline_stage'] = 'error'
            self._current_state['error_message'] = error_message
        
        self._broadcast_update()
        self._save_to_database()
    
    def get_current_state(self) -> Dict[str, Any]:
        """Get current parsing state"""
        with self._lock:
            state = self._current_state.copy()
            
            # Add calculated fields
            if state['start_time']:
                elapsed = (datetime.now() - state['start_time']).total_seconds()
                state['elapsed_minutes'] = elapsed / 60
                
                # Progress percentage
                if state['total_sources'] > 0:
                    state['progress_percent'] = (state['processed_sources'] / state['total_sources']) * 100
                else:
                    state['progress_percent'] = 0
                
                # Pipeline visualization data
                state['pipeline_data'] = self._get_pipeline_visualization()
            
            return state
    
    def get_source_stats(self) -> Dict[str, Any]:
        """Get statistics for all processed sources"""
        with self._lock:
            stats = []
            for source_id, article_count in self._article_counts.items():
                if source_id in self._source_timings:
                    duration = (datetime.now() - self._source_timings[source_id]).total_seconds()
                    stats.append({
                        'source_id': source_id,
                        'articles': article_count,
                        'duration_seconds': duration,
                        'articles_per_minute': (article_count / duration * 60) if duration > 0 else 0
                    })
            
            return {
                'sources': stats,
                'total_sources': len(stats),
                'total_articles': sum(s['articles'] for s in stats),
                'avg_articles_per_source': sum(s['articles'] for s in stats) / len(stats) if stats else 0
            }
    
    def _complete_source(self, source_id: str):
        """Internal method to mark a source as complete"""
        self._current_state['processed_sources'] += 1
        
        # Calculate estimated completion time
        if self._current_state['processed_sources'] > 0 and self._current_state['total_sources'] > 0:
            elapsed = (datetime.now() - self._current_state['start_time']).total_seconds()
            avg_time_per_source = elapsed / self._current_state['processed_sources']
            remaining_sources = self._current_state['total_sources'] - self._current_state['processed_sources']
            estimated_remaining = avg_time_per_source * remaining_sources
            self._current_state['estimated_completion'] = datetime.now() + timedelta(seconds=estimated_remaining)
    
    def _update_parsing_speed(self):
        """Update parsing speed calculation"""
        if not self._current_state['start_time']:
            return
        
        elapsed_minutes = (datetime.now() - self._current_state['start_time']).total_seconds() / 60
        if elapsed_minutes > 0:
            speed = self._current_state['total_articles'] / elapsed_minutes
            self._current_state['articles_per_minute'] = speed
            
            # Update speed history
            self._speed_history.append((datetime.now(), speed))
            if len(self._speed_history) > self._max_speed_history:
                self._speed_history.pop(0)
    
    def _get_pipeline_visualization(self) -> Dict[str, Any]:
        """Generate pipeline visualization data"""
        stages = ['fetching', 'parsing', 'storing']
        current_stage = self._current_state['pipeline_stage']
        
        pipeline_data = {
            'stages': []
        }
        
        for stage in stages:
            if current_stage == 'idle' or current_stage == 'initializing':
                status = 'pending'
            elif stage == current_stage:
                status = 'active'
            elif stages.index(stage) < stages.index(current_stage) if current_stage in stages else False:
                status = 'complete'
            else:
                status = 'pending'
            
            pipeline_data['stages'].append({
                'name': stage.capitalize(),
                'status': status
            })
        
        # Add current source info
        if self._current_state['current_source']:
            pipeline_data['current_item'] = {
                'id': self._current_state['current_source'],
                'name': self._current_state['current_source_name'],
                'articles': self._article_counts.get(self._current_state['current_source'], 0)
            }
        
        return pipeline_data
    
    def _broadcast_update(self):
        """Broadcast update to all registered callbacks"""
        state = self.get_current_state()
        for callback in self._update_callbacks:
            try:
                callback(state)
            except Exception as e:
                self.logger.error(f"Error in update callback: {e}")
    
    def _persist_loop(self):
        """Background thread to persist state to database"""
        while self._running:
            try:
                time.sleep(self._persist_interval)
                self._save_to_database()
            except Exception as e:
                self.logger.error(f"Error in persist loop: {e}")
    
    def _save_to_database(self):
        """Save current progress to database"""
        try:
            with self._lock:
                if not self._current_state['parser_pid']:
                    return
                
                state = self._current_state.copy()
            
            with sqlite3.connect(self.monitoring_db.db_path) as conn:
                cursor = conn.cursor()
                
                # Check if record exists
                cursor.execute(
                    "SELECT id FROM parsing_progress WHERE parser_pid = ? ORDER BY timestamp DESC LIMIT 1",
                    (state['parser_pid'],)
                )
                existing = cursor.fetchone()
                
                if existing:
                    # Update existing record
                    cursor.execute("""
                        UPDATE parsing_progress SET
                            status = ?,
                            current_source = ?,
                            total_sources = ?,
                            processed_sources = ?,
                            total_articles = ?,
                            progress_percent = ?,
                            estimated_completion = ?,
                            last_update = ?
                        WHERE id = ?
                    """, (
                        state['status'],
                        state['current_source'],
                        state['total_sources'],
                        state['processed_sources'],
                        state['total_articles'],
                        (state['processed_sources'] / state['total_sources'] * 100) if state['total_sources'] > 0 else 0,
                        state.get('estimated_completion'),
                        datetime.now(),
                        existing[0]
                    ))
                else:
                    # Insert new record
                    cursor.execute("""
                        INSERT INTO parsing_progress
                        (parser_pid, status, current_source, total_sources, processed_sources,
                         total_articles, progress_percent, estimated_completion, last_update)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        state['parser_pid'],
                        state['status'],
                        state['current_source'],
                        state['total_sources'],
                        state['processed_sources'],
                        state['total_articles'],
                        (state['processed_sources'] / state['total_sources'] * 100) if state['total_sources'] > 0 else 0,
                        state.get('estimated_completion'),
                        datetime.now()
                    ))
                
                conn.commit()
                
        except Exception as e:
            self.logger.error(f"Error saving progress to database: {e}")
    
    def load_from_database(self, parser_pid: int) -> bool:
        """Load progress state from database for a given PID"""
        try:
            with sqlite3.connect(self.monitoring_db.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT status, current_source, total_sources, processed_sources,
                           total_articles, estimated_completion, timestamp, last_update
                    FROM parsing_progress
                    WHERE parser_pid = ?
                    ORDER BY timestamp DESC
                    LIMIT 1
                """, (parser_pid,))
                
                row = cursor.fetchone()
                if row:
                    with self._lock:
                        self._current_state.update({
                            'parser_pid': parser_pid,
                            'status': row[0],
                            'current_source': row[1],
                            'total_sources': row[2],
                            'processed_sources': row[3],
                            'total_articles': row[4],
                            'estimated_completion': row[5],
                            'start_time': row[6],
                            'last_update': row[7]
                        })
                    
                    self.logger.info(f"Loaded progress state for PID {parser_pid}")
                    return True
                
        except Exception as e:
            self.logger.error(f"Error loading progress from database: {e}")
        
        return False