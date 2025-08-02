#!/usr/bin/env python3
"""
Production runner for AI News Parser
Runs system with production settings and monitoring
"""
import asyncio
import time
import signal
import sys
from datetime import datetime
from unified_crawl_parser import UnifiedCrawlParser
from centralized_logging import get_logger
from database import Database

logger = get_logger('production_runner')

class ProductionRunner:
    def __init__(self, max_sources=50):
        self.max_sources = max_sources
        self.parser = UnifiedCrawlParser()
        self.db = Database()
        self.running = True
        self.start_time = None
        self.results = None
        
    def signal_handler(self, signum, frame):
        """Handle graceful shutdown"""
        logger.info("Received shutdown signal, stopping gracefully...")
        self.running = False
        
    async def run_production_parsing(self):
        """Run production parsing with monitoring"""
        logger.info("Starting production parsing run", max_sources=self.max_sources)
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
        self.start_time = time.time()
        
        try:
            # Run parsing with production settings
            self.results = await self.parser.parse_sources(
                source_ids=None,  # All sources
                limit=self.max_sources,  # Limit for testing
                days_back=3  # Last 3 days
            )
            
            duration = time.time() - self.start_time
            
            # Log results
            logger.info("Production parsing completed", 
                       duration=duration,
                       sources_processed=self.results['sources_processed'],
                       articles_found=self.results['total_articles_found'],
                       articles_saved=self.results['total_articles_saved'])
            
            self.print_production_report()
            return self.results
            
        except Exception as e:
            logger.error("Production parsing failed", exc_info=e)
            raise
    
    def print_production_report(self):
        """Print detailed production report"""
        if not self.results:
            return
            
        duration = time.time() - self.start_time
        
        print("\n" + "="*80)
        print("🏭 PRODUCTION PARSING REPORT")
        print("="*80)
        print(f"Run Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Duration: {duration:.1f} seconds ({duration/60:.1f} minutes)")
        print(f"Max Sources Limit: {self.max_sources}")
        
        print(f"\n📊 PROCESSING SUMMARY:")
        print(f"  Sources Processed: {self.results['sources_processed']}")
        print(f"  Sources Successful: {self.results['sources_successful']}")  
        print(f"  Sources Failed: {self.results['sources_failed']}")
        print(f"  Success Rate: {(self.results['sources_successful']/self.results['sources_processed']*100):.1f}%")
        
        print(f"\n📰 ARTICLE SUMMARY:")
        print(f"  Articles Found: {self.results['total_articles_found']}")
        print(f"  Articles Saved: {self.results['total_articles_saved']}")
        print(f"  Articles Filtered: {self.results['total_articles_filtered']}")
        if self.results['total_articles_found'] > 0:
            save_rate = (self.results['total_articles_saved'] / self.results['total_articles_found']) * 100
            print(f"  Save Rate: {save_rate:.1f}%")
        
        print(f"\n⚡ PERFORMANCE METRICS:")
        if self.results['sources_processed'] > 0:
            avg_time = duration / self.results['sources_processed']
            print(f"  Average Time per Source: {avg_time:.1f} seconds")
            
        # Estimate full system performance
        total_sources = 323
        if self.results['sources_processed'] > 0:
            estimated_full_time = (total_sources / self.results['sources_processed']) * duration
            print(f"  Estimated Time for All 323 Sources: {estimated_full_time/60:.1f} minutes")
        
        print(f"\n🔧 FIRECRAWL USAGE:")
        concurrent_crawls = 2
        estimated_browsers = self.results['sources_processed'] * 6
        print(f"  Concurrent Crawls: {concurrent_crawls}")
        print(f"  Estimated Browsers Used: {estimated_browsers}/50")
        print(f"  Browser Utilization: {(estimated_browsers/50)*100:.1f}%")
        
        print(f"\n❌ FAILED SOURCES:")
        failed_count = 0
        for source_id, result in self.results['source_results'].items():
            if not result['success']:
                failed_count += 1
                if failed_count <= 10:  # Show first 10 failures
                    print(f"  {source_id:20} | {result['error'][:50]}")
        
        if failed_count > 10:
            print(f"  ... and {failed_count - 10} more failures")
        
        print(f"\n✅ TOP PERFORMING SOURCES:")
        successful_sources = [(sid, r) for sid, r in self.results['source_results'].items() 
                             if r['success'] and r['articles_found'] > 0]
        successful_sources.sort(key=lambda x: x[1]['articles_found'], reverse=True)
        
        for i, (source_id, result) in enumerate(successful_sources[:10]):
            print(f"  {i+1:2d}. {source_id:20} | Found: {result['articles_found']:3d} | Saved: {result['articles_saved']:3d}")
        
        print("="*80)

async def main():
    """Main entry point"""
    max_sources = 50  # Start with 50 sources for testing
    
    if len(sys.argv) > 1:
        try:
            max_sources = int(sys.argv[1])
        except ValueError:
            print(f"Invalid max_sources: {sys.argv[1]}")
            sys.exit(1)
    
    runner = ProductionRunner(max_sources=max_sources)
    
    try:
        results = await runner.run_production_parsing()
        return 0
    except KeyboardInterrupt:
        print("\n⚠️  Production run interrupted by user")
        return 1
    except Exception as e:
        print(f"\n❌ Production run failed: {e}")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)