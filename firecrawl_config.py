#!/usr/bin/env python3
"""
Firecrawl Configuration for AI News Parser
Rate limiting and concurrency settings for different Firecrawl plans
"""

# Firecrawl Plan Configurations
FIRECRAWL_PLANS = {
    'hobby': {
        'concurrent_browsers': 5,
        'crawl_requests_per_min': 10,
        'scrape_requests_per_min': 50,
        'max_concurrent_crawls': 1,
        'crawl_limit_per_source': 10,
        'max_depth': 1,
        'batch_delay': 15  # seconds between batches
    },
    'standard': {
        'concurrent_browsers': 50,
        'crawl_requests_per_min': 50,
        'scrape_requests_per_min': 500,
        'max_concurrent_crawls': 2,  # Conservative to stay under browser limit
        'crawl_limit_per_source': 20,  # Reduced from 50
        'max_depth': 1,  # Reduced from 2
        'batch_delay': 10  # seconds between batches
    },
    'scale': {
        'concurrent_browsers': 100,
        'crawl_requests_per_min': 100,
        'scrape_requests_per_min': 1000,
        'max_concurrent_crawls': 5,
        'crawl_limit_per_source': 50,
        'max_depth': 2,
        'batch_delay': 5  # seconds between batches
    }
}

# Default plan (can be overridden by environment variable)
DEFAULT_PLAN = 'standard'

def get_firecrawl_config(plan: str = None) -> dict:
    """
    Get Firecrawl configuration for specified plan
    
    Args:
        plan: Firecrawl plan name ('hobby', 'standard', 'scale')
        
    Returns:
        Configuration dictionary
    """
    import os
    
    plan = plan or os.getenv('FIRECRAWL_PLAN', DEFAULT_PLAN)
    
    if plan not in FIRECRAWL_PLANS:
        raise ValueError(f"Unknown Firecrawl plan: {plan}. Available: {list(FIRECRAWL_PLANS.keys())}")
    
    config = FIRECRAWL_PLANS[plan].copy()
    config['plan'] = plan
    
    return config

def estimate_browser_usage(sources_count: int, config: dict) -> dict:
    """
    Estimate browser usage for given configuration
    
    Args:
        sources_count: Number of sources to crawl
        config: Firecrawl configuration
        
    Returns:
        Usage estimation
    """
    # Rough estimation: each crawl uses ~15-25 browsers on average
    # depending on limit and depth
    browsers_per_crawl = (
        config['crawl_limit_per_source'] * config['max_depth'] * 0.3
    )
    
    concurrent_crawls = config['max_concurrent_crawls']
    total_browsers_needed = min(
        browsers_per_crawl * concurrent_crawls,
        config['concurrent_browsers']
    )
    
    batches_needed = (sources_count + concurrent_crawls - 1) // concurrent_crawls
    estimated_time = batches_needed * (60 + config['batch_delay'])  # ~60s per batch + delay
    
    return {
        'estimated_browsers_per_crawl': int(browsers_per_crawl),
        'concurrent_crawls': concurrent_crawls,
        'total_browsers_needed': int(total_browsers_needed),
        'browser_limit': config['concurrent_browsers'],
        'batches_needed': batches_needed,
        'estimated_time_minutes': estimated_time // 60,
        'within_limits': total_browsers_needed <= config['concurrent_browsers']
    }

# Safety checks
def validate_config_safety(sources_count: int, config: dict) -> bool:
    """
    Validate that configuration is safe for given number of sources
    
    Returns:
        True if configuration is safe, False otherwise
    """
    estimation = estimate_browser_usage(sources_count, config)
    
    # Check if we're likely to exceed browser limits
    if not estimation['within_limits']:
        return False
    
    # Check if we're making too many crawl requests per minute
    requests_per_minute = (config['max_concurrent_crawls'] * 60) / (60 + config['batch_delay'])
    if requests_per_minute > config['crawl_requests_per_min'] * 0.8:  # 80% safety margin
        return False
    
    return True

if __name__ == "__main__":
    # Test configurations
    for plan in FIRECRAWL_PLANS.keys():
        print(f"\n=== {plan.upper()} PLAN ===")
        config = get_firecrawl_config(plan)
        
        for sources in [1, 5, 10, 20]:
            estimation = estimate_browser_usage(sources, config)
            safe = validate_config_safety(sources, config)
            
            print(f"Sources: {sources:2d} | Browsers: {estimation['total_browsers_needed']:2d}/{config['concurrent_browsers']:2d} | "
                  f"Time: {estimation['estimated_time_minutes']:2d}min | Safe: {'✅' if safe else '❌'}")