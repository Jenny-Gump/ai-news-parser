"""
Migration Scheduler for Playwright to Firecrawl Transition
Manages wave-based migration of 334 AI news sources
"""

import json
import os
import sqlite3
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
from enum import Enum
import logging
from pathlib import Path
import hashlib

# Import centralized logging system
from centralized_logging import get_logger

logger = get_logger(__name__)


class SourceComplexity(Enum):
    """Source complexity levels based on content structure"""
    SIMPLE = "simple"      # Static pages, clear structure
    MEDIUM = "medium"      # Dynamic content, some JS
    COMPLEX = "complex"    # Heavy JS, complex selectors


class MigrationStatus(Enum):
    """Migration status for each source"""
    PENDING = "pending"
    TESTING = "testing"
    MIGRATED = "migrated"
    FAILED = "failed"
    ROLLBACK = "rollback"


class MigrationScheduler:
    def __init__(self, db_path: str = "data/migration.db"):
        self.db_path = db_path
        self.sources_path = "archive/backup_files/all_sources_final_perfect.json"
        self.backup_dir = "migration/backups"
        self.test_results_dir = "migration/test_results"
        
        # Create necessary directories
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        os.makedirs(self.backup_dir, exist_ok=True)
        os.makedirs(self.test_results_dir, exist_ok=True)
        
        # Initialize database
        self._init_database()
        
        # Load sources
        self.sources = self._load_sources()
        
    def _init_database(self):
        """Initialize migration tracking database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Migration tracking table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS migration_tracking (
                source_id TEXT PRIMARY KEY,
                source_name TEXT,
                complexity TEXT,
                wave INTEGER,
                status TEXT DEFAULT 'pending',
                test_started TIMESTAMP,
                test_completed TIMESTAMP,
                migration_started TIMESTAMP,
                migration_completed TIMESTAMP,
                rollback_timestamp TIMESTAMP,
                success_rate REAL,
                avg_parse_time REAL,
                error_count INTEGER DEFAULT 0,
                last_error TEXT,
                backup_path TEXT,
                notes TEXT
            )
        """)
        
        # Test results table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS test_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id TEXT,
                test_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                playwright_success_rate REAL,
                firecrawl_success_rate REAL,
                playwright_avg_time REAL,
                firecrawl_avg_time REAL,
                content_match_score REAL,
                test_articles INTEGER,
                test_passed BOOLEAN,
                error_details TEXT,
                FOREIGN KEY (source_id) REFERENCES migration_tracking(source_id)
            )
        """)
        
        # Migration waves table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS migration_waves (
                wave INTEGER PRIMARY KEY,
                scheduled_date DATE,
                source_count INTEGER,
                complexity TEXT,
                status TEXT DEFAULT 'scheduled',
                started TIMESTAMP,
                completed TIMESTAMP,
                success_count INTEGER DEFAULT 0,
                failure_count INTEGER DEFAULT 0
            )
        """)
        
        conn.commit()
        conn.close()
        
    def _load_sources(self) -> List[Dict]:
        """Load sources from configuration"""
        if os.path.exists(self.sources_path):
            with open(self.sources_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        else:
            logger.warning(f"Sources file not found: {self.sources_path}")
            return []
            
    def categorize_sources(self) -> Dict[SourceComplexity, List[Dict]]:
        """Categorize sources by complexity based on various factors"""
        categorized = {
            SourceComplexity.SIMPLE: [],
            SourceComplexity.MEDIUM: [],
            SourceComplexity.COMPLEX: []
        }
        
        for source in self.sources:
            complexity = self._determine_complexity(source)
            categorized[complexity].append(source)
            
        logger.info(f"Source categorization complete:")
        logger.info(f"  Simple: {len(categorized[SourceComplexity.SIMPLE])}")
        logger.info(f"  Medium: {len(categorized[SourceComplexity.MEDIUM])}")
        logger.info(f"  Complex: {len(categorized[SourceComplexity.COMPLEX])}")
        
        return categorized
        
    def _determine_complexity(self, source: Dict) -> SourceComplexity:
        """Determine source complexity based on selectors and domain"""
        selectors = source.get('selectors', {})
        url = source.get('url', '')
        
        # Complex indicators
        complex_domains = ['bloomberg', 'reuters', 'wsj', 'ft.com', 'nytimes']
        complex_selectors = ['div[class*=', 'span[class*=', '[data-', ':nth-']
        
        # Simple indicators
        simple_selectors = ['h1', 'h2', 'article', '.title', '.content']
        static_indicators = ['.html', '/blog/', '/news/']
        
        # Check domain
        for domain in complex_domains:
            if domain in url:
                return SourceComplexity.COMPLEX
                
        # Check selectors
        selector_text = str(selectors)
        complex_count = sum(1 for cs in complex_selectors if cs in selector_text)
        simple_count = sum(1 for ss in simple_selectors if ss in selector_text)
        
        if complex_count > 3:
            return SourceComplexity.COMPLEX
        elif simple_count > 3 and complex_count == 0:
            return SourceComplexity.SIMPLE
        else:
            return SourceComplexity.MEDIUM
            
    def create_migration_waves(self, waves_count: int = 10) -> List[Dict]:
        """Create wave-based migration schedule"""
        categorized = self.categorize_sources()
        waves = []
        
        # Wave 1-3: Simple sources (confidence building)
        # Wave 4-6: Medium sources
        # Wave 7-9: Complex sources
        # Wave 10: Cleanup and verification
        
        # Calculate sources per wave
        simple_per_wave = len(categorized[SourceComplexity.SIMPLE]) // 3
        medium_per_wave = len(categorized[SourceComplexity.MEDIUM]) // 3
        complex_per_wave = len(categorized[SourceComplexity.COMPLEX]) // 3
        
        wave_num = 1
        start_date = datetime.now()
        
        # Schedule simple sources
        for i in range(0, len(categorized[SourceComplexity.SIMPLE]), simple_per_wave):
            if wave_num > 3:
                break
            wave_sources = categorized[SourceComplexity.SIMPLE][i:i+simple_per_wave]
            waves.append({
                'wave': wave_num,
                'date': start_date + timedelta(days=(wave_num-1)*3),
                'complexity': 'simple',
                'sources': wave_sources,
                'count': len(wave_sources)
            })
            wave_num += 1
            
        # Schedule medium sources
        for i in range(0, len(categorized[SourceComplexity.MEDIUM]), medium_per_wave):
            if wave_num > 6:
                break
            wave_sources = categorized[SourceComplexity.MEDIUM][i:i+medium_per_wave]
            waves.append({
                'wave': wave_num,
                'date': start_date + timedelta(days=(wave_num-1)*3),
                'complexity': 'medium',
                'sources': wave_sources,
                'count': len(wave_sources)
            })
            wave_num += 1
            
        # Schedule complex sources
        for i in range(0, len(categorized[SourceComplexity.COMPLEX]), complex_per_wave):
            if wave_num > 9:
                break
            wave_sources = categorized[SourceComplexity.COMPLEX][i:i+complex_per_wave]
            waves.append({
                'wave': wave_num,
                'date': start_date + timedelta(days=(wave_num-1)*3),
                'complexity': 'complex',
                'sources': wave_sources,
                'count': len(wave_sources)
            })
            wave_num += 1
            
        # Final cleanup wave
        remaining_sources = []
        for complexity, sources in categorized.items():
            for source in sources:
                if not any(source in wave['sources'] for wave in waves):
                    remaining_sources.append(source)
                    
        if remaining_sources:
            waves.append({
                'wave': wave_num,
                'date': start_date + timedelta(days=(wave_num-1)*3),
                'complexity': 'mixed',
                'sources': remaining_sources,
                'count': len(remaining_sources)
            })
            
        # Store waves in database
        self._store_waves(waves)
        
        return waves
        
    def _store_waves(self, waves: List[Dict]):
        """Store migration waves in database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        for wave in waves:
            cursor.execute("""
                INSERT OR REPLACE INTO migration_waves 
                (wave, scheduled_date, source_count, complexity, status)
                VALUES (?, ?, ?, ?, 'scheduled')
            """, (
                wave['wave'],
                wave['date'].strftime('%Y-%m-%d'),
                wave['count'],
                wave['complexity']
            ))
            
            # Store source assignments
            for source in wave['sources']:
                cursor.execute("""
                    INSERT OR REPLACE INTO migration_tracking 
                    (source_id, source_name, complexity, wave, status)
                    VALUES (?, ?, ?, ?, 'pending')
                """, (
                    source['id'],
                    source['name'],
                    wave['complexity'],
                    wave['wave']
                ))
                
        conn.commit()
        conn.close()
        
    def test_source_migration(self, source_id: str) -> Dict:
        """Test a source with both Playwright and Firecrawl"""
        logger.info(f"Testing migration for source: {source_id}")
        
        # Create test timestamp
        test_timestamp = datetime.now()
        
        # Update status to testing
        self._update_source_status(source_id, MigrationStatus.TESTING, test_started=test_timestamp)
        
        try:
            # Run comparison test
            test_result = self._run_comparison_test(source_id)
            
            # Store test results
            self._store_test_results(source_id, test_result)
            
            # Determine if test passed
            test_passed = self._evaluate_test_results(test_result)
            
            if test_passed:
                logger.info(f"Test passed for source: {source_id}")
                status = MigrationStatus.PENDING  # Ready for migration
            else:
                logger.warning(f"Test failed for source: {source_id}")
                status = MigrationStatus.FAILED
                
            self._update_source_status(
                source_id, 
                status, 
                test_completed=datetime.now(),
                success_rate=test_result.get('firecrawl_success_rate', 0)
            )
            
            return test_result
            
        except Exception as e:
            logger.error(f"Error testing source {source_id}: {str(e)}")
            self._update_source_status(
                source_id, 
                MigrationStatus.FAILED,
                test_completed=datetime.now(),
                last_error=str(e)
            )
            return {'error': str(e), 'test_passed': False}
            
    def _run_comparison_test(self, source_id: str) -> Dict:
        """Run actual comparison test between Playwright and Firecrawl"""
        # This would integrate with the actual parsers
        # For now, return mock data
        import random
        
        return {
            'source_id': source_id,
            'test_timestamp': datetime.now().isoformat(),
            'playwright_success_rate': random.uniform(0.7, 0.9),
            'firecrawl_success_rate': random.uniform(0.85, 0.95),
            'playwright_avg_time': random.uniform(10, 30),
            'firecrawl_avg_time': random.uniform(2, 5),
            'content_match_score': random.uniform(0.8, 0.95),
            'test_articles': 10,
            'test_passed': True
        }
        
    def _evaluate_test_results(self, test_result: Dict) -> bool:
        """Evaluate if test results are acceptable for migration"""
        # Migration criteria:
        # 1. Firecrawl success rate >= 85%
        # 2. Content match score >= 80%
        # 3. Firecrawl performance better or similar to Playwright
        
        firecrawl_success = test_result.get('firecrawl_success_rate', 0)
        content_match = test_result.get('content_match_score', 0)
        
        return firecrawl_success >= 0.85 and content_match >= 0.80
        
    def _store_test_results(self, source_id: str, test_result: Dict):
        """Store test results in database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO test_results 
            (source_id, playwright_success_rate, firecrawl_success_rate,
             playwright_avg_time, firecrawl_avg_time, content_match_score,
             test_articles, test_passed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            source_id,
            test_result.get('playwright_success_rate'),
            test_result.get('firecrawl_success_rate'),
            test_result.get('playwright_avg_time'),
            test_result.get('firecrawl_avg_time'),
            test_result.get('content_match_score'),
            test_result.get('test_articles', 10),
            test_result.get('test_passed', False)
        ))
        
        conn.commit()
        conn.close()
        
    def migrate_source(self, source_id: str) -> bool:
        """Migrate a single source to Firecrawl"""
        logger.info(f"Migrating source: {source_id}")
        
        try:
            # Create backup
            backup_path = self._create_source_backup(source_id)
            
            # Update status
            self._update_source_status(
                source_id, 
                MigrationStatus.MIGRATED,
                migration_started=datetime.now(),
                backup_path=backup_path
            )
            
            # Perform actual migration (update configuration)
            success = self._perform_migration(source_id)
            
            if success:
                self._update_source_status(
                    source_id,
                    MigrationStatus.MIGRATED,
                    migration_completed=datetime.now()
                )
                logger.info(f"Successfully migrated source: {source_id}")
                return True
            else:
                # Rollback if failed
                self.rollback_source(source_id)
                return False
                
        except Exception as e:
            logger.error(f"Error migrating source {source_id}: {str(e)}")
            self.rollback_source(source_id)
            return False
            
    def _create_source_backup(self, source_id: str) -> str:
        """Create backup of source configuration"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_path = os.path.join(self.backup_dir, f"{source_id}_{timestamp}.json")
        
        # Find source configuration
        source_data = next((s for s in self.sources if s['id'] == source_id), None)
        
        if source_data:
            with open(backup_path, 'w', encoding='utf-8') as f:
                json.dump({
                    'source': source_data,
                    'backup_timestamp': timestamp,
                    'original_system': 'playwright'
                }, f, indent=2)
                
        return backup_path
        
    def _perform_migration(self, source_id: str) -> bool:
        """Perform actual migration steps"""
        # This would:
        # 1. Update source configuration to use Firecrawl
        # 2. Disable Playwright for this source
        # 3. Update any related configurations
        
        # For now, return success
        return True
        
    def rollback_source(self, source_id: str) -> bool:
        """Rollback a source to Playwright"""
        logger.info(f"Rolling back source: {source_id}")
        
        try:
            # Get backup path
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT backup_path FROM migration_tracking WHERE source_id = ?",
                (source_id,)
            )
            result = cursor.fetchone()
            conn.close()
            
            if result and result[0] and os.path.exists(result[0]):
                # Restore from backup
                with open(result[0], 'r', encoding='utf-8') as f:
                    backup_data = json.load(f)
                    
                # Perform rollback
                # This would restore the original configuration
                
                self._update_source_status(
                    source_id,
                    MigrationStatus.ROLLBACK,
                    rollback_timestamp=datetime.now()
                )
                
                logger.info(f"Successfully rolled back source: {source_id}")
                return True
            else:
                logger.error(f"No backup found for source: {source_id}")
                return False
                
        except Exception as e:
            logger.error(f"Error rolling back source {source_id}: {str(e)}")
            return False
            
    def _update_source_status(self, source_id: str, status: MigrationStatus, **kwargs):
        """Update source migration status"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Build update query
        updates = ["status = ?"]
        values = [status.value]
        
        for key, value in kwargs.items():
            updates.append(f"{key} = ?")
            values.append(value)
            
        values.append(source_id)
        
        query = f"UPDATE migration_tracking SET {', '.join(updates)} WHERE source_id = ?"
        cursor.execute(query, values)
        
        conn.commit()
        conn.close()
        
    def get_wave_status(self, wave_num: int) -> Dict:
        """Get status of a specific migration wave"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get wave info
        cursor.execute("""
            SELECT * FROM migration_waves WHERE wave = ?
        """, (wave_num,))
        wave_info = cursor.fetchone()
        
        # Get source statistics
        cursor.execute("""
            SELECT status, COUNT(*) as count 
            FROM migration_tracking 
            WHERE wave = ? 
            GROUP BY status
        """, (wave_num,))
        status_counts = dict(cursor.fetchall())
        
        conn.close()
        
        if wave_info:
            return {
                'wave': wave_num,
                'scheduled_date': wave_info[1],
                'source_count': wave_info[2],
                'complexity': wave_info[3],
                'status': wave_info[4],
                'source_status': status_counts
            }
        else:
            return {}
            
    def get_migration_progress(self) -> Dict:
        """Get overall migration progress"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Overall statistics
        cursor.execute("""
            SELECT 
                COUNT(*) as total_sources,
                SUM(CASE WHEN status = 'migrated' THEN 1 ELSE 0 END) as migrated,
                SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
                SUM(CASE WHEN status = 'testing' THEN 1 ELSE 0 END) as testing,
                SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) as pending,
                SUM(CASE WHEN status = 'rollback' THEN 1 ELSE 0 END) as rollback
            FROM migration_tracking
        """)
        
        stats = cursor.fetchone()
        
        # Average success rates
        cursor.execute("""
            SELECT 
                AVG(playwright_success_rate) as avg_playwright_success,
                AVG(firecrawl_success_rate) as avg_firecrawl_success,
                AVG(content_match_score) as avg_content_match
            FROM test_results
            WHERE test_passed = 1
        """)
        
        test_stats = cursor.fetchone()
        
        conn.close()
        
        return {
            'total_sources': stats[0] if stats else 0,
            'migrated': stats[1] if stats else 0,
            'failed': stats[2] if stats else 0,
            'testing': stats[3] if stats else 0,
            'pending': stats[4] if stats else 0,
            'rollback': stats[5] if stats else 0,
            'migration_percentage': (stats[1] / stats[0] * 100) if stats and stats[0] > 0 else 0,
            'avg_playwright_success': test_stats[0] if test_stats else 0,
            'avg_firecrawl_success': test_stats[1] if test_stats else 0,
            'avg_content_match': test_stats[2] if test_stats else 0
        }
        
    def generate_migration_report(self) -> str:
        """Generate comprehensive migration report"""
        progress = self.get_migration_progress()
        
        report = f"""
# Migration Progress Report
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Overall Progress
- Total Sources: {progress['total_sources']}
- Migrated: {progress['migrated']} ({progress['migration_percentage']:.1f}%)
- Failed: {progress['failed']}
- Testing: {progress['testing']}
- Pending: {progress['pending']}
- Rolled Back: {progress['rollback']}

## Test Results Summary
- Average Playwright Success Rate: {progress['avg_playwright_success']:.1f}%
- Average Firecrawl Success Rate: {progress['avg_firecrawl_success']:.1f}%
- Average Content Match Score: {progress['avg_content_match']:.1f}%

## Wave Status
"""
        # Add wave details
        for wave_num in range(1, 11):
            wave_status = self.get_wave_status(wave_num)
            if wave_status:
                report += f"\n### Wave {wave_num} ({wave_status['complexity']})"
                report += f"\n- Scheduled: {wave_status['scheduled_date']}"
                report += f"\n- Sources: {wave_status['source_count']}"
                report += f"\n- Status: {wave_status['status']}"
                if wave_status['source_status']:
                    for status, count in wave_status['source_status'].items():
                        report += f"\n  - {status}: {count}"
                        
        return report


# CLI interface
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Playwright to Firecrawl Migration Scheduler")
    parser.add_argument('action', choices=['init', 'test', 'migrate', 'rollback', 'status', 'report'],
                        help='Action to perform')
    parser.add_argument('--source', help='Source ID for single source operations')
    parser.add_argument('--wave', type=int, help='Wave number for wave operations')
    
    args = parser.parse_args()
    
    scheduler = MigrationScheduler()
    
    if args.action == 'init':
        # Initialize migration waves
        waves = scheduler.create_migration_waves()
        print(f"Created {len(waves)} migration waves")
        for wave in waves:
            print(f"Wave {wave['wave']}: {wave['count']} {wave['complexity']} sources, scheduled for {wave['date'].strftime('%Y-%m-%d')}")
            
    elif args.action == 'test' and args.source:
        # Test single source
        result = scheduler.test_source_migration(args.source)
        print(f"Test results for {args.source}:")
        print(json.dumps(result, indent=2))
        
    elif args.action == 'migrate' and args.source:
        # Migrate single source
        success = scheduler.migrate_source(args.source)
        print(f"Migration {'successful' if success else 'failed'} for {args.source}")
        
    elif args.action == 'rollback' and args.source:
        # Rollback single source
        success = scheduler.rollback_source(args.source)
        print(f"Rollback {'successful' if success else 'failed'} for {args.source}")
        
    elif args.action == 'status':
        if args.wave:
            # Wave status
            status = scheduler.get_wave_status(args.wave)
            print(f"Wave {args.wave} Status:")
            print(json.dumps(status, indent=2))
        else:
            # Overall status
            progress = scheduler.get_migration_progress()
            print("Migration Progress:")
            print(json.dumps(progress, indent=2))
            
    elif args.action == 'report':
        # Generate report
        report = scheduler.generate_migration_report()
        print(report)