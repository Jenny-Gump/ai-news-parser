#!/usr/bin/env python3
"""
Simple validation script for AI news sources 163-325
Uses the existing test infrastructure more directly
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

class SimpleValidator:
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
        
    def test_source_simple(self, source_id: str) -> dict:
        """Test a single source using the test_single_source.py script"""
        try:
            # Use the correct argument format
            result = subprocess.run([
                'python3', 'test_single_source.py', source_id
            ], capture_output=True, text=True, timeout=90)
            
            success = result.returncode == 0
            output = result.stdout
            error = result.stderr
            
            # Parse output for metrics
            articles_found = 0
            content_quality = "none"
            
            if success and output:
                # Look for success indicators in output
                if "Успешно!" in output or "✅" in output:
                    # Try to extract number of articles
                    lines = output.split('\n')
                    for line in lines:
                        if "Найдено" in line and "статей" in line:
                            try:
                                # Extract number from line like "Найдено 5 статей"
                                words = line.split()
                                for i, word in enumerate(words):
                                    if word.isdigit():
                                        articles_found = int(word)
                                        break
                            except:
                                articles_found = 1
                
                # Check content quality - if we found articles and output contains AI-related terms
                if articles_found > 0:
                    ai_terms = ['AI', 'artificial intelligence', 'machine learning', 'ML', 'neural', 'deep learning']
                    if any(term in output.lower() for term in ai_terms):
                        content_quality = "good"
                    else:
                        content_quality = "poor"
                        
            return {
                "success": success,
                "articles_found": articles_found,
                "content_quality": content_quality,
                "output": output,
                "error": error
            }
            
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "articles_found": 0,
                "content_quality": "none",
                "output": "",
                "error": "Timeout after 90 seconds"
            }
        except Exception as e:
            return {
                "success": False,
                "articles_found": 0,
                "content_quality": "none",
                "output": "",
                "error": str(e)
            }
    
    def validate_source(self, source_index: int) -> dict:
        """Validate a single source with simplified approach"""
        source = self.sources[source_index]
        source_id = source['id']
        source_num = source_index + 1
        
        self.log_message(f"=== Source {source_num}: {source_id} ===")
        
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
            "test_output": ""
        }
        
        # Test the source
        test_result = self.test_source_simple(source_id)
        result["test_output"] = test_result["output"]
        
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
            
            result["notes"] = f"Success - found {test_result['articles_found']} articles"
        else:
            # Failed - categorize the issue
            error = test_result["error"]
            if "timeout" in error.lower():
                result["issues_found"].append("timeout")
            elif "404" in error or "not found" in error.lower():
                result["issues_found"].append("site_not_found")
            elif "маппинг" in error.lower() or "mapping" in error.lower():
                result["issues_found"].append("no_mapping")
            elif "ошибка" in error.lower() or "error" in error.lower():
                result["issues_found"].append("parsing_error")
            else:
                result["issues_found"].append("unknown_error")
                
            result["notes"] = f"Failed: {error[:100]}..."
        
        return result
    
    def save_progress(self):
        """Save current progress"""
        progress_file = self.report_dir / f"validation_progress_{self.timestamp}.json"
        
        report = {
            "validation_info": {
                "timestamp": self.timestamp,
                "range": f"{self.start_source}-{self.end_source}",
                "completed": len(self.results),
                "total": self.end_source - self.start_source + 1
            },
            "results": self.results
        }
        
        with open(progress_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
    
    def generate_final_report(self):
        """Generate final comprehensive report"""
        report_file = self.report_dir / f"validation_report_{self.timestamp}.json"
        
        # Calculate statistics
        total_sources = len(self.results)
        successful = len([r for r in self.results if r["status"] == "success"])
        partial = len([r for r in self.results if r["status"] == "partial"])
        failed = len([r for r in self.results if r["status"] == "failed"])
        
        total_articles = sum(r["final_result"]["articles_found"] for r in self.results)
        
        # Generate comprehensive report
        report = {
            "validation_info": {
                "timestamp": self.timestamp,
                "range": f"{self.start_source}-{self.end_source}",
                "total_sources": total_sources
            },
            "summary": {
                "successful": successful,
                "partial": partial,
                "failed": failed,
                "success_rate": round((successful / total_sources) * 100, 1) if total_sources > 0 else 0,
                "total_articles_found": total_articles
            },
            "detailed_results": self.results
        }
        
        # Save JSON report
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        self.log_message(f"Final report saved: {report_file}")
        return report
    
    def run_validation(self):
        """Run the validation process"""
        self.log_message(f"Starting validation of sources {self.start_source}-{self.end_source}")
        
        total_sources = self.end_source - self.start_source + 1
        
        for i in range(self.start_source - 1, min(self.end_source, len(self.sources))):
            try:
                result = self.validate_source(i)
                self.results.append(result)
                
                # Log progress
                completed = len(self.results)
                progress = (completed / total_sources) * 100
                status_icon = "✅" if result["status"] == "success" else "⚠️" if result["status"] == "partial" else "❌"
                self.log_message(f"{status_icon} {completed}/{total_sources} ({progress:.1f}%) - {result['source_id']}: {result['status']}")
                
                # Save progress every 10 sources
                if completed % 10 == 0:
                    self.save_progress()
                
            except Exception as e:
                self.log_message(f"Error validating source {i+1}: {str(e)}")
                continue
        
        # Generate final report
        report = self.generate_final_report()
        self.save_progress()  # Final save
        
        # Print summary
        self.log_message("=== VALIDATION COMPLETE ===")
        self.log_message(f"Total: {len(self.results)} sources")
        self.log_message(f"Success: {report['summary']['successful']} ({report['summary']['success_rate']}%)")
        self.log_message(f"Partial: {report['summary']['partial']}")
        self.log_message(f"Failed: {report['summary']['failed']}")
        self.log_message(f"Articles found: {report['summary']['total_articles_found']}")
        
        return report

def main():
    """Main execution function"""
    if len(sys.argv) > 1:
        if sys.argv[1] == "--help":
            print("Usage: python3 simple_validator_163_325.py [start] [end]")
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
    
    validator = SimpleValidator(start, end)
    validator.run_validation()

if __name__ == "__main__":
    main()