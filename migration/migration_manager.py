"""
Migration Manager - Central control for Playwright to Firecrawl migration
"""

import os
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import logging

from migration_scheduler import MigrationScheduler
from migration_validator import MigrationValidator
from cleanup_old_code import PlaywrightCleanup

# Import centralized logging system
from centralized_logging import get_logger

logger = get_logger(__name__)


class MigrationManager:
    """Central manager for the entire migration process"""
    
    def __init__(self):
        self.scheduler = MigrationScheduler()
        self.validator = MigrationValidator()
        self.cleanup = PlaywrightCleanup()
        self.status_file = Path("migration/migration_status.json")
        
        # Load or initialize status
        self.status = self._load_status()
        
    def _load_status(self) -> Dict:
        """Load migration status from file"""
        if self.status_file.exists():
            with open(self.status_file, 'r') as f:
                return json.load(f)
        else:
            return {
                'initialized': False,
                'waves_created': False,
                'current_wave': 0,
                'started': None,
                'completed': None,
                'cleanup_done': False
            }
            
    def _save_status(self):
        """Save migration status to file"""
        self.status_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.status_file, 'w') as f:
            json.dump(self.status, f, indent=2)
            
    def initialize_migration(self) -> Dict:
        """Initialize the migration system"""
        logger.info("Initializing migration system...")
        
        # Create migration waves
        waves = self.scheduler.create_migration_waves()
        
        # Update status
        self.status['initialized'] = True
        self.status['waves_created'] = True
        self.status['started'] = datetime.now().isoformat()
        self.status['total_waves'] = len(waves)
        self.status['total_sources'] = sum(w['count'] for w in waves)
        self._save_status()
        
        logger.info(f"Migration initialized with {len(waves)} waves and {self.status['total_sources']} sources")
        
        return {
            'status': 'initialized',
            'waves': len(waves),
            'sources': self.status['total_sources']
        }
        
    def get_current_status(self) -> Dict:
        """Get comprehensive migration status"""
        # Get progress from scheduler
        progress = self.scheduler.get_migration_progress()
        
        # Get current wave status
        current_wave = self.status.get('current_wave', 0)
        wave_status = self.scheduler.get_wave_status(current_wave) if current_wave > 0 else {}
        
        # Calculate days elapsed
        if self.status.get('started'):
            started = datetime.fromisoformat(self.status['started'])
            days_elapsed = (datetime.now() - started).days
        else:
            days_elapsed = 0
            
        return {
            'initialized': self.status.get('initialized', False),
            'current_wave': current_wave,
            'total_waves': self.status.get('total_waves', 10),
            'days_elapsed': days_elapsed,
            'progress': progress,
            'current_wave_status': wave_status,
            'cleanup_done': self.status.get('cleanup_done', False)
        }
        
    def execute_wave(self, wave_num: int) -> Dict:
        """Execute migration for a specific wave"""
        logger.info(f"Executing migration for wave {wave_num}")
        
        # Get sources for this wave
        conn = sqlite3.connect(self.scheduler.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT source_id FROM migration_tracking
            WHERE wave = ? AND status = 'pending'
        """, (wave_num,))
        source_ids = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        results = {
            'wave': wave_num,
            'total_sources': len(source_ids),
            'tested': 0,
            'migrated': 0,
            'failed': 0,
            'rollback': 0
        }
        
        # Test and migrate each source
        for source_id in source_ids:
            try:
                # Test first
                test_result = self.scheduler.test_source_migration(source_id)
                results['tested'] += 1
                
                if test_result.get('test_passed', False):
                    # Migrate if test passed
                    if self.scheduler.migrate_source(source_id):
                        results['migrated'] += 1
                    else:
                        results['failed'] += 1
                else:
                    results['failed'] += 1
                    
            except Exception as e:
                logger.error(f"Error processing source {source_id}: {str(e)}")
                results['failed'] += 1
                
        # Update current wave
        self.status['current_wave'] = wave_num
        self._save_status()
        
        return results
        
    def validate_migration(self) -> Dict:
        """Run comprehensive validation on migrated sources"""
        logger.info("Running migration validation...")
        
        # Get all migrated sources
        conn = sqlite3.connect(self.scheduler.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT source_id FROM migration_tracking
            WHERE status = 'migrated'
        """)
        migrated_sources = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        # Validate in batches
        import asyncio
        batch_size = 10
        all_results = {}
        
        for i in range(0, len(migrated_sources), batch_size):
            batch = migrated_sources[i:i+batch_size]
            batch_results = asyncio.run(self.validator.validate_batch(batch))
            all_results.update(batch_results)
            
        # Calculate summary
        passed = sum(1 for r in all_results.values() if r.passed)
        failed = len(all_results) - passed
        avg_score = sum(r.score for r in all_results.values()) / len(all_results) if all_results else 0
        
        return {
            'total_validated': len(all_results),
            'passed': passed,
            'failed': failed,
            'average_score': avg_score,
            'validation_complete': True
        }
        
    def perform_cleanup(self, dry_run: bool = True) -> Dict:
        """Perform post-migration cleanup"""
        logger.info(f"Performing cleanup (dry_run={dry_run})...")
        
        # Execute cleanup
        cleanup_report = self.cleanup.execute_cleanup(dry_run=dry_run)
        
        if not dry_run:
            self.status['cleanup_done'] = True
            self.status['completed'] = datetime.now().isoformat()
            self._save_status()
            
        return cleanup_report
        
    def generate_final_report(self) -> str:
        """Generate comprehensive final migration report"""
        status = self.get_current_status()
        
        report = f"""
# Playwright to Firecrawl Migration - Final Report
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Migration Summary
- **Start Date**: {self.status.get('started', 'Not started')}
- **End Date**: {self.status.get('completed', 'In progress')}
- **Duration**: {status['days_elapsed']} days
- **Total Sources**: {self.status.get('total_sources', 0)}
- **Total Waves**: {self.status.get('total_waves', 0)}

## Progress Overview
- **Sources Migrated**: {status['progress']['migrated']}
- **Sources Failed**: {status['progress']['failed']}
- **Sources Pending**: {status['progress']['pending']}
- **Migration Rate**: {status['progress']['migration_percentage']:.1f}%

## Performance Comparison
- **Average Playwright Success**: {status['progress']['avg_playwright_success']:.1f}%
- **Average Firecrawl Success**: {status['progress']['avg_firecrawl_success']:.1f}%
- **Content Match Score**: {status['progress']['avg_content_match']:.1f}%

## Cleanup Status
- **Cleanup Completed**: {'Yes' if self.status.get('cleanup_done') else 'No'}

## Recommendations
"""
        # Add recommendations based on results
        if status['progress']['migration_percentage'] < 90:
            report += "\n- Complete remaining source migrations"
            
        if status['progress']['failed'] > 10:
            report += "\n- Investigate and retry failed sources"
            
        if not self.status.get('cleanup_done'):
            report += "\n- Execute post-migration cleanup"
            
        # Add wave details
        report += "\n\n## Wave Details\n"
        for wave in range(1, self.status.get('total_waves', 0) + 1):
            wave_status = self.scheduler.get_wave_status(wave)
            if wave_status:
                report += f"\n### Wave {wave}"
                report += f"\n- Complexity: {wave_status['complexity']}"
                report += f"\n- Sources: {wave_status['source_count']}"
                report += f"\n- Status: {wave_status['status']}"
                
        # Add validation report
        report += "\n\n## Validation Results\n"
        report += self.validator.generate_validation_report()
        
        return report


# CLI interface
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Migration Manager")
    parser.add_argument('action', choices=['init', 'status', 'execute', 'validate', 'cleanup', 'report'],
                        help='Action to perform')
    parser.add_argument('--wave', type=int, help='Wave number for execute action')
    parser.add_argument('--dry-run', action='store_true', help='Dry run for cleanup')
    parser.add_argument('--output', help='Output file for report')
    
    args = parser.parse_args()
    
    manager = MigrationManager()
    
    if args.action == 'init':
        result = manager.initialize_migration()
        print(f"Migration initialized: {json.dumps(result, indent=2)}")
        
    elif args.action == 'status':
        status = manager.get_current_status()
        print(f"Migration Status:")
        print(f"- Initialized: {status['initialized']}")
        print(f"- Current Wave: {status['current_wave']}/{status['total_waves']}")
        print(f"- Days Elapsed: {status['days_elapsed']}")
        print(f"- Progress: {status['progress']['migration_percentage']:.1f}%")
        print(f"- Migrated: {status['progress']['migrated']}")
        print(f"- Failed: {status['progress']['failed']}")
        print(f"- Pending: {status['progress']['pending']}")
        
    elif args.action == 'execute' and args.wave:
        result = manager.execute_wave(args.wave)
        print(f"Wave {args.wave} execution results:")
        print(json.dumps(result, indent=2))
        
    elif args.action == 'validate':
        result = manager.validate_migration()
        print(f"Validation results:")
        print(json.dumps(result, indent=2))
        
    elif args.action == 'cleanup':
        result = manager.perform_cleanup(dry_run=args.dry_run)
        print(f"Cleanup {'preview' if args.dry_run else 'results'}:")
        print(f"- Playwright files identified: {result['identified_files']['direct_playwright_files']}")
        print(f"- Mixed files to update: {result['identified_files']['mixed_implementation_files']}")
        print(f"- Config files to clean: {result['identified_files']['config_files_with_playwright']}")
        
    elif args.action == 'report':
        report = manager.generate_final_report()
        if args.output:
            with open(args.output, 'w') as f:
                f.write(report)
            print(f"Report saved to: {args.output}")
        else:
            print(report)