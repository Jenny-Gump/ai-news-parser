#!/usr/bin/env python3
"""
Direct validation script for AI news sources 163-325
Uses the core system components directly
"""

import asyncio
import json
import time
import sys
import os
from datetime import datetime
from pathlib import Path
import traceback

# Add the current directory to path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import the working modules
try:
    from database import Database
    from web_scraper import WebScraper
    from unified_config import UnifiedConfig
    print("✅ Core modules imported successfully")
except ImportError as e:
    print(f"❌ Failed to import core modules: {e}")
    sys.exit(1)

class DirectValidator:
    def __init__(self, start_source=163, end_source=325):
        self.start_source = start_source
        self.end_source = end_source
        self.results = []
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.report_dir = Path("reports/agent2")
        self.report_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize components
        self.db = Database()
        self.config = UnifiedConfig()
        self.web_scraper = WebScraper(self.db)
        
        # Load sources
        with open('sources.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
            self.sources = data['sources']
            
        print(f"Initialized validator for sources {start_source}-{end_source}")
        print(f"Total sources available: {len(self.sources)}")
        
    def log_message(self, message):
        """Log message with timestamp"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] {message}")
        
    def load_mapping(self, source_id: str) -> dict:
        """Load mapping for source"""
        mapping_file = Path(f"mappings/{source_id}.json")
        if mapping_file.exists():
            try:
                with open(mapping_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                self.log_message(f"Error loading mapping for {source_id}: {e}")
                return None
        return None
        
    async def test_source_direct(self, source_id: str, source_url: str) -> dict:
        """Test a single source directly using web_scraper"""
        self.log_message(f"Testing {source_id}...")
        
        try:
            # Load mapping
            mapping = self.load_mapping(source_id)
            if not mapping:
                return {
                    "success": False,
                    "articles_found": 0,
                    "content_quality": "none",
                    "error": "No mapping found",
                    "execution_time": 0
                }
            
            # Prepare source config
            source_config = {
                'id': source_id,
                'name': f"Test {source_id}",
                'web_url': source_url,
                'selectors': mapping.get('selectors', {}),
                'metadata_only': True  # Just get metadata for validation
            }
            
            start_time = time.time()
            
            # Test with web scraper
            await self.web_scraper.scrape_source(source_config)
            
            execution_time = time.time() - start_time
            
            # Check results
            articles_found = len(self.web_scraper.last_parse_article_ids) if hasattr(self.web_scraper, 'last_parse_article_ids') else 0
            
            if articles_found > 0:
                # Get article details to assess quality
                recent_articles = self.db.get_recent_articles(source_id, limit=3)
                
                content_quality = "none"
                ai_related = False
                
                for article in recent_articles:
                    title = article.get('title', '').lower()
                    description = article.get('description', '').lower()
                    content = f"{title} {description}"
                    
                    # Check for AI-related content
                    ai_terms = ['ai', 'artificial intelligence', 'machine learning', 'ml', 'neural', 'deep learning', 'llm', 'chatgpt', 'openai']
                    if any(term in content for term in ai_terms):
                        ai_related = True
                        content_quality = "good"
                        break
                
                if not ai_related and articles_found > 0:
                    content_quality = "poor"
                    
                return {
                    "success": True,
                    "articles_found": articles_found,
                    "content_quality": content_quality,
                    "error": None,
                    "execution_time": execution_time,
                    "sample_articles": recent_articles[:2]  # Include sample for verification
                }
            else:
                return {
                    "success": False,
                    "articles_found": 0,
                    "content_quality": "none",
                    "error": "No articles found",
                    "execution_time": execution_time
                }
                
        except asyncio.TimeoutError:
            return {
                "success": False,
                "articles_found": 0,
                "content_quality": "none",
                "error": "Timeout",
                "execution_time": 90
            }
        except Exception as e:
            return {
                "success": False,
                "articles_found": 0,
                "content_quality": "none",
                "error": str(e),
                "execution_time": time.time() - start_time if 'start_time' in locals() else 0
            }
    
    async def validate_source(self, source_index: int) -> dict:
        """Validate a single source"""
        source = self.sources[source_index]
        source_id = source['id']
        source_num = source_index + 1
        
        self.log_message(f"=== Source {source_num}: {source_id} ===")
        self.log_message(f"Name: {source['name']}")
        self.log_message(f"URL: {source['url']}")
        
        result = {
            "source_id": source_id,
            "source_number": source_num,
            "name": source['name'],
            "url": source['url'],
            "status": "failed",
            "attempts": 1,
            "final_result": {
                "articles_found": 0,
                "articles_saved": 0,
                "content_quality": "none",
                "relevance": "none"
            },
            "issues_found": [],
            "fixes_applied": [],
            "notes": "",
            "execution_time": 0,
            "sample_articles": []
        }
        
        try:
            # Test the source
            test_result = await self.test_source_direct(source_id, source['url'])
            
            result["execution_time"] = test_result["execution_time"]
            
            if test_result["success"] and test_result["articles_found"] > 0:
                # Success!
                result["status"] = "success"
                result["final_result"]["articles_found"] = test_result["articles_found"]
                result["final_result"]["articles_saved"] = test_result["articles_found"]
                result["final_result"]["content_quality"] = test_result["content_quality"]
                result["sample_articles"] = test_result.get("sample_articles", [])
                
                # Assess relevance
                if test_result["content_quality"] == "good":
                    result["final_result"]["relevance"] = "high"
                elif test_result["content_quality"] == "poor":
                    result["final_result"]["relevance"] = "low"
                    result["status"] = "partial"
                
                result["notes"] = f"Success - found {test_result['articles_found']} articles in {test_result['execution_time']:.1f}s"
            else:
                # Failed - categorize the issue
                error = test_result["error"]
                if "timeout" in error.lower():
                    result["issues_found"].append("timeout")
                elif "404" in error or "not found" in error.lower():
                    result["issues_found"].append("site_not_found")
                elif "mapping" in error.lower():
                    result["issues_found"].append("no_mapping")
                elif "connection" in error.lower() or "network" in error.lower():
                    result["issues_found"].append("network_error")
                else:
                    result["issues_found"].append("parsing_error")
                    
                result["notes"] = f"Failed: {error}"
            
        except Exception as e:
            result["issues_found"].append("validation_error")
            result["notes"] = f"Validation error: {str(e)}"
            self.log_message(f"Error validating {source_id}: {e}")
        
        return result
    
    def save_interim_report(self, completed_sources: int):
        """Save interim report for progress tracking"""
        interim_file = self.report_dir / f"interim_direct_validation_{self.start_source}_{self.end_source}_{self.timestamp}.json"
        
        report = {
            "validation_info": {
                "timestamp": self.timestamp,
                "range": f"{self.start_source}-{self.end_source}",
                "completed": completed_sources,
                "total": self.end_source - self.start_source + 1,
                "progress_percent": round((completed_sources / (self.end_source - self.start_source + 1)) * 100, 1)
            },
            "results": self.results
        }
        
        with open(interim_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
            
        self.log_message(f"Interim report saved: {interim_file}")
    
    def generate_final_report(self):
        """Generate comprehensive final report"""
        report_file = self.report_dir / f"direct_validation_report_{self.timestamp}.json"
        summary_file = self.report_dir / f"direct_validation_summary_{self.timestamp}.txt"
        
        # Calculate statistics
        total_sources = len(self.results)
        successful = len([r for r in self.results if r["status"] == "success"])
        partial = len([r for r in self.results if r["status"] == "partial"])
        failed = len([r for r in self.results if r["status"] == "failed"])
        
        total_articles = sum(r["final_result"]["articles_found"] for r in self.results)
        avg_time = sum(r["execution_time"] for r in self.results) / len(self.results) if self.results else 0
        
        # Create comprehensive report
        report = {
            "validation_info": {
                "timestamp": self.timestamp,
                "range": f"{self.start_source}-{self.end_source}",
                "total_sources": total_sources,
                "validator_type": "direct_web_scraper"
            },
            "summary": {
                "successful": successful,
                "partial": partial,
                "failed": failed,
                "success_rate": round((successful / total_sources) * 100, 1) if total_sources > 0 else 0,
                "total_articles_found": total_articles,
                "average_execution_time": round(avg_time, 2)
            },
            "detailed_results": self.results,
            "common_issues": self._analyze_common_issues(),
            "top_performers": self._get_top_performers()
        }
        
        # Save JSON report
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        # Generate text summary
        summary = f"""
AI News Sources Direct Validation Report (Sources {self.start_source}-{self.end_source})
Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

=== SUMMARY ===
Total Sources Validated: {total_sources}
Successful: {successful} ({report['summary']['success_rate']}%)
Partial Success: {partial}
Failed: {failed}
Total Articles Found: {total_articles}
Average Execution Time: {avg_time:.2f}s

=== SUCCESS CRITERIA MET ===
- Working sources: {successful + partial}
- AI-relevant content: {len([r for r in self.results if r["final_result"]["relevance"] in ["high", "medium"]])}
- Quality content: {len([r for r in self.results if r["final_result"]["content_quality"] == "good"])}

=== TOP PERFORMERS ===
"""
        
        # Add top performers
        top_performers = self._get_top_performers()
        for performer in top_performers:
            summary += f"- {performer['source_id']}: {performer['articles_found']} articles ({performer['execution_time']:.1f}s)\n"
        
        summary += f"""
=== COMMON ISSUES ===
"""
        # Add common issues
        issues = self._analyze_common_issues()
        for issue, count in issues.items():
            summary += f"- {issue}: {count} sources\n"
        
        with open(summary_file, 'w', encoding='utf-8') as f:
            f.write(summary)
        
        self.log_message(f"Final report saved: {report_file}")
        self.log_message(f"Summary saved: {summary_file}")
        
        return report
    
    def _analyze_common_issues(self) -> dict:
        """Analyze common issues across failed sources"""
        issue_counts = {}
        for result in self.results:
            for issue in result["issues_found"]:
                issue_counts[issue] = issue_counts.get(issue, 0) + 1
        return dict(sorted(issue_counts.items(), key=lambda x: x[1], reverse=True))
    
    def _get_top_performers(self) -> list:
        """Get top performing sources"""
        successful_sources = [r for r in self.results if r["status"] == "success"]
        successful_sources.sort(key=lambda x: x["final_result"]["articles_found"], reverse=True)
        
        return [{
            "source_id": s["source_id"],
            "articles_found": s["final_result"]["articles_found"],
            "execution_time": s["execution_time"]
        } for s in successful_sources[:10]]
    
    async def run_validation(self):
        """Run the complete validation process"""
        start_time = time.time()
        self.log_message(f"Starting direct validation of sources {self.start_source}-{self.end_source}")
        
        total_sources = self.end_source - self.start_source + 1
        
        for i in range(self.start_source - 1, min(self.end_source, len(self.sources))):
            try:
                result = await self.validate_source(i)
                self.results.append(result)
                
                # Log progress
                completed = len(self.results)
                progress = (completed / total_sources) * 100
                status_icon = "✅" if result["status"] == "success" else "⚠️" if result["status"] == "partial" else "❌"
                self.log_message(f"{status_icon} {completed}/{total_sources} ({progress:.1f}%) - {result['source_id']}: {result['status']} ({result['final_result']['articles_found']} articles)")
                
                # Save interim report every 25 sources
                if completed % 25 == 0:
                    self.save_interim_report(completed)
                
            except Exception as e:
                self.log_message(f"Error validating source {i+1}: {str(e)}")
                traceback.print_exc()
                continue
        
        # Generate final report
        execution_time = time.time() - start_time
        report = self.generate_final_report()
        
        # Print final summary
        self.log_message("=== VALIDATION COMPLETE ===")
        self.log_message(f"Total time: {execution_time:.1f}s")
        self.log_message(f"Total: {len(self.results)} sources")
        self.log_message(f"Success: {report['summary']['successful']} ({report['summary']['success_rate']}%)")
        self.log_message(f"Partial: {report['summary']['partial']}")
        self.log_message(f"Failed: {report['summary']['failed']}")
        self.log_message(f"Articles found: {report['summary']['total_articles_found']}")
        
        return report

async def main():
    """Main execution function"""
    if len(sys.argv) > 1:
        if sys.argv[1] == "--help":
            print("Usage: python3 direct_validator_163_325.py [start] [end]")
            print("Default: validates sources 163-325")
            return
        elif len(sys.argv) >= 3:
            start = int(sys.argv[1])
            end = int(sys.argv[2])
        else:
            start = int(sys.argv[1])
            end = 325
    else:
        start = 163
        end = 325
    
    validator = DirectValidator(start, end)
    await validator.run_validation()

if __name__ == "__main__":
    asyncio.run(main())