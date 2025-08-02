"""
Migration Validation System
Ensures data integrity and quality during Playwright to Firecrawl migration
"""

import json
import sqlite3
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import logging
import difflib
from dataclasses import dataclass
import asyncio
import aiohttp

# Import centralized logging system
from centralized_logging import get_logger

logger = get_logger(__name__)


@dataclass
class ValidationResult:
    """Container for validation results"""
    source_id: str
    validation_type: str
    passed: bool
    score: float
    details: Dict
    timestamp: datetime


class MigrationValidator:
    def __init__(self, 
                 main_db: str = "data/ainews.db",
                 validation_db: str = "data/validation.db"):
        self.main_db = main_db
        self.validation_db = validation_db
        self.results_dir = Path("migration/validation_results")
        
        # Create directories
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize validation database
        self._init_database()
        
    def _init_database(self):
        """Initialize validation tracking database"""
        conn = sqlite3.connect(self.validation_db)
        cursor = conn.cursor()
        
        # Validation results table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS validation_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id TEXT,
                validation_type TEXT,
                passed BOOLEAN,
                score REAL,
                playwright_articles INTEGER,
                firecrawl_articles INTEGER,
                matching_articles INTEGER,
                content_match_avg REAL,
                media_match_rate REAL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                details TEXT
            )
        """)
        
        # Article comparison table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS article_comparisons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id TEXT,
                article_url TEXT,
                playwright_title TEXT,
                firecrawl_title TEXT,
                title_match_score REAL,
                playwright_content_length INTEGER,
                firecrawl_content_length INTEGER,
                content_match_score REAL,
                playwright_media_count INTEGER,
                firecrawl_media_count INTEGER,
                media_match_score REAL,
                overall_score REAL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Data integrity checks table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS integrity_checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                check_type TEXT,
                source_id TEXT,
                check_passed BOOLEAN,
                error_details TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        conn.commit()
        conn.close()
        
    async def validate_source_migration(self, source_id: str) -> ValidationResult:
        """Comprehensive validation of a single source migration"""
        logger.info(f"Starting validation for source: {source_id}")
        
        validation_tasks = [
            self.validate_article_quality(source_id),
            self.validate_content_completeness(source_id),
            self.validate_media_handling(source_id),
            self.validate_data_integrity(source_id)
        ]
        
        results = await asyncio.gather(*validation_tasks)
        
        # Calculate overall score
        overall_score = sum(r.score for r in results) / len(results)
        overall_passed = all(r.passed for r in results)
        
        # Store results
        self._store_validation_results(source_id, results, overall_score, overall_passed)
        
        return ValidationResult(
            source_id=source_id,
            validation_type="comprehensive",
            passed=overall_passed,
            score=overall_score,
            details={
                'article_quality': results[0].score,
                'content_completeness': results[1].score,
                'media_handling': results[2].score,
                'data_integrity': results[3].score
            },
            timestamp=datetime.now()
        )
        
    async def validate_article_quality(self, source_id: str) -> ValidationResult:
        """Compare article quality between Playwright and Firecrawl"""
        conn = sqlite3.connect(self.main_db)
        cursor = conn.cursor()
        
        # Get recent articles from both systems
        cursor.execute("""
            SELECT 
                url, title, content, published_date, 
                extraction_method, media_files
            FROM articles
            WHERE source_id = ? 
            AND created_at >= datetime('now', '-7 days')
            ORDER BY published_date DESC
            LIMIT 100
        """, (source_id,))
        
        articles = cursor.fetchall()
        conn.close()
        
        # Separate by extraction method
        playwright_articles = [a for a in articles if a[4] == 'playwright']
        firecrawl_articles = [a for a in articles if a[4] == 'firecrawl']
        
        if not playwright_articles or not firecrawl_articles:
            return ValidationResult(
                source_id=source_id,
                validation_type="article_quality",
                passed=False,
                score=0.0,
                details={'error': 'Insufficient data for comparison'},
                timestamp=datetime.now()
            )
            
        # Compare articles
        comparisons = []
        for fc_article in firecrawl_articles[:20]:  # Compare up to 20 articles
            # Find matching Playwright article by URL
            pw_article = next((a for a in playwright_articles if a[0] == fc_article[0]), None)
            
            if pw_article:
                comparison = self._compare_articles(pw_article, fc_article)
                comparisons.append(comparison)
                
        if not comparisons:
            return ValidationResult(
                source_id=source_id,
                validation_type="article_quality",
                passed=False,
                score=0.0,
                details={'error': 'No matching articles found'},
                timestamp=datetime.now()
            )
            
        # Calculate average scores
        avg_title_match = sum(c['title_match'] for c in comparisons) / len(comparisons)
        avg_content_match = sum(c['content_match'] for c in comparisons) / len(comparisons)
        avg_date_match = sum(c['date_match'] for c in comparisons) / len(comparisons)
        
        overall_score = (avg_title_match + avg_content_match + avg_date_match) / 3
        passed = overall_score >= 0.8
        
        return ValidationResult(
            source_id=source_id,
            validation_type="article_quality",
            passed=passed,
            score=overall_score,
            details={
                'comparisons': len(comparisons),
                'avg_title_match': avg_title_match,
                'avg_content_match': avg_content_match,
                'avg_date_match': avg_date_match
            },
            timestamp=datetime.now()
        )
        
    def _compare_articles(self, pw_article: Tuple, fc_article: Tuple) -> Dict:
        """Compare individual articles"""
        # Extract fields
        pw_url, pw_title, pw_content, pw_date, _, pw_media = pw_article
        fc_url, fc_title, fc_content, fc_date, _, fc_media = fc_article
        
        # Title similarity
        title_match = self._calculate_similarity(pw_title or '', fc_title or '')
        
        # Content similarity (compare first 1000 chars for efficiency)
        content_match = self._calculate_similarity(
            (pw_content or '')[:1000], 
            (fc_content or '')[:1000]
        )
        
        # Date match
        date_match = 1.0 if pw_date == fc_date else 0.0
        
        # Media match
        pw_media_count = len(json.loads(pw_media)) if pw_media else 0
        fc_media_count = len(json.loads(fc_media)) if fc_media else 0
        media_match = 1.0 if pw_media_count == fc_media_count else 0.5
        
        return {
            'url': pw_url,
            'title_match': title_match,
            'content_match': content_match,
            'date_match': date_match,
            'media_match': media_match,
            'overall': (title_match + content_match + date_match + media_match) / 4
        }
        
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """Calculate text similarity score"""
        if not text1 or not text2:
            return 0.0
            
        # Use SequenceMatcher for similarity
        return difflib.SequenceMatcher(None, text1, text2).ratio()
        
    async def validate_content_completeness(self, source_id: str) -> ValidationResult:
        """Validate that content extraction is complete"""
        conn = sqlite3.connect(self.main_db)
        cursor = conn.cursor()
        
        # Get content statistics
        cursor.execute("""
            SELECT 
                extraction_method,
                COUNT(*) as article_count,
                AVG(LENGTH(content)) as avg_content_length,
                AVG(LENGTH(title)) as avg_title_length,
                SUM(CASE WHEN content IS NULL OR content = '' THEN 1 ELSE 0 END) as empty_content,
                SUM(CASE WHEN title IS NULL OR title = '' THEN 1 ELSE 0 END) as empty_titles
            FROM articles
            WHERE source_id = ?
            AND created_at >= datetime('now', '-7 days')
            GROUP BY extraction_method
        """, (source_id,))
        
        stats = {}
        for row in cursor.fetchall():
            stats[row[0]] = {
                'count': row[1],
                'avg_content_length': row[2] or 0,
                'avg_title_length': row[3] or 0,
                'empty_content': row[4],
                'empty_titles': row[5]
            }
            
        conn.close()
        
        if 'firecrawl' not in stats:
            return ValidationResult(
                source_id=source_id,
                validation_type="content_completeness",
                passed=False,
                score=0.0,
                details={'error': 'No Firecrawl data found'},
                timestamp=datetime.now()
            )
            
        fc_stats = stats.get('firecrawl', {})
        pw_stats = stats.get('playwright', {})
        
        # Calculate completeness scores
        scores = []
        
        # Content length comparison
        if pw_stats and pw_stats['avg_content_length'] > 0:
            content_length_ratio = fc_stats['avg_content_length'] / pw_stats['avg_content_length']
            scores.append(min(content_length_ratio, 1.0))  # Cap at 1.0
        else:
            # Just check if Firecrawl has reasonable content
            scores.append(1.0 if fc_stats['avg_content_length'] > 500 else 0.5)
            
        # Empty content rate
        empty_rate = fc_stats['empty_content'] / fc_stats['count'] if fc_stats['count'] > 0 else 1.0
        scores.append(1.0 - empty_rate)
        
        # Title completeness
        title_rate = 1.0 - (fc_stats['empty_titles'] / fc_stats['count'] if fc_stats['count'] > 0 else 1.0)
        scores.append(title_rate)
        
        overall_score = sum(scores) / len(scores)
        passed = overall_score >= 0.85
        
        return ValidationResult(
            source_id=source_id,
            validation_type="content_completeness",
            passed=passed,
            score=overall_score,
            details={
                'firecrawl_stats': fc_stats,
                'playwright_stats': pw_stats,
                'content_length_score': scores[0] if scores else 0,
                'content_presence_score': scores[1] if len(scores) > 1 else 0,
                'title_presence_score': scores[2] if len(scores) > 2 else 0
            },
            timestamp=datetime.now()
        )
        
    async def validate_media_handling(self, source_id: str) -> ValidationResult:
        """Validate media file handling between systems"""
        conn = sqlite3.connect(self.main_db)
        cursor = conn.cursor()
        
        # Get media statistics
        cursor.execute("""
            SELECT 
                extraction_method,
                COUNT(*) as articles_with_media,
                SUM(json_array_length(media_files)) as total_media_files
            FROM articles
            WHERE source_id = ?
            AND media_files IS NOT NULL 
            AND media_files != '[]'
            AND created_at >= datetime('now', '-7 days')
            GROUP BY extraction_method
        """, (source_id,))
        
        media_stats = {}
        for row in cursor.fetchall():
            media_stats[row[0]] = {
                'articles_with_media': row[1],
                'total_media_files': row[2] or 0
            }
            
        conn.close()
        
        # Check if both systems have media data
        fc_media = media_stats.get('firecrawl', {'articles_with_media': 0, 'total_media_files': 0})
        pw_media = media_stats.get('playwright', {'articles_with_media': 0, 'total_media_files': 0})
        
        # Calculate media handling score
        if pw_media['articles_with_media'] > 0:
            article_ratio = fc_media['articles_with_media'] / pw_media['articles_with_media']
            media_ratio = fc_media['total_media_files'] / pw_media['total_media_files'] if pw_media['total_media_files'] > 0 else 0
            score = (min(article_ratio, 1.0) + min(media_ratio, 1.0)) / 2
        else:
            # No Playwright media to compare, just check if Firecrawl extracts media
            score = 1.0 if fc_media['articles_with_media'] > 0 else 0.5
            
        passed = score >= 0.7  # Lower threshold for media as it's less critical
        
        # Verify actual media files exist
        media_path = Path("data/media/images")
        if media_path.exists():
            recent_media = list(media_path.glob("**/*"))
            media_exists = len(recent_media) > 0
        else:
            media_exists = False
            
        return ValidationResult(
            source_id=source_id,
            validation_type="media_handling",
            passed=passed,
            score=score,
            details={
                'firecrawl_media': fc_media,
                'playwright_media': pw_media,
                'media_files_exist': media_exists,
                'comparison_score': score
            },
            timestamp=datetime.now()
        )
        
    async def validate_data_integrity(self, source_id: str) -> ValidationResult:
        """Validate data integrity and consistency"""
        integrity_checks = []
        
        conn = sqlite3.connect(self.main_db)
        cursor = conn.cursor()
        
        # Check 1: No duplicate articles
        cursor.execute("""
            SELECT COUNT(*) as duplicates
            FROM (
                SELECT url, COUNT(*) as cnt
                FROM articles
                WHERE source_id = ?
                AND extraction_method = 'firecrawl'
                AND created_at >= datetime('now', '-7 days')
                GROUP BY url
                HAVING cnt > 1
            )
        """, (source_id,))
        
        duplicates = cursor.fetchone()[0]
        integrity_checks.append({
            'check': 'no_duplicates',
            'passed': duplicates == 0,
            'details': f'{duplicates} duplicate articles found'
        })
        
        # Check 2: Required fields present
        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN url IS NULL OR url = '' THEN 1 ELSE 0 END) as missing_url,
                SUM(CASE WHEN title IS NULL OR title = '' THEN 1 ELSE 0 END) as missing_title,
                SUM(CASE WHEN source_id IS NULL THEN 1 ELSE 0 END) as missing_source
            FROM articles
            WHERE source_id = ?
            AND extraction_method = 'firecrawl'
            AND created_at >= datetime('now', '-7 days')
        """, (source_id,))
        
        row = cursor.fetchone()
        if row and row[0] > 0:
            missing_fields = row[1] + row[2] + row[3]
            integrity_checks.append({
                'check': 'required_fields',
                'passed': missing_fields == 0,
                'details': f'{missing_fields} articles with missing required fields'
            })
        
        # Check 3: Status progression integrity
        cursor.execute("""
            SELECT 
                status,
                COUNT(*) as count
            FROM articles
            WHERE source_id = ?
            AND extraction_method = 'firecrawl'
            AND created_at >= datetime('now', '-7 days')
            GROUP BY status
        """, (source_id,))
        
        status_counts = dict(cursor.fetchall())
        invalid_statuses = sum(1 for s, c in status_counts.items() 
                              if s not in ['pending', 'parsing', 'completed', 'failed'])
        
        integrity_checks.append({
            'check': 'valid_status',
            'passed': invalid_statuses == 0,
            'details': f'Status distribution: {status_counts}'
        })
        
        # Check 4: Encoding and data format
        cursor.execute("""
            SELECT url, title, content
            FROM articles
            WHERE source_id = ?
            AND extraction_method = 'firecrawl'
            AND created_at >= datetime('now', '-7 days')
            LIMIT 10
        """, (source_id,))
        
        encoding_errors = 0
        for row in cursor.fetchall():
            try:
                # Try to encode/decode to check for issues
                if row[1]:
                    _ = row[1].encode('utf-8').decode('utf-8')
                if row[2]:
                    _ = row[2][:1000].encode('utf-8').decode('utf-8')
            except Exception:
                encoding_errors += 1
                
        integrity_checks.append({
            'check': 'encoding_valid',
            'passed': encoding_errors == 0,
            'details': f'{encoding_errors} encoding errors found'
        })
        
        conn.close()
        
        # Calculate overall integrity score
        passed_checks = sum(1 for c in integrity_checks if c['passed'])
        score = passed_checks / len(integrity_checks) if integrity_checks else 0
        passed = score >= 0.9
        
        # Store integrity check results
        self._store_integrity_checks(source_id, integrity_checks)
        
        return ValidationResult(
            source_id=source_id,
            validation_type="data_integrity",
            passed=passed,
            score=score,
            details={
                'checks': integrity_checks,
                'passed_checks': passed_checks,
                'total_checks': len(integrity_checks)
            },
            timestamp=datetime.now()
        )
        
    def _store_validation_results(self, source_id: str, results: List[ValidationResult], 
                                 overall_score: float, overall_passed: bool):
        """Store validation results in database"""
        conn = sqlite3.connect(self.validation_db)
        cursor = conn.cursor()
        
        # Extract specific scores
        article_quality = next((r for r in results if r.validation_type == "article_quality"), None)
        content_complete = next((r for r in results if r.validation_type == "content_completeness"), None)
        media_handling = next((r for r in results if r.validation_type == "media_handling"), None)
        
        cursor.execute("""
            INSERT INTO validation_results 
            (source_id, validation_type, passed, score, 
             playwright_articles, firecrawl_articles, content_match_avg, 
             media_match_rate, details)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            source_id,
            'comprehensive',
            overall_passed,
            overall_score,
            article_quality.details.get('comparisons', 0) if article_quality else 0,
            content_complete.details.get('firecrawl_stats', {}).get('count', 0) if content_complete else 0,
            article_quality.details.get('avg_content_match', 0) if article_quality else 0,
            media_handling.score if media_handling else 0,
            json.dumps({r.validation_type: r.details for r in results})
        ))
        
        conn.commit()
        conn.close()
        
    def _store_integrity_checks(self, source_id: str, checks: List[Dict]):
        """Store integrity check results"""
        conn = sqlite3.connect(self.validation_db)
        cursor = conn.cursor()
        
        for check in checks:
            cursor.execute("""
                INSERT INTO integrity_checks 
                (check_type, source_id, check_passed, error_details)
                VALUES (?, ?, ?, ?)
            """, (
                check['check'],
                source_id,
                check['passed'],
                check['details']
            ))
            
        conn.commit()
        conn.close()
        
    def generate_validation_report(self, source_id: Optional[str] = None) -> str:
        """Generate validation report"""
        conn = sqlite3.connect(self.validation_db)
        cursor = conn.cursor()
        
        if source_id:
            # Single source report
            cursor.execute("""
                SELECT * FROM validation_results
                WHERE source_id = ?
                ORDER BY timestamp DESC
                LIMIT 1
            """, (source_id,))
            
            result = cursor.fetchone()
            if not result:
                return f"No validation results found for source: {source_id}"
                
            report = f"""
# Validation Report for {source_id}
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Overall Result
- **Status**: {'PASSED' if result[3] else 'FAILED'}
- **Score**: {result[4]:.2%}
- **Validation Date**: {result[10]}

## Detailed Results
- **Article Quality Score**: {json.loads(result[11]).get('article_quality', {}).get('avg_content_match', 0):.2%}
- **Content Completeness**: {json.loads(result[11]).get('content_completeness', {}).get('content_length_score', 0):.2%}
- **Media Handling**: {result[8]:.2%}
- **Data Integrity**: {json.loads(result[11]).get('data_integrity', {}).get('score', 0):.2%}

## Comparison Metrics
- **Playwright Articles**: {result[5]}
- **Firecrawl Articles**: {result[6]}
- **Content Match Average**: {result[7]:.2%}
"""
        else:
            # Overall report
            cursor.execute("""
                SELECT 
                    COUNT(DISTINCT source_id) as total_validated,
                    SUM(CASE WHEN passed THEN 1 ELSE 0 END) as passed,
                    AVG(score) as avg_score,
                    MIN(score) as min_score,
                    MAX(score) as max_score
                FROM validation_results
                WHERE validation_type = 'comprehensive'
            """)
            
            stats = cursor.fetchone()
            
            # Get recent validations
            cursor.execute("""
                SELECT source_id, passed, score, timestamp
                FROM validation_results
                WHERE validation_type = 'comprehensive'
                ORDER BY timestamp DESC
                LIMIT 10
            """)
            
            recent = cursor.fetchall()
            
            report = f"""
# Migration Validation Report
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Summary
- **Total Sources Validated**: {stats[0] if stats else 0}
- **Passed Validation**: {stats[1] if stats else 0}
- **Average Score**: {stats[2]:.2%} if stats and stats[2] else 0%
- **Score Range**: {stats[3]:.2%} - {stats[4]:.2%} if stats else N/A

## Recent Validations
"""
            for r in recent:
                status = "✓ PASS" if r[1] else "✗ FAIL"
                report += f"\n- {r[0]}: {status} (Score: {r[2]:.2%}) - {r[3]}"
                
        conn.close()
        return report
        
    async def validate_batch(self, source_ids: List[str]) -> Dict[str, ValidationResult]:
        """Validate multiple sources in batch"""
        results = {}
        
        for source_id in source_ids:
            try:
                result = await self.validate_source_migration(source_id)
                results[source_id] = result
                logger.info(f"Validated {source_id}: {'PASSED' if result.passed else 'FAILED'} (Score: {result.score:.2%})")
            except Exception as e:
                logger.error(f"Error validating {source_id}: {str(e)}")
                results[source_id] = ValidationResult(
                    source_id=source_id,
                    validation_type="error",
                    passed=False,
                    score=0.0,
                    details={'error': str(e)},
                    timestamp=datetime.now()
                )
                
        return results


# CLI interface
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Migration Validation Tool")
    parser.add_argument('action', choices=['validate', 'report', 'batch'],
                        help='Action to perform')
    parser.add_argument('--source', help='Source ID for single source validation')
    parser.add_argument('--sources', nargs='+', help='Source IDs for batch validation')
    parser.add_argument('--output', help='Output file for report')
    
    args = parser.parse_args()
    
    validator = MigrationValidator()
    
    if args.action == 'validate' and args.source:
        # Validate single source
        result = asyncio.run(validator.validate_source_migration(args.source))
        
        print(f"\nValidation Result for {args.source}:")
        print(f"Status: {'PASSED' if result.passed else 'FAILED'}")
        print(f"Overall Score: {result.score:.2%}")
        print("\nDetailed Scores:")
        for key, value in result.details.items():
            print(f"  {key}: {value:.2%}" if isinstance(value, float) else f"  {key}: {value}")
            
    elif args.action == 'batch' and args.sources:
        # Validate batch
        results = asyncio.run(validator.validate_batch(args.sources))
        
        print("\nBatch Validation Results:")
        for source_id, result in results.items():
            status = "PASSED" if result.passed else "FAILED"
            print(f"{source_id}: {status} (Score: {result.score:.2%})")
            
    elif args.action == 'report':
        # Generate report
        report = validator.generate_validation_report(args.source)
        
        if args.output:
            with open(args.output, 'w') as f:
                f.write(report)
            print(f"Report saved to: {args.output}")
        else:
            print(report)