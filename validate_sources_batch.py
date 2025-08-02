#!/usr/bin/env python3
"""
Systematic validation script for AI News Parser sources 1-162
Follows the validation plan from VALIDATION_PLAN.md
"""
import asyncio
import json
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from database import Database
from centralized_logging import get_logger

# Initialize logger
logger = get_logger("source_validator")


class SourceValidator:
    """Validates sources systematically with retry logic and detailed reporting"""
    
    def __init__(self, report_dir: str = "reports/agent1"):
        self.report_dir = Path(report_dir)
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.db = Database()
        
        # Load sources
        with open('sources.json', 'r', encoding='utf-8') as f:
            self.all_sources = json.load(f)['sources']
        
        # Validation results
        self.results = {}
        self.session_start = datetime.now()
        
    def get_source_batch(self, start_idx: int, end_idx: int) -> List[Dict]:
        """Get a batch of sources by index range (1-based indexing)"""
        return self.all_sources[start_idx-1:end_idx]
    
    async def test_source_parsing(self, source_id: str) -> Tuple[bool, Dict]:
        """Test if a source can be parsed successfully"""
        try:
            # Clear previous results for this source
            await self.clear_source_data(source_id)
            
            # Run the test_single_source.py script equivalent
            from test_single_source import test_single_source
            
            # Capture the result
            old_articles_count = self.get_articles_count(source_id)
            
            # Run the test
            await test_single_source(source_id)
            
            # Check new articles
            new_articles_count = self.get_articles_count(source_id)
            articles_found = new_articles_count - old_articles_count
            
            # Get sample articles for quality assessment
            sample_articles = self.get_recent_articles(source_id, limit=3)
            
            # Assess content quality
            quality_score = self.assess_content_quality(sample_articles)
            
            result = {
                "articles_found": articles_found,
                "articles_saved": articles_found,
                "sample_articles": sample_articles,
                "content_quality": quality_score["quality"],
                "relevance": quality_score["relevance"],
                "avg_content_length": quality_score["avg_length"],
                "has_ai_content": quality_score["has_ai_content"]
            }
            
            success = articles_found > 0 and quality_score["quality"] != "none"
            return success, result
            
        except Exception as e:
            error_msg = f"Error testing source {source_id}: {str(e)}"
            logger.error(error_msg)
            return False, {"error": error_msg, "traceback": traceback.format_exc()}
    
    async def clear_source_data(self, source_id: str):
        """Clear previous data for a source"""
        try:
            with self.db.get_connection() as conn:
                conn.execute('DELETE FROM articles WHERE source_id = ?', (source_id,))
                conn.commit()
        except Exception as e:
            logger.warning(f"Could not clear data for {source_id}: {e}")
    
    def get_articles_count(self, source_id: str) -> int:
        """Get count of articles for a source"""
        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute(
                    'SELECT COUNT(*) FROM articles WHERE source_id = ?', 
                    (source_id,)
                )
                return cursor.fetchone()[0]
        except Exception:
            return 0
    
    def get_recent_articles(self, source_id: str, limit: int = 3) -> List[Dict]:
        """Get recent articles for a source"""
        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute('''
                    SELECT title, url, description, content, published_date 
                    FROM articles 
                    WHERE source_id = ? 
                    ORDER BY created_at DESC 
                    LIMIT ?
                ''', (source_id, limit))
                
                articles = []
                for row in cursor.fetchall():
                    articles.append({
                        "title": row[0],
                        "url": row[1], 
                        "description": row[2],
                        "content": row[3],
                        "published_date": row[4]
                    })
                return articles
        except Exception as e:
            logger.error(f"Error getting articles for {source_id}: {e}")
            return []
    
    def assess_content_quality(self, articles: List[Dict]) -> Dict:
        """Assess the quality and relevance of articles"""
        if not articles:
            return {
                "quality": "none",
                "relevance": "none", 
                "avg_length": 0,
                "has_ai_content": False
            }
        
        total_length = 0
        has_content = 0
        has_ai_keywords = 0
        
        ai_keywords = [
            'artificial intelligence', 'ai', 'machine learning', 'ml', 'deep learning',
            'neural network', 'automation', 'chatbot', 'llm', 'gpt', 'claude', 
            'openai', 'anthropic', 'transformer', 'nlp', 'computer vision',
            'robotics', 'algorithm', 'data science', 'predictive', 'intelligent'
        ]
        
        for article in articles:
            # Check content length
            content = article.get('content', '') or article.get('description', '') or ''
            content_length = len(content)
            total_length += content_length
            
            if content_length > 500:  # Has substantial content
                has_content += 1
            
            # Check AI relevance
            text_to_check = (
                (article.get('title', '') or '') + ' ' +
                (article.get('description', '') or '') + ' ' +
                (content[:1000] or '')  # First 1000 chars of content
            ).lower()
            
            if any(keyword in text_to_check for keyword in ai_keywords):
                has_ai_keywords += 1
        
        avg_length = total_length // len(articles) if articles else 0
        
        # Determine quality
        if has_content == 0:
            quality = "none"
        elif has_content < len(articles) // 2:
            quality = "poor"
        else:
            quality = "good"
        
        # Determine relevance  
        if has_ai_keywords == 0:
            relevance = "none"
        elif has_ai_keywords < len(articles) // 2:
            relevance = "low"
        elif has_ai_keywords < len(articles):
            relevance = "medium"
        else:
            relevance = "high"
        
        return {
            "quality": quality,
            "relevance": relevance,
            "avg_length": avg_length,
            "has_ai_content": has_ai_keywords > 0
        }
    
    async def diagnose_source_issues(self, source_id: str) -> List[str]:
        """Diagnose issues with a source using analyze_site_html.py"""
        issues = []
        try:
            # This would run the analyze_site_html.py script
            # For now, we'll identify common issues patterns
            
            # Check if mapping exists
            mapping_file = Path(f"mappings/{source_id}.json")
            if not mapping_file.exists():
                issues.append("missing_mapping")
            else:
                # Load and check mapping
                try:
                    with open(mapping_file, 'r') as f:
                        mapping = json.load(f)
                    
                    selectors = mapping.get('selectors', {})
                    if not selectors.get('article_link'):
                        issues.append("missing_article_selector")
                    if not selectors.get('article_title'):
                        issues.append("missing_title_selector")
                    if not selectors.get('article_content'):
                        issues.append("missing_content_selector")
                        
                except Exception:
                    issues.append("invalid_mapping")
            
            # Check source URL accessibility (would need actual HTTP check)
            source = next((s for s in self.all_sources if s['id'] == source_id), None)
            if source:
                url = source.get('url', '')
                if 'paywall' in url.lower() or 'subscription' in url.lower():
                    issues.append("paywall")
                if 'javascript' in url.lower():
                    issues.append("javascript_required")
                    
        except Exception as e:
            issues.append(f"diagnosis_error: {str(e)}")
            
        return issues
    
    async def apply_fixes(self, source_id: str, issues: List[str]) -> List[str]:
        """Apply automatic fixes for identified issues"""
        fixes_applied = []
        
        try:
            # This would run auto_fix_sources.py for the specific source
            import subprocess
            import sys
            
            result = subprocess.run([
                sys.executable, 'auto_fix_sources.py', '--source-id', source_id
            ], capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0:
                fixes_applied.append("auto_fix_applied")
            else:
                fixes_applied.append(f"auto_fix_failed: {result.stderr}")
                
        except subprocess.TimeoutExpired:
            fixes_applied.append("auto_fix_timeout")
        except Exception as e:
            fixes_applied.append(f"auto_fix_error: {str(e)}")
        
        return fixes_applied
    
    async def validate_source(self, source_id: str, max_attempts: int = 3) -> Dict:
        """Validate a single source with retry logic"""
        result = {
            "source_id": source_id,
            "status": "failed",
            "attempts": 0,
            "final_result": {
                "articles_found": 0,
                "articles_saved": 0,
                "content_quality": "none",
                "relevance": "none"
            },
            "issues_found": [],
            "fixes_applied": [],
            "notes": ""
        }
        
        print(f"\n{'='*60}")
        print(f"Validating source: {source_id}")
        print(f"{'='*60}")
        
        for attempt in range(1, max_attempts + 1):
            result["attempts"] = attempt
            print(f"\nAttempt {attempt}/{max_attempts}...")
            
            # Test parsing
            success, test_result = await self.test_source_parsing(source_id)
            
            if success:
                result["status"] = "success"
                result["final_result"] = {
                    "articles_found": test_result.get("articles_found", 0),
                    "articles_saved": test_result.get("articles_saved", 0),
                    "content_quality": test_result.get("content_quality", "none"),
                    "relevance": test_result.get("relevance", "none")
                }
                
                # Check if this is high quality success
                if (test_result.get("content_quality") == "good" and 
                    test_result.get("relevance") in ["medium", "high"]):
                    result["status"] = "success"
                    print(f"✅ Success! Found {test_result['articles_found']} quality articles")
                    break
                elif test_result.get("articles_found", 0) > 0:
                    result["status"] = "partial"
                    print(f"⚠️ Partial success: {test_result['articles_found']} articles, but quality concerns")
                    # Continue to try improvements if we have attempts left
                
            else:
                print(f"❌ Attempt {attempt} failed")
                result["final_result"]["error"] = test_result.get("error", "Unknown error")
            
            # If not successful and we have attempts left, try to fix
            if not success or result["status"] == "partial":
                if attempt < max_attempts:
                    print("Diagnosing issues...")
                    issues = await self.diagnose_source_issues(source_id)
                    result["issues_found"].extend(issues)
                    
                    if issues:
                        print(f"Issues found: {', '.join(issues)}")
                        print("Applying fixes...")
                        fixes = await self.apply_fixes(source_id, issues)
                        result["fixes_applied"].extend(fixes)
                        print(f"Fixes applied: {', '.join(fixes)}")
                        
                        # Wait a bit before retry
                        await asyncio.sleep(2)
                    else:
                        print("No specific issues identified")
                        break
        
        # Final status determination
        if result["status"] == "failed" and result["attempts"] >= max_attempts:
            # Check for skip conditions
            issues = result["issues_found"]
            if any(issue in issues for issue in ["paywall", "javascript_required", "cloudflare"]):
                result["status"] = "skipped"
                result["notes"] = "Skipped due to technical limitations"
            else:
                result["notes"] = f"Failed after {max_attempts} attempts"
        
        return result
    
    async def validate_batch(self, start_idx: int, end_idx: int) -> Dict:
        """Validate a batch of sources"""
        sources_batch = self.get_source_batch(start_idx, end_idx)
        
        print(f"\n🚀 Starting validation of sources {start_idx}-{end_idx}")
        print(f"Total sources in batch: {len(sources_batch)}")
        
        batch_results = []
        successful = 0
        partial = 0
        failed = 0
        skipped = 0
        
        for i, source in enumerate(sources_batch, start_idx):
            source_id = source['id']
            print(f"\nProgress: {i-start_idx+1}/{len(sources_batch)} ({source_id})")
            
            try:
                result = await self.validate_source(source_id)
                batch_results.append(result)
                
                # Update counters
                if result["status"] == "success":
                    successful += 1
                elif result["status"] == "partial":
                    partial += 1
                elif result["status"] == "skipped":
                    skipped += 1
                else:
                    failed += 1
                
                # Save interim results every 10 sources
                if (i - start_idx + 1) % 10 == 0:
                    await self.save_interim_report(batch_results, start_idx, end_idx)
                    
            except Exception as e:
                error_result = {
                    "source_id": source_id,
                    "status": "failed",
                    "attempts": 1,
                    "final_result": {"error": str(e)},
                    "issues_found": ["validation_exception"],
                    "fixes_applied": [],
                    "notes": f"Validation exception: {str(e)}"
                }
                batch_results.append(error_result)
                failed += 1
                logger.error(f"Exception validating {source_id}: {e}")
        
        # Final batch summary
        summary = {
            "batch_range": f"{start_idx}-{end_idx}",
            "total_processed": len(batch_results),
            "successful": successful,
            "partial": partial,
            "failed": failed,
            "skipped": skipped,
            "success_rate": f"{(successful + partial) / len(batch_results) * 100:.1f}%",
            "session_duration": str(datetime.now() - self.session_start),
            "results": batch_results
        }
        
        return summary
    
    async def save_interim_report(self, results: List[Dict], start_idx: int, end_idx: int):
        """Save interim results during processing"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = self.report_dir / f"interim_report_{start_idx}_{end_idx}_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        print(f"💾 Interim report saved: {filename}")
    
    async def save_final_report(self, batch_summary: Dict):
        """Save final validation report"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = self.report_dir / f"validation_report_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(batch_summary, f, indent=2, ensure_ascii=False)
        
        print(f"\n📊 Final report saved: {filename}")
        
        # Also save a summary
        summary_file = self.report_dir / f"validation_summary_{timestamp}.txt"
        with open(summary_file, 'w', encoding='utf-8') as f:
            f.write(f"AI News Parser - Source Validation Report\n")
            f.write(f"{'='*50}\n\n")
            f.write(f"Batch Range: {batch_summary['batch_range']}\n")
            f.write(f"Total Processed: {batch_summary['total_processed']}\n")
            f.write(f"Successful: {batch_summary['successful']}\n")
            f.write(f"Partial Success: {batch_summary['partial']}\n")
            f.write(f"Failed: {batch_summary['failed']}\n")
            f.write(f"Skipped: {batch_summary['skipped']}\n")
            f.write(f"Success Rate: {batch_summary['success_rate']}\n")
            f.write(f"Session Duration: {batch_summary['session_duration']}\n")
            f.write(f"\nGenerated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")


async def main():
    """Main validation function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Validate AI News Parser sources')
    parser.add_argument('--start', type=int, default=1, help='Start index (1-based)')
    parser.add_argument('--end', type=int, default=162, help='End index (inclusive)')
    parser.add_argument('--max-attempts', type=int, default=3, help='Max attempts per source')
    
    args = parser.parse_args()
    
    validator = SourceValidator()
    
    try:
        batch_summary = await validator.validate_batch(args.start, args.end)
        await validator.save_final_report(batch_summary)
        
        print(f"\n🎉 Validation completed!")
        print(f"Results: {batch_summary['success_rate']} success rate")
        print(f"({batch_summary['successful']} successful, {batch_summary['partial']} partial, "
              f"{batch_summary['failed']} failed, {batch_summary['skipped']} skipped)")
        
    except KeyboardInterrupt:
        print("\n⏹️ Validation interrupted by user")
    except Exception as e:
        print(f"\n❌ Validation failed with error: {e}")
        logger.error(f"Validation error: {e}", exc_info=True)


if __name__ == "__main__":
    asyncio.run(main())