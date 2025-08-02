#!/usr/bin/env python3
"""Calculate URL depths for all sources"""

import json
from urllib.parse import urlparse

def calculate_url_depth(url):
    """
    Calculate the depth of a URL from the domain root.
    
    Example:
    https://example.com/ -> 0
    https://example.com/blog/ -> 1
    https://example.com/blog/category/ai/ -> 3
    """
    parsed = urlparse(url.rstrip('/'))
    path = parsed.path.rstrip('/')
    
    if not path or path == '/':
        return 0
    
    # Split path and count non-empty segments
    segments = [s for s in path.split('/') if s]
    return len(segments)

def main():
    # Load sources
    with open('sources.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
        sources = data['sources']
    
    print(f"Analyzing URL depths for {len(sources)} sources\n")
    
    # Calculate depths
    depth_stats = {}
    for source in sources:
        url = source['url']
        depth = calculate_url_depth(url)
        source['base_url_depth'] = depth
        
        # Recommended maxDepth for crawling
        # Base depth + 3 (to allow crawling category pages and articles)
        source['recommended_max_depth'] = depth + 3
        
        # Track statistics
        if depth not in depth_stats:
            depth_stats[depth] = []
        depth_stats[depth].append(source['id'])
    
    # Print statistics
    print("URL Depth Distribution:")
    print("="*50)
    for depth in sorted(depth_stats.keys()):
        count = len(depth_stats[depth])
        print(f"Depth {depth}: {count} sources")
    
    # Show examples of different depths
    print("\nExamples by depth:")
    print("="*50)
    for depth in sorted(depth_stats.keys())[:8]:  # Show up to depth 7
        examples = depth_stats[depth][:3]  # Show 3 examples
        print(f"\nDepth {depth}:")
        for source_id in examples:
            source = next(s for s in sources if s['id'] == source_id)
            print(f"  - {source_id}: {source['url']}")
            print(f"    Recommended maxDepth: {source['recommended_max_depth']}")
    
    # Save updated sources with depth info
    output_file = 'sources_with_depths.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump({'sources': sources}, f, indent=2, ensure_ascii=False)
    
    print(f"\n✅ Saved sources with depth calculations to: {output_file}")
    
    # Identify problematic sources (depth > 3)
    problematic = [s for s in sources if s['base_url_depth'] > 3]
    print(f"\n⚠️  Sources with depth > 3 (need special handling): {len(problematic)}")
    
    return sources

if __name__ == "__main__":
    main()