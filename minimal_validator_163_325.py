#!/usr/bin/env python3
"""
Minimal validation script for AI news sources 163-325
Uses only essential system components with basic logging
"""

import asyncio
import json
import time
import sys
import os
from datetime import datetime
from pathlib import Path
import traceback
import logging

# Import centralized logging system
from centralized_logging import get_logger

logger = get_logger(__name__)

# Add the current directory to path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import core modules with error handling
try:
    from database import Database
    logger.info("✅ Database module imported successfully")
except ImportError as e:
    logger.error(f"❌ Failed to import Database: {e}")
    sys.exit(1)

class MinimalValidator:
    def __init__(self, start_source=163, end_source=325):
        self.start_source = start_source
        self.end_source = end_source
        self.results = []
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.report_dir = Path("reports/agent2")
        self.report_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize database
        try:
            self.db = Database()
            logger.info("✅ Database connection established")
        except Exception as e:
            logger.error(f"❌ Failed to initialize database: {e}")
            sys.exit(1)
        
        # Load sources
        with open('sources.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
            self.sources = data['sources']
            
        logger.info(f"Initialized validator for sources {start_source}-{end_source}")
        logger.info(f"Total sources available: {len(self.sources)}")
        
    def log_message(self, message):
        """Log message with timestamp"""
        logger.info(message)
        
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
    
    def check_source_basic(self, source_id: str, source_url: str) -> dict:
        """Basic check of source - mapping exists and URL is valid"""
        result = {
            "success": False,
            "articles_found": 0,
            "content_quality": "none",
            "error": None,
            "execution_time": 0,
            "mapping_exists": False,
            "url_accessible": False
        }
        
        start_time = time.time()
        
        try:
            # Check if mapping exists
            mapping = self.load_mapping(source_id)
            if mapping:
                result["mapping_exists"] = True
                self.log_message(f"✅ Mapping found for {source_id}")
                
                # Basic URL validation
                if source_url and source_url.startswith(('http://', 'https://')):
                    result["url_accessible"] = True
                    self.log_message(f"✅ URL format valid for {source_id}")
                    
                    # If we have both mapping and valid URL, consider it potentially working
                    result["success"] = True
                    result["articles_found"] = 1  # Estimated - we can't test without full scraper
                    result["content_quality"] = "unknown"  # Would need actual test
                else:
                    result["error"] = "Invalid URL format"
            else:
                result["error"] = "No mapping file found"
                
        except Exception as e:
            result["error"] = str(e)
        
        result["execution_time"] = time.time() - start_time
        return result
    
    def validate_source(self, source_index: int) -> dict:
        """Validate a single source with basic checks"""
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
                "relevance": "unknown"
            },
            "issues_found": [],
            "fixes_applied": [],
            "notes": "",
            "execution_time": 0,
            "mapping_exists": False,
            "url_valid": False
        }
        
        try:
            # Basic validation check
            check_result = self.check_source_basic(source_id, source['url'])
            
            result["execution_time"] = check_result["execution_time"]
            result["mapping_exists"] = check_result["mapping_exists"]
            result["url_valid"] = check_result["url_accessible"]
            
            if check_result["success"]:
                # Basic success - has mapping and valid URL
                result["status"] = "potential_success"  # Can't verify articles without full test
                result["final_result"]["articles_found"] = 1  # Estimated
                result["final_result"]["content_quality"] = "unknown"
                result["final_result"]["relevance"] = "unknown"
                result["notes"] = f"Has mapping and valid URL - likely working"
            else:
                # Failed basic checks
                error = check_result["error"]
                if "mapping" in error.lower():
                    result["issues_found"].append("no_mapping")
                elif "url" in error.lower():
                    result["issues_found"].append("invalid_url")
                else:
                    result["issues_found"].append("basic_validation_error")
                    
                result["notes"] = f"Basic validation failed: {error}"
        
        except Exception as e:
            result["issues_found"].append("validation_error")
            result["notes"] = f"Validation error: {str(e)}"
            self.log_message(f"Error validating {source_id}: {e}")
        
        return result
    
    def save_interim_report(self, completed_sources: int):
        """Save interim report for progress tracking"""
        interim_file = self.report_dir / f"interim_minimal_validation_{self.start_source}_{self.end_source}_{self.timestamp}.json"
        
        report = {
            "validation_info": {
                "timestamp": self.timestamp,
                "range": f"{self.start_source}-{self.end_source}",
                "completed": completed_sources,
                "total": self.end_source - self.start_source + 1,
                "progress_percent": round((completed_sources / (self.end_source - self.start_source + 1)) * 100, 1),
                "validator_type": "minimal_basic_checks"
            },
            "results": self.results
        }
        
        with open(interim_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
            
        self.log_message(f"Interim report saved: {interim_file}")
    
    def generate_final_report(self):
        """Generate comprehensive final report"""
        report_file = self.report_dir / f"minimal_validation_report_{self.timestamp}.json"
        summary_file = self.report_dir / f"minimal_validation_summary_{self.timestamp}.txt"
        
        # Calculate statistics
        total_sources = len(self.results)
        potential_success = len([r for r in self.results if r["status"] == "potential_success"])
        failed = len([r for r in self.results if r["status"] == "failed"])
        
        has_mapping = len([r for r in self.results if r["mapping_exists"]])
        has_valid_url = len([r for r in self.results if r["url_valid"]])
        
        # Create comprehensive report
        report = {
            "validation_info": {
                "timestamp": self.timestamp,
                "range": f"{self.start_source}-{self.end_source}",
                "total_sources": total_sources,
                "validator_type": "minimal_basic_checks",
                "note": "This is a basic validation checking mappings and URLs. Full scraping test needed for actual functionality."
            },
            "summary": {
                "potential_success": potential_success,
                "failed": failed,
                "success_rate_estimate": round((potential_success / total_sources) * 100, 1) if total_sources > 0 else 0,
                "sources_with_mapping": has_mapping,
                "sources_with_valid_url": has_valid_url,
                "mapping_coverage": round((has_mapping / total_sources) * 100, 1) if total_sources > 0 else 0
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
AI News Sources Minimal Validation Report (Sources {self.start_source}-{self.end_source})
Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

*** NOTE: This is a BASIC validation checking only mappings and URLs ***
*** Full scraping test is needed to verify actual functionality ***

=== SUMMARY ===
Total Sources Validated: {total_sources}
Potential Success (has mapping + valid URL): {potential_success} ({report['summary']['success_rate_estimate']}%)
Failed Basic Checks: {failed}

=== CONFIGURATION STATUS ===
- Sources with mapping files: {has_mapping} ({report['summary']['mapping_coverage']}%)
- Sources with valid URLs: {has_valid_url} ({round((has_valid_url / total_sources) * 100, 1)}%)

=== COMMON ISSUES ===
"""
        
        # Add common issues
        issues = self._analyze_common_issues()
        for issue, count in issues.items():
            summary += f"- {issue}: {count} sources\n"
        
        summary += f"""
=== RECOMMENDATIONS ===
"""
        recommendations = self._generate_recommendations()
        for rec in recommendations:
            summary += f"- {rec}\n"
        
        summary += f"""
=== NEXT STEPS ===
1. Create missing mapping files for {total_sources - has_mapping} sources
2. Fix invalid URLs for {total_sources - has_valid_url} sources  
3. Run full scraping validation to test actual functionality
4. Apply auto-fixes where possible
"""
        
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
        
        no_mapping = len([r for r in self.results if not r["mapping_exists"]])
        invalid_url = len([r for r in self.results if not r["url_valid"]])
        
        if no_mapping > 0:
            recommendations.append(f"Create mapping files for {no_mapping} sources without mappings")
        if invalid_url > 0:
            recommendations.append(f"Fix or verify URLs for {invalid_url} sources")
        
        recommendations.append("Run full web scraping validation to test actual article extraction")
        recommendations.append("Apply auto-fix tools to improve source configurations")
        
        return recommendations
    
    def run_validation(self):
        """Run the validation process"""
        start_time = time.time()
        self.log_message(f"Starting minimal validation of sources {self.start_source}-{self.end_source}")
        
        total_sources = self.end_source - self.start_source + 1
        
        for i in range(self.start_source - 1, min(self.end_source, len(self.sources))):
            try:
                result = self.validate_source(i)
                self.results.append(result)
                
                # Log progress
                completed = len(self.results)
                progress = (completed / total_sources) * 100
                status_icon = "✅" if result["status"] == "potential_success" else "❌"
                self.log_message(f"{status_icon} {completed}/{total_sources} ({progress:.1f}%) - {result['source_id']}: {result['status']}")
                
                # Save interim report every 50 sources
                if completed % 50 == 0:
                    self.save_interim_report(completed)
                
            except Exception as e:
                self.log_message(f"Error validating source {i+1}: {str(e)}")
                continue
        
        # Generate final report
        execution_time = time.time() - start_time
        report = self.generate_final_report()
        
        # Print final summary
        self.log_message("=== VALIDATION COMPLETE ===")
        self.log_message(f"Total time: {execution_time:.1f}s")
        self.log_message(f"Total: {len(self.results)} sources")
        self.log_message(f"Potential Success: {report['summary']['potential_success']} ({report['summary']['success_rate_estimate']}%)")
        self.log_message(f"Failed: {report['summary']['failed']}")
        self.log_message(f"Mapping Coverage: {report['summary']['mapping_coverage']}%")
        
        return report

def main():
    """Main execution function"""
    if len(sys.argv) > 1:
        if sys.argv[1] == "--help":
            print("Usage: python3 minimal_validator_163_325.py [start] [end]")
            print("Default: validates sources 163-325")
            print("")
            print("This is a BASIC validator that only checks:")
            print("- Mapping file exists")
            print("- URL format is valid")
            print("- Does NOT test actual scraping functionality")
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
    
    validator = MinimalValidator(start, end)
    validator.run_validation()

if __name__ == "__main__":
    main()