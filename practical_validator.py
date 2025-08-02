#!/usr/bin/env python3
"""
Practical Source Validator - focuses on working validation approaches
Uses direct database checks and simple testing
"""
import asyncio
import json
import sqlite3
import subprocess
import sys
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class PracticalValidator:
    """Practical validator that focuses on proven working approaches"""
    
    def __init__(self, report_dir: str = "reports/agent1"):
        self.report_dir = Path(report_dir)
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = "data/ainews.db"
        
        # Load sources
        with open('sources.json', 'r', encoding='utf-8') as f:
            self.all_sources = json.load(f)['sources']
        
        # Initialize
        self.session_start = datetime.now()
        
    def get_source_batch(self, start_idx: int, end_idx: int) -> List[Dict]:
        """Get a batch of sources by index range (1-based indexing)"""
        return self.all_sources[start_idx-1:end_idx]
    
    def get_existing_articles(self, source_id: str) -> List[Dict]:
        """Get existing articles for a source"""
        articles = []
        if not Path(self.db_path).exists():
            return articles
            
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.execute('''
                SELECT title, url, description, content, published_date, created_at
                FROM articles 
                WHERE source_id = ? 
                ORDER BY created_at DESC 
                LIMIT 5
            ''', (source_id,))
            
            for row in cursor.fetchall():
                articles.append({
                    "title": row[0],
                    "url": row[1], 
                    "description": row[2],
                    "content": row[3],
                    "published_date": row[4],
                    "created_at": row[5]
                })
            conn.close()
        except Exception as e:
            print(f"Error getting articles for {source_id}: {e}")
            
        return articles
    
    def assess_content_quality(self, articles: List[Dict]) -> Dict:
        """Assess the quality and relevance of articles"""
        if not articles:
            return {
                "quality": "none",
                "relevance": "none", 
                "avg_length": 0,
                "has_ai_content": False,
                "recency_score": 0
            }
        
        total_length = 0
        has_content = 0
        has_ai_keywords = 0
        recent_articles = 0
        
        ai_keywords = [
            'artificial intelligence', 'ai', 'machine learning', 'ml', 'deep learning',
            'neural network', 'automation', 'chatbot', 'llm', 'gpt', 'claude', 
            'openai', 'anthropic', 'transformer', 'nlp', 'computer vision',
            'robotics', 'algorithm', 'data science', 'predictive', 'intelligent'
        ]
        
        # Check recency - articles within last 30 days are considered recent
        cutoff_date = datetime.now() - timedelta(days=30)
        
        for article in articles:
            # Check content length
            content = article.get('content', '') or article.get('description', '') or ''
            content_length = len(content)
            total_length += content_length
            
            if content_length > 300:  # Has substantial content
                has_content += 1
            
            # Check AI relevance
            text_to_check = (
                (article.get('title', '') or '') + ' ' +
                (article.get('description', '') or '') + ' ' +
                (content[:1000] or '')  # First 1000 chars of content
            ).lower()
            
            if any(keyword in text_to_check for keyword in ai_keywords):
                has_ai_keywords += 1
                
            # Check recency
            try:
                if article.get('created_at'):
                    created_dt = datetime.fromisoformat(article['created_at'].replace('Z', '+00:00'))
                    if created_dt > cutoff_date:
                        recent_articles += 1
            except:
                pass
        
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
            
        # Recency score
        recency_score = recent_articles / len(articles) if articles else 0
        
        return {
            "quality": quality,
            "relevance": relevance,
            "avg_length": avg_length,
            "has_ai_content": has_ai_keywords > 0,
            "recency_score": recency_score
        }
    
    def test_firecrawl_direct(self, source_id: str, source_url: str) -> Dict:
        """Test source using direct Firecrawl API call"""
        result = {
            "method": "firecrawl_direct",
            "success": False,
            "links_found": 0,
            "error": None
        }
        
        try:
            # Check if we have Firecrawl API key
            api_key = os.getenv('FIRECRAWL_API_KEY')
            if not api_key:
                result["error"] = "No Firecrawl API key available"
                return result
            
            # Make a simple curl request to Firecrawl
            import requests
            
            headers = {
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            }
            
            data = {
                "url": source_url,
                "formats": ["links", "markdown"],
                "onlyMainContent": True,
                "timeout": 30
            }
            
            response = requests.post(
                'https://api.firecrawl.dev/v1/scrape',
                headers=headers,
                json=data,
                timeout=60
            )
            
            if response.status_code == 200:
                resp_data = response.json()
                
                # Check if we got links
                links = resp_data.get('data', {}).get('links', [])
                if links:
                    result["success"] = True
                    result["links_found"] = len(links)
                    result["sample_links"] = links[:5]  # First 5 links
                else:
                    result["error"] = "No links found in response"
                    
            else:
                result["error"] = f"HTTP {response.status_code}: {response.text[:200]}"
                
        except requests.exceptions.Timeout:
            result["error"] = "Request timeout"
        except Exception as e:
            result["error"] = f"Exception: {str(e)}"
            
        return result
    
    def check_mapping_completeness(self, source_id: str) -> Dict:
        """Check if source has proper mapping configuration"""
        mapping_file = Path(f"mappings/{source_id}.json")
        result = {
            "has_mapping": False,
            "selectors_complete": False,
            "issues": []
        }
        
        if not mapping_file.exists():
            result["issues"].append("missing_mapping_file")
            return result
            
        result["has_mapping"] = True
        
        try:
            with open(mapping_file, 'r') as f:
                mapping = json.load(f)
            
            selectors = mapping.get('selectors', {})
            required_selectors = ['link', 'title', 'text']
            
            missing = []
            for selector in required_selectors:
                if not selectors.get(selector):
                    missing.append(selector)
            
            if missing:
                result["issues"].extend([f"missing_{sel}_selector" for sel in missing])
            else:
                result["selectors_complete"] = True
                
        except Exception as e:
            result["issues"].append(f"mapping_parse_error: {str(e)}")
            
        return result
    
    async def validate_source_comprehensive(self, source_id: str) -> Dict:
        """Comprehensive validation of a single source"""
        source = next((s for s in self.all_sources if s['id'] == source_id), None)
        if not source:
            return {"error": f"Source {source_id} not found"}
        
        result = {
            "source_id": source_id,
            "source_name": source['name'],
            "source_url": source['url'],
            "validation_timestamp": datetime.now().isoformat(),
            "status": "unknown",
            "existing_articles": {
                "count": 0,
                "quality_assessment": {}
            },
            "mapping_check": {},
            "firecrawl_test": {},
            "recommendations": []
        }
        
        print(f"\n🔍 Validating source: {source_id} ({source['name']})")
        
        # 1. Check existing articles
        print("  📚 Checking existing articles...")
        existing_articles = self.get_existing_articles(source_id)
        result["existing_articles"]["count"] = len(existing_articles)
        
        if existing_articles:
            quality = self.assess_content_quality(existing_articles)
            result["existing_articles"]["quality_assessment"] = quality
            result["existing_articles"]["sample_titles"] = [
                art.get('title', 'No title')[:100] for art in existing_articles[:3]
            ]
            
            # If we have recent, quality articles, mark as working
            if (quality["quality"] in ["good", "medium"] and 
                quality["relevance"] in ["high", "medium"] and
                quality["recency_score"] > 0.3):
                result["status"] = "working"
                result["recommendations"].append("Source appears to be working well")
                print(f"  ✅ Source working: {len(existing_articles)} articles, quality={quality['quality']}")
                return result
        
        # 2. Check mapping configuration
        print("  🗺️ Checking mapping configuration...")
        mapping_check = self.check_mapping_completeness(source_id)
        result["mapping_check"] = mapping_check
        
        if not mapping_check["selectors_complete"]:
            result["recommendations"].extend([
                f"Fix mapping issues: {', '.join(mapping_check['issues'])}"
            ])
        
        # 3. Test with Firecrawl directly
        print("  🔥 Testing with Firecrawl...")
        firecrawl_test = self.test_firecrawl_direct(source_id, source['url'])
        result["firecrawl_test"] = firecrawl_test
        
        if firecrawl_test["success"]:
            if firecrawl_test["links_found"] > 0:
                result["status"] = "potential"
                result["recommendations"].append(
                    f"Firecrawl found {firecrawl_test['links_found']} links - source may work with proper configuration"
                )
            else:
                result["status"] = "problematic"
                result["recommendations"].append("Firecrawl succeeded but found no links")
        else:
            result["status"] = "problematic"
            result["recommendations"].append(f"Firecrawl failed: {firecrawl_test['error']}")
        
        # 4. Final assessment and recommendations
        if result["status"] == "unknown":
            if len(existing_articles) > 0:
                result["status"] = "partially_working"
                result["recommendations"].append("Has some articles but quality/recency issues")
            else:
                result["status"] = "not_working"
                result["recommendations"].append("No articles found and Firecrawl tests failed")
        
        return result
    
    async def validate_batch(self, start_idx: int, end_idx: int) -> Dict:
        """Validate a batch of sources comprehensively"""
        sources_batch = self.get_source_batch(start_idx, end_idx)
        
        print(f"\n🚀 Starting comprehensive validation of sources {start_idx}-{end_idx}")
        print(f"Total sources in batch: {len(sources_batch)}")
        
        batch_results = []
        working = 0
        potential = 0
        partially_working = 0
        problematic = 0
        not_working = 0
        
        for i, source in enumerate(sources_batch, start_idx):
            source_id = source['id']
            print(f"\nProgress: {i-start_idx+1}/{len(sources_batch)}")
            
            try:
                result = await self.validate_source_comprehensive(source_id)
                batch_results.append(result)
                
                # Update counters based on status
                status = result.get("status", "unknown")
                if status == "working":
                    working += 1
                elif status == "potential":
                    potential += 1
                elif status == "partially_working":
                    partially_working += 1
                elif status == "problematic":
                    problematic += 1
                else:
                    not_working += 1
                
                # Save interim results every 20 sources
                if (i - start_idx + 1) % 20 == 0:
                    await self.save_interim_report(batch_results, start_idx, end_idx)
                    
            except Exception as e:
                error_result = {
                    "source_id": source_id,
                    "status": "error",
                    "error": str(e),
                    "validation_timestamp": datetime.now().isoformat()
                }
                batch_results.append(error_result)
                not_working += 1
                print(f"❌ Exception validating {source_id}: {e}")
        
        # Final batch summary
        total = len(batch_results)
        summary = {
            "validation_type": "comprehensive",
            "batch_range": f"{start_idx}-{end_idx}",
            "total_processed": total,
            "working": working,
            "potential": potential,
            "partially_working": partially_working,
            "problematic": problematic,
            "not_working": not_working,
            "success_rate": f"{(working + potential + partially_working) / total * 100:.1f}%",
            "working_rate": f"{working / total * 100:.1f}%",
            "session_duration": str(datetime.now() - self.session_start),
            "validation_timestamp": datetime.now().isoformat(),
            "results": batch_results
        }
        
        return summary
    
    async def save_interim_report(self, results: List[Dict], start_idx: int, end_idx: int):
        """Save interim results during processing"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = self.report_dir / f"interim_comprehensive_{start_idx}_{end_idx}_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        print(f"💾 Interim report saved: {filename}")
    
    async def save_final_report(self, batch_summary: Dict):
        """Save final validation report"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = self.report_dir / f"comprehensive_validation_report_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(batch_summary, f, indent=2, ensure_ascii=False)
        
        print(f"\n📊 Final report saved: {filename}")
        
        # Also save a human-readable summary
        summary_file = self.report_dir / f"validation_summary_{timestamp}.txt"
        with open(summary_file, 'w', encoding='utf-8') as f:
            f.write(f"AI News Parser - Comprehensive Source Validation Report\n")
            f.write(f"{'='*60}\n\n")
            f.write(f"Batch Range: {batch_summary['batch_range']}\n")
            f.write(f"Total Processed: {batch_summary['total_processed']}\n")
            f.write(f"Working: {batch_summary['working']} ({batch_summary['working_rate']})\n")
            f.write(f"Potential: {batch_summary['potential']}\n")
            f.write(f"Partially Working: {batch_summary['partially_working']}\n")
            f.write(f"Problematic: {batch_summary['problematic']}\n")
            f.write(f"Not Working: {batch_summary['not_working']}\n")
            f.write(f"Overall Success Rate: {batch_summary['success_rate']}\n")
            f.write(f"Session Duration: {batch_summary['session_duration']}\n")
            f.write(f"\nGenerated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            
            # Add summary by status
            f.write(f"\n{'='*60}\n")
            f.write("DETAILED RESULTS BY STATUS\n")
            f.write(f"{'='*60}\n")
            
            status_groups = {
                "working": [],
                "potential": [],
                "partially_working": [],
                "problematic": [],
                "not_working": []
            }
            
            for result in batch_summary['results']:
                status = result.get('status', 'unknown')
                if status in status_groups:
                    status_groups[status].append(result)
            
            for status, sources in status_groups.items():
                if sources:
                    f.write(f"\n{status.upper().replace('_', ' ')} ({len(sources)} sources):\n")
                    f.write("-" * 40 + "\n")
                    for source in sources:
                        f.write(f"• {source['source_id']}\n")
                        if 'recommendations' in source:
                            for rec in source['recommendations'][:2]:  # Max 2 recommendations
                                f.write(f"  - {rec}\n")


async def main():
    """Main validation function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Comprehensive AI News Parser source validation')
    parser.add_argument('--start', type=int, default=1, help='Start index (1-based)')
    parser.add_argument('--end', type=int, default=162, help='End index (inclusive)')
    
    args = parser.parse_args()
    
    validator = PracticalValidator()
    
    try:
        batch_summary = await validator.validate_batch(args.start, args.end)
        await validator.save_final_report(batch_summary)
        
        print(f"\n🎉 Comprehensive validation completed!")
        print(f"Overall success rate: {batch_summary['success_rate']}")
        print(f"Working sources: {batch_summary['working']}")
        print(f"Potential sources: {batch_summary['potential']}")
        print(f"Partially working: {batch_summary['partially_working']}")
        print(f"Problematic: {batch_summary['problematic']}")
        print(f"Not working: {batch_summary['not_working']}")
        
    except KeyboardInterrupt:
        print("\n⏹️ Validation interrupted by user")
    except Exception as e:
        print(f"\n❌ Validation failed with error: {e}")
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())