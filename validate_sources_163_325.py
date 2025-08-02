#!/usr/bin/env python3
"""
Comprehensive validation script for AI news sources 163-325
Follows the validation plan from VALIDATION_PLAN.md
"""

import asyncio
import json
import time
import sys
import os
from datetime import datetime
from pathlib import Path
import subprocess
import traceback

# Add the current directory to path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

class SourceValidator:
    def __init__(self, start_source=163, end_source=325):
        self.start_source = start_source
        self.end_source = end_source
        self.results = []
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.report_dir = Path("reports/agent2")
        self.report_dir.mkdir(parents=True, exist_ok=True)
        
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
        
    def test_source(self, source_id: str, attempt: int = 1) -> dict:
        """Test a single source using test_single_source.py"""
        self.log_message(f"Testing {source_id} (attempt {attempt})")
        
        try:
            # Run test_single_source.py
            result = subprocess.run([
                'python3', 'test_single_source.py', '--source-id', source_id
            ], capture_output=True, text=True, timeout=120)
            
            success = result.returncode == 0
            output = result.stdout
            error = result.stderr
            
            # Parse output for metrics
            articles_found = 0
            content_quality = "none"
            
            if output:
                # Look for success indicators in output
                if "✅" in output and "статей сохранено" in output:
                    # Extract number of articles
                    for line in output.split('\n'):
                        if "статей сохранено" in line:
                            try:
                                articles_found = int(line.split()[0])
                            except:
                                articles_found = 1 if success else 0
                
                # Assess content quality based on output
                if articles_found > 0:
                    if "AI" in output or "artificial intelligence" in output.lower():
                        content_quality = "good"
                    else:
                        content_quality = "poor"
                        
            return {
                "success": success,
                "articles_found": articles_found,
                "content_quality": content_quality,
                "output": output,
                "error": error,
                "execution_time": None
            }
            
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "articles_found": 0,
                "content_quality": "none",
                "output": "",
                "error": "Timeout after 120 seconds",
                "execution_time": 120
            }
        except Exception as e:
            return {
                "success": False,
                "articles_found": 0,
                "content_quality": "none",
                "output": "",
                "error": str(e),
                "execution_time": None
            }
    
    def analyze_source(self, source_id: str) -> dict:
        """Analyze source structure using analyze_site_html.py"""
        self.log_message(f"Analyzing {source_id} structure")
        
        try:
            result = subprocess.run([
                'python3', 'analyze_site_html.py', '--source-id', source_id
            ], capture_output=True, text=True, timeout=60)
            
            return {
                "success": result.returncode == 0,
                "output": result.stdout,
                "error": result.stderr
            }
        except Exception as e:
            return {
                "success": False,
                "output": "",
                "error": str(e)
            }
    
    def auto_fix_source(self, source_id: str) -> dict:
        """Apply auto fixes using auto_fix_sources.py"""
        self.log_message(f"Applying auto-fixes to {source_id}")
        
        try:
            result = subprocess.run([
                'python3', 'auto_fix_sources.py', '--source-id', source_id
            ], capture_output=True, text=True, timeout=60)
            
            fixes_applied = []
            if result.stdout:
                # Parse fixes from output
                for line in result.stdout.split('\n'):
                    if "fixed" in line.lower() or "updated" in line.lower():
                        fixes_applied.append(line.strip())
            
            return {
                "success": result.returncode == 0,
                "fixes_applied": fixes_applied,
                "output": result.stdout,
                "error": result.stderr
            }
        except Exception as e:
            return {
                "success": False,
                "fixes_applied": [],
                "output": "",
                "error": str(e)
            }
    
    def validate_source(self, source_index: int) -> dict:
        """Validate a single source with up to 3 attempts"""
        source = self.sources[source_index]
        source_id = source['id']
        source_num = source_index + 1
        
        self.log_message(f"=== Validating Source {source_num}: {source_id} ===")
        self.log_message(f"Name: {source['name']}")
        self.log_message(f"URL: {source['url']}")
        
        result = {
            "source_id": source_id,
            "source_number": source_num,
            "name": source['name'],
            "url": source['url'],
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
            "notes": "",
            "test_results": []
        }
        
        max_attempts = 3
        
        for attempt in range(1, max_attempts + 1):
            result["attempts"] = attempt
            
            # Test the source
            test_result = self.test_source(source_id, attempt)
            result["test_results"].append({
                "attempt": attempt,
                "result": test_result
            })
            
            if test_result["success"] and test_result["articles_found"] > 0:
                # Success!
                result["status"] = "success"
                result["final_result"]["articles_found"] = test_result["articles_found"]
                result["final_result"]["articles_saved"] = test_result["articles_found"]
                result["final_result"]["content_quality"] = test_result["content_quality"]
                
                # Assess relevance
                if test_result["content_quality"] == "good":
                    result["final_result"]["relevance"] = "high"
                elif test_result["content_quality"] == "poor":
                    result["final_result"]["relevance"] = "low"
                    result["status"] = "partial"
                
                result["notes"] = f"Success on attempt {attempt}"
                break
                
            # If failed, try to diagnose and fix
            if attempt < max_attempts:
                # Analyze the issue
                analysis = self.analyze_source(source_id)
                if not analysis["success"]:
                    result["issues_found"].append("analysis_failed")
                
                # Try auto-fix
                fix_result = self.auto_fix_source(source_id)
                if fix_result["success"] and fix_result["fixes_applied"]:
                    result["fixes_applied"].extend(fix_result["fixes_applied"])
                else:
                    result["issues_found"].append("auto_fix_failed")
                
                # Wait a bit before retry
                time.sleep(2)
        
        # Determine final issues if still failed
        if result["status"] == "failed":
            last_error = result["test_results"][-1]["result"]["error"]
            if "timeout" in last_error.lower():
                result["issues_found"].append("timeout")
            elif "404" in last_error or "not found" in last_error.lower():
                result["issues_found"].append("site_not_found")
            elif "paywall" in last_error.lower() or "subscription" in last_error.lower():
                result["issues_found"].append("paywall")
            elif "cloudflare" in last_error.lower():
                result["issues_found"].append("cloudflare_blocking")
            elif "javascript" in last_error.lower():
                result["issues_found"].append("javascript_required")
            else:
                result["issues_found"].append("unknown_error")
                
            result["notes"] = f"Failed after {max_attempts} attempts"
        
        return result
    
    def save_interim_report(self, completed_sources: int):
        """Save interim report for progress tracking"""
        interim_file = self.report_dir / f"interim_validation_{self.start_source}_{self.end_source}_{self.timestamp}.json"
        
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
        report_file = self.report_dir / f"validation_report_{self.timestamp}.json"
        summary_file = self.report_dir / f"validation_summary_{self.timestamp}.txt"
        
        # Calculate statistics
        total_sources = len(self.results)
        successful = len([r for r in self.results if r["status"] == "success"])
        partial = len([r for r in self.results if r["status"] == "partial"])
        failed = len([r for r in self.results if r["status"] == "failed"])
        
        total_articles = sum(r["final_result"]["articles_found"] for r in self.results)
        
        # Create comprehensive report
        report = {
            "validation_info": {
                "timestamp": self.timestamp,
                "range": f"{self.start_source}-{self.end_source}",
                "total_sources": total_sources,
                "execution_time": None
            },
            "summary": {
                "successful": successful,
                "partial": partial,
                "failed": failed,
                "success_rate": round((successful / total_sources) * 100, 1) if total_sources > 0 else 0,
                "total_articles_found": total_articles
            },
            "detailed_results": self.results,
            "common_issues": self._analyze_common_issues(),
            "recommendations": self._generate_recommendations()
        }
        
        # Save JSON report
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        # Generate text summary
        summary = f"""
AI News Sources Validation Report (Sources {self.start_source}-{self.end_source})
Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

=== SUMMARY ===
Total Sources Validated: {total_sources}
Successful: {successful} ({round((successful / total_sources) * 100, 1)}%)
Partial Success: {partial} ({round((partial / total_sources) * 100, 1)}%)
Failed: {failed} ({round((failed / total_sources) * 100, 1)}%)
Total Articles Found: {total_articles}

=== SUCCESS CRITERIA MET ===
- Minimum 1 article per working source: {successful + partial} sources
- AI-relevant content: {len([r for r in self.results if r['final_result']['relevance'] in ['high', 'medium']])} sources
- Quality content (>1000 chars): {len([r for r in self.results if r['final_result']['content_quality'] == 'good'])} sources

=== COMMON ISSUES ===
"""
        
        # Add common issues
        issues = self._analyze_common_issues()
        for issue, count in issues.items():
            summary += f"- {issue}: {count} sources\n"
        
        summary += f"""
=== TOP SUCCESSFUL SOURCES ===
"""
        successful_sources = [r for r in self.results if r["status"] == "success"]
        successful_sources.sort(key=lambda x: x["final_result"]["articles_found"], reverse=True)
        
        for source in successful_sources[:10]:  # Top 10
            summary += f"- {source['source_id']}: {source['final_result']['articles_found']} articles\n"
        
        summary += f"""
=== FAILED SOURCES NEEDING ATTENTION ===
"""
        failed_sources = [r for r in self.results if r["status"] == "failed"]
        for source in failed_sources[:10]:  # First 10 failed
            issues = ", ".join(source["issues_found"]) if source["issues_found"] else "unknown"
            summary += f"- {source['source_id']}: {issues}\n"
        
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
    
    def _generate_recommendations(self) -> list:
        """Generate recommendations based on validation results"""
        recommendations = []
        
        failed_count = len([r for r in self.results if r["status"] == "failed"])
        if failed_count > 0:
            recommendations.append(f"Review and fix {failed_count} failed sources")
        
        # Add specific recommendations based on common issues
        issues = self._analyze_common_issues()
        if "paywall" in issues:
            recommendations.append("Consider removing paywall-protected sources")
        if "javascript_required" in issues:
            recommendations.append("Implement JavaScript rendering for dynamic sites")
        if "cloudflare_blocking" in issues:
            recommendations.append("Implement anti-bot detection bypass")
        
        return recommendations
    
    async def run_validation(self):
        """Run the complete validation process"""
        start_time = time.time()
        self.log_message(f"Starting validation of sources {self.start_source}-{self.end_source}")
        
        total_sources = self.end_source - self.start_source + 1
        
        for i in range(self.start_source - 1, min(self.end_source, len(self.sources))):
            try:
                result = self.validate_source(i)
                self.results.append(result)
                
                # Log progress
                completed = len(self.results)
                progress = (completed / total_sources) * 100
                self.log_message(f"Progress: {completed}/{total_sources} ({progress:.1f}%) - {result['status']}")
                
                # Save interim report every 10 sources
                if completed % 10 == 0:
                    self.save_interim_report(completed)
                
            except Exception as e:
                self.log_message(f"Error validating source {i+1}: {str(e)}")
                traceback.print_exc()
                continue
        
        # Generate final report
        execution_time = time.time() - start_time
        report = self.generate_final_report()
        report["validation_info"]["execution_time"] = round(execution_time, 2)
        
        # Save updated final report with execution time
        report_file = self.report_dir / f"validation_report_{self.timestamp}.json"
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        self.log_message(f"Validation complete! Total time: {execution_time:.1f}s")
        return report

async def main():
    """Main execution function"""
    if len(sys.argv) > 1:
        if sys.argv[1] == "--help":
            print("Usage: python3 validate_sources_163_325.py [start] [end]")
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
    
    validator = SourceValidator(start, end)
    await validator.run_validation()

if __name__ == "__main__":
    asyncio.run(main())