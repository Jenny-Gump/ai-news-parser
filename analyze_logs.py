#!/usr/bin/env python3
"""
Analyze logs from full crawl run to identify error patterns
"""
import json
import re
from collections import defaultdict, Counter
from datetime import datetime

def analyze_crawl_logs():
    """Analyze crawl logs with detailed categorization"""
    errors = defaultdict(list)
    sources_processed = set()
    sources_successful = set()
    sources_failed = set()
    articles_stats = defaultdict(int)
    error_types = Counter()
    
    # Additional tracking
    sources_with_zero_articles = set()
    firecrawl_errors = Counter()
    
    # Read main log
    with open('logs/ai_news_parser.log', 'r') as f:
        for line in f:
            try:
                log = json.loads(line)
                
                # Track sources
                if 'context' in log.get('extra', {}):
                    source_id = log['extra']['context'].get('source_id')
                    if source_id:
                        sources_processed.add(source_id)
                
                # Track errors
                if log['level'] == 'ERROR':
                    msg = log['message']
                    source_id = None
                    if 'context' in log.get('extra', {}):
                        source_id = log['extra']['context'].get('source_id')
                    
                    # Categorize error
                    if 'Failed to start crawl' in msg:
                        status = log['extra'].get('status_code', 'Unknown')
                        error = log['extra'].get('error', 'Unknown')
                        error_types[f'Crawl Start Failed: {status} - {error}'] += 1
                        if source_id:
                            errors['crawl_start_failed'].append({
                                'source': source_id,
                                'status': status,
                                'error': error
                            })
                            sources_failed.add(source_id)
                    
                    elif 'Exception starting crawl' in msg:
                        error_types['Exception starting crawl'] += 1
                        if source_id:
                            errors['crawl_exception'].append({
                                'source': source_id,
                                'error': 'Exception'
                            })
                            sources_failed.add(source_id)
                
                # Track successful crawls
                if 'Crawl started successfully' in log.get('message', ''):
                    if 'extra' in log and 'source_id' in log['extra']:
                        source_id = log['extra']['source_id']
                        sources_successful.add(source_id)
                
                # Track article stats
                if 'Filtered articles by date' in log.get('message', ''):
                    extra = log.get('extra', {})
                    articles_stats['total_found'] += extra.get('total_articles', 0)
                    articles_stats['fresh_articles'] += extra.get('fresh_articles', 0)
                    articles_stats['filtered_out'] += extra.get('filtered_out', 0)
                
                # Track crawl completions
                if 'Crawl completed successfully' in log.get('message', ''):
                    extra = log.get('extra', {})
                    total_items = extra.get('total_items', 0)
                    source_id = extra.get('source_id')
                    if source_id and total_items == 0:
                        errors['zero_items'].append({
                            'source': source_id,
                            'duration': extra.get('duration', 0)
                        })
                    elif source_id and total_items == 1:
                        errors['single_item'].append({
                            'source': source_id,
                            'duration': extra.get('duration', 0)
                        })
                        
                # Track 502 errors
                if '502' in str(log):
                    source_id = None
                    if 'context' in log.get('extra', {}):
                        source_id = log['extra']['context'].get('source_id')
                    if source_id:
                        firecrawl_errors['502 Gateway Error'] += 1
                        errors['gateway_errors'].append(source_id)
                        sources_failed.add(source_id)
                        
                # Track sources with zero saved articles  
                if 'Filtered articles by date' in log.get('message', ''):
                    extra = log.get('extra', {})
                    context = extra.get('context', {})
                    source_id = context.get('source_id')
                    total = extra.get('total_articles', 0)
                    fresh = extra.get('fresh_articles', 0)
                    
                    if source_id and total > 0 and fresh == 0:
                        sources_with_zero_articles.add(source_id)
                
            except json.JSONDecodeError:
                continue
    
    # Generate report
    print("="*80)
    print("CRAWL ERROR ANALYSIS REPORT")
    print("="*80)
    print(f"\nRun Time: {datetime.now()}")
    print(f"\nOVERALL STATISTICS:")
    print(f"  Total sources: 323")
    print(f"  Sources processed: {len(sources_processed)}")
    print(f"  Sources successful: {len(sources_successful)}")
    print(f"  Sources failed: {len(sources_failed)}")
    print(f"  Success rate: {len(sources_successful)/323*100:.1f}%")
    
    print(f"\nARTICLE STATISTICS:")
    print(f"  Total articles found: {articles_stats['total_found']}")
    print(f"  Fresh articles (within date): {articles_stats['fresh_articles']}")
    print(f"  Articles filtered by date: {articles_stats['filtered_out']}")
    
    print(f"\nERROR CATEGORIES:")
    for error_type, count in error_types.most_common():
        print(f"  {error_type}: {count}")
    
    print(f"\n1. CRAWL START FAILURES (400 Bad Request):")
    if errors['crawl_start_failed']:
        # Group by error message
        by_error = defaultdict(list)
        for err in errors['crawl_start_failed']:
            by_error[err['error']].append(err['source'])
        
        for error_msg, sources in by_error.items():
            print(f"\n  Error: {error_msg}")
            print(f"  Affected sources ({len(sources)}):")
            for i, source in enumerate(sources[:10]):
                print(f"    - {source}")
            if len(sources) > 10:
                print(f"    ... and {len(sources)-10} more")
    
    print(f"\n2. SOURCES WITH ZERO ITEMS (Crawl returned 0):")  
    if errors['zero_items']:
        print(f"  Total: {len(errors['zero_items'])} sources")
        for err in errors['zero_items'][:10]:
            print(f"    - {err['source']} (took {err['duration']:.1f}s)")
        if len(errors['zero_items']) > 10:
            print(f"    ... and {len(errors['zero_items'])-10} more")
            
    print(f"\n3. SOURCES WITH SINGLE ITEM (Probably only crawled main page):")
    if errors.get('single_item'):
        print(f"  Total: {len(errors['single_item'])} sources")
        for err in errors['single_item'][:10]:
            print(f"    - {err['source']} (took {err['duration']:.1f}s)")
            
    print(f"\n4. SOURCES WITH ZERO FRESH ARTICLES (All filtered by date):")
    if sources_with_zero_articles:
        print(f"  Total: {len(sources_with_zero_articles)} sources")  
        for source in list(sources_with_zero_articles)[:10]:
            print(f"    - {source}")
            
    print(f"\n5. FIRECRAWL 502 ERRORS:")
    if errors.get('gateway_errors'):
        print(f"  Total: {len(errors['gateway_errors'])} sources affected")
        for source in errors['gateway_errors'][:5]:
            print(f"    - {source}")
    
    print(f"\n6. OTHER EXCEPTIONS:")
    if errors['crawl_exception']:
        print(f"  Total: {len(errors['crawl_exception'])} sources")
        for err in errors['crawl_exception'][:5]:
            print(f"    - {err['source']}: {err['error']}")
    
    # Summary by category
    print(f"\n7. PROBLEM SUMMARY:")
    total_processed = len(sources_processed)
    if total_processed > 0:
        print(f"  ✅ Successful crawls: {len(sources_successful)} ({len(sources_successful)/total_processed*100:.1f}%)")
        print(f"  ❌ Failed crawls: {len(sources_failed)} ({len(sources_failed)/total_processed*100:.1f}%)")
        print(f"  ⚠️  Zero fresh articles: {len(sources_with_zero_articles)} ({len(sources_with_zero_articles)/total_processed*100:.1f}%)")
        print(f"  🔍 Single item only: {len(errors.get('single_item', []))} sources")
        print(f"  💥 502 errors: {len(errors.get('gateway_errors', []))} sources")
    
    # Check specific problematic sources
    print(f"\n8. SPECIFIC SOURCE CHECKS:")
    problem_sources = ['abb_robotics', 'adidas_ai', 'adobe_ai', 'accenture_ai']
    for source in problem_sources:
        if source in sources_failed:
            status = "❌ FAILED"
        elif source in sources_successful:
            status = "✅ SUCCESS"
        else:
            status = "⚠️ NOT PROCESSED"
        print(f"  {source}: {status}")
    
    print("\n" + "="*80)

if __name__ == "__main__":
    analyze_crawl_logs()