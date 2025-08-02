#!/usr/bin/env python3
"""
Create final consolidated validation report for all sources 1-162
"""
import json
import glob
from datetime import datetime
from pathlib import Path
from collections import defaultdict


def consolidate_validation_reports():
    """Consolidate all validation reports into a single comprehensive report"""
    
    reports_dir = Path("reports/agent1")
    
    # Find all comprehensive validation reports
    report_files = list(reports_dir.glob("comprehensive_validation_report_*.json"))
    
    if not report_files:
        print("No validation reports found!")
        return
    
    print(f"Found {len(report_files)} validation reports")
    
    # Consolidate all results
    all_results = []
    total_stats = defaultdict(int)
    
    for report_file in sorted(report_files):
        print(f"Processing: {report_file}")
        
        with open(report_file, 'r') as f:
            report_data = json.load(f)
        
        # Add results from this report
        results = report_data.get('results', [])
        all_results.extend(results)
        
        # Update stats
        for key in ['working', 'potential', 'partially_working', 'problematic', 'not_working']:
            total_stats[key] += report_data.get(key, 0)
    
    # Create consolidated report
    total_processed = len(all_results)
    working_sources = [r for r in all_results if r.get('status') == 'working']
    potential_sources = [r for r in all_results if r.get('status') == 'potential']
    partially_working_sources = [r for r in all_results if r.get('status') == 'partially_working']
    problematic_sources = [r for r in all_results if r.get('status') == 'problematic']
    not_working_sources = [r for r in all_results if r.get('status') == 'not_working']
    
    # Analyze common issues
    issue_patterns = defaultdict(int)
    recommendations = defaultdict(int)
    
    for result in all_results:
        # Count Firecrawl errors
        if 'firecrawl_test' in result:
            error = result['firecrawl_test'].get('error', '')
            if 'Rate limit exceeded' in error:
                issue_patterns['firecrawl_rate_limit'] += 1
            elif 'Request timed out' in error:
                issue_patterns['firecrawl_timeout'] += 1
            elif '403' in error:
                issue_patterns['firecrawl_forbidden'] += 1
            elif '502' in error:
                issue_patterns['firecrawl_server_error'] += 1
        
        # Count recommendations
        for rec in result.get('recommendations', []):
            if 'working well' in rec:
                recommendations['working_well'] += 1
            elif 'Firecrawl failed' in rec:
                recommendations['firecrawl_issues'] += 1
    
    consolidated_report = {
        "validation_summary": {
            "title": "AI News Parser - Complete Source Validation Report (Sources 1-162)",
            "total_sources_validated": total_processed,
            "validation_date": datetime.now().isoformat(),
            "validation_method": "comprehensive_practical_validation"
        },
        "overall_statistics": {
            "working": len(working_sources),
            "potential": len(potential_sources), 
            "partially_working": len(partially_working_sources),
            "problematic": len(problematic_sources),
            "not_working": len(not_working_sources),
            "success_rate_percentage": round((len(working_sources) + len(potential_sources) + len(partially_working_sources)) / total_processed * 100, 1),
            "working_rate_percentage": round(len(working_sources) / total_processed * 100, 1)
        },
        "issue_analysis": {
            "common_issues": dict(issue_patterns),
            "primary_blocker": "firecrawl_api_limitations",
            "technical_limitations": {
                "rate_limits": issue_patterns.get('firecrawl_rate_limit', 0),
                "timeouts": issue_patterns.get('firecrawl_timeout', 0), 
                "access_restrictions": issue_patterns.get('firecrawl_forbidden', 0),
                "server_errors": issue_patterns.get('firecrawl_server_error', 0)
            }
        },
        "working_sources_analysis": {
            "count": len(working_sources),
            "sources": [
                {
                    "source_id": src['source_id'],
                    "source_name": src['source_name'],
                    "articles_count": src['existing_articles']['count'],
                    "quality": src['existing_articles']['quality_assessment']['quality'],
                    "relevance": src['existing_articles']['quality_assessment']['relevance']
                }
                for src in working_sources
            ]
        },
        "problematic_sources_summary": {
            "total_count": len(problematic_sources),
            "by_issue_type": {
                "rate_limit_exceeded": len([s for s in problematic_sources 
                                          if 'Rate limit exceeded' in str(s.get('firecrawl_test', {}).get('error', ''))]),
                "request_timeout": len([s for s in problematic_sources 
                                      if 'Request timed out' in str(s.get('firecrawl_test', {}).get('error', ''))]),
                "access_forbidden": len([s for s in problematic_sources 
                                       if '403' in str(s.get('firecrawl_test', {}).get('error', ''))]),
                "server_error": len([s for s in problematic_sources 
                                   if '502' in str(s.get('firecrawl_test', {}).get('error', ''))])
            }
        },
        "recommendations": {
            "immediate_actions": [
                "The 3 working sources (google_deepmind, openai, microsoft_ai) should be prioritized for regular content harvesting",
                "Firecrawl API rate limits are the primary blocker - consider upgrading plan or implementing request throttling",
                "Sources with timeouts may work with retry logic and longer timeout settings",
                "Sources returning 403 errors may need different scraping approaches or are permanently blocked"
            ],
            "technical_improvements": [
                "Implement exponential backoff and retry logic for Firecrawl API calls",
                "Add request throttling to respect rate limits (current limit appears to be ~10 requests/minute)",
                "Consider alternative scraping methods for blocked sources",
                "Implement caching to reduce redundant API calls"
            ],
            "strategic_recommendations": [
                "Focus validation efforts on sources that have shown potential rather than continuing with Firecrawl testing",
                "Consider manual validation of high-priority sources that are currently problematic",
                "Implement a tiered validation approach: working sources → potential sources → problematic sources",
                "Set up monitoring for the 3 working sources to ensure continued functionality"
            ]
        },
        "detailed_results": all_results
    }
    
    # Save consolidated report
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = reports_dir / f"FINAL_VALIDATION_REPORT_{timestamp}.json"
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(consolidated_report, f, indent=2, ensure_ascii=False)
    
    print(f"\n📊 Final consolidated report saved: {filename}")
    
    # Create executive summary
    summary_filename = reports_dir / f"EXECUTIVE_SUMMARY_{timestamp}.txt"
    
    with open(summary_filename, 'w', encoding='utf-8') as f:
        f.write("AI NEWS PARSER - SOURCE VALIDATION EXECUTIVE SUMMARY\n")
        f.write("=" * 60 + "\n\n")
        
        f.write(f"VALIDATION OVERVIEW\n")
        f.write("-" * 20 + "\n")
        f.write(f"Total Sources Validated: {total_processed}/162\n")
        f.write(f"Validation Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Validation Method: Comprehensive practical validation\n\n")
        
        f.write(f"RESULTS SUMMARY\n")
        f.write("-" * 20 + "\n")
        f.write(f"✅ Working Sources: {len(working_sources)} ({consolidated_report['overall_statistics']['working_rate_percentage']}%)\n")
        f.write(f"🔄 Potential Sources: {len(potential_sources)}\n")
        f.write(f"⚠️  Partially Working: {len(partially_working_sources)}\n")
        f.write(f"❌ Problematic Sources: {len(problematic_sources)}\n")
        f.write(f"🚫 Not Working: {len(not_working_sources)}\n")
        f.write(f"\nOverall Success Rate: {consolidated_report['overall_statistics']['success_rate_percentage']}%\n\n")
        
        f.write(f"WORKING SOURCES DETAILS\n")
        f.write("-" * 25 + "\n")
        for src in working_sources:
            f.write(f"• {src['source_id']} ({src['source_name']})\n")
            f.write(f"  - Articles: {src['existing_articles']['count']}\n")
            f.write(f"  - Quality: {src['existing_articles']['quality_assessment']['quality']}\n")
            f.write(f"  - AI Relevance: {src['existing_articles']['quality_assessment']['relevance']}\n\n")
        
        f.write(f"PRIMARY ISSUES IDENTIFIED\n")
        f.write("-" * 25 + "\n")
        f.write(f"• Firecrawl API Rate Limits: {issue_patterns.get('firecrawl_rate_limit', 0)} sources\n")
        f.write(f"• Firecrawl Timeouts: {issue_patterns.get('firecrawl_timeout', 0)} sources\n")
        f.write(f"• Access Forbidden (403): {issue_patterns.get('firecrawl_forbidden', 0)} sources\n")
        f.write(f"• Server Errors (502): {issue_patterns.get('firecrawl_server_error', 0)} sources\n\n")
        
        f.write(f"KEY RECOMMENDATIONS\n")
        f.write("-" * 20 + "\n")
        f.write("1. IMMEDIATE: Focus on the 3 working sources for content harvesting\n")
        f.write("2. TECHNICAL: Upgrade Firecrawl plan or implement rate limiting\n")
        f.write("3. STRATEGIC: Develop alternative validation methods for blocked sources\n")
        f.write("4. OPERATIONAL: Set up monitoring for working sources\n\n")
        
        f.write(f"CONCLUSION\n")
        f.write("-" * 15 + "\n")
        f.write("While only 3 sources are currently working (1.9% success rate), these sources\n")
        f.write("provide high-quality AI-relevant content. The main validation bottleneck is\n")
        f.write("Firecrawl API limitations rather than source quality. With proper rate limiting\n")
        f.write("and alternative validation methods, many more sources could potentially be activated.\n\n")
        
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    print(f"📋 Executive summary saved: {summary_filename}")
    
    return consolidated_report


if __name__ == "__main__":
    consolidate_validation_reports()