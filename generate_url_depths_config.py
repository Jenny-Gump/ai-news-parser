#!/usr/bin/env python3
"""
Generate URL Depths Configuration for AI News Parser
Calculates optimal maxDepth values for each source based on URL structure
"""
import json
import os
from urllib.parse import urlparse
from datetime import datetime
from typing import Dict, Any, Tuple
from collections import Counter

def calculate_url_depth(url: str) -> int:
    """
    Calculate the depth of a URL from the domain root
    
    Args:
        url: Full URL to analyze
        
    Returns:
        Depth count from domain root
    """
    parsed = urlparse(url)
    # Remove trailing slash and split by /
    path_parts = parsed.path.strip('/').split('/')
    # Filter out empty parts
    path_parts = [part for part in path_parts if part]
    
    return len(path_parts)

def generate_url_depths_config(sources_file: str = 'sources.json', additional_depth: int = 3) -> Dict[str, Any]:
    """
    Generate URL depths configuration for all sources
    
    Args:
        sources_file: Path to sources.json
        additional_depth: Additional depth to add to base depth (default: 3)
        
    Returns:
        Configuration dictionary
    """
    # Load sources
    with open(sources_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    sources = data['sources']
    depth_config = {}
    depth_stats = Counter()
    problematic_sources = []
    
    for source in sources:
        source_id = source['id']
        url = source['url']
        name = source['name']
        
        # Calculate base depth
        base_depth = calculate_url_depth(url)
        max_depth = base_depth + additional_depth
        
        # Track statistics
        depth_stats[base_depth] += 1
        
        # Flag potentially problematic sources (depth > 3)
        if base_depth > 3:
            problematic_sources.append({
                'id': source_id,
                'name': name,
                'url': url,
                'base_depth': base_depth,
                'max_depth': max_depth
            })
        
        # Store configuration
        depth_config[source_id] = {
            'base_depth': base_depth,
            'max_depth': max_depth,
            'url': url
        }
    
    # Create final configuration
    config = {
        'depth_config': depth_config,
        'metadata': {
            'generated_at': datetime.utcnow().isoformat() + 'Z',
            'total_sources': len(sources),
            'formula': 'max_depth = base_depth + additional_depth',
            'additional_depth': additional_depth,
            'depth_distribution': dict(sorted(depth_stats.items())),
            'problematic_sources_count': len(problematic_sources)
        }
    }
    
    return config, problematic_sources, depth_stats

def main():
    """Generate and save URL depths configuration"""
    print("Generating URL depths configuration...")
    
    # Generate configuration
    config, problematic_sources, depth_stats = generate_url_depths_config()
    
    # Save configuration
    output_file = 'url_depths_config.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2)
    
    print(f"\nConfiguration saved to {output_file}")
    
    # Print statistics
    print("\n=== URL Depth Statistics ===")
    print(f"Total sources: {config['metadata']['total_sources']}")
    print(f"Formula: {config['metadata']['formula']}")
    print(f"Additional depth: {config['metadata']['additional_depth']}")
    
    print("\n=== Depth Distribution ===")
    for depth, count in sorted(depth_stats.items()):
        print(f"Depth {depth}: {count} sources")
    
    # Print problematic sources
    if problematic_sources:
        print(f"\n=== Problematic Sources (base_depth > 3) ===")
        print(f"Total: {len(problematic_sources)} sources")
        print("\nTop 10 deepest URLs:")
        
        # Sort by base_depth descending
        sorted_problematic = sorted(problematic_sources, key=lambda x: x['base_depth'], reverse=True)
        
        for i, source in enumerate(sorted_problematic[:10]):
            print(f"\n{i+1}. {source['name']} ({source['id']})")
            print(f"   URL: {source['url']}")
            print(f"   Base depth: {source['base_depth']} → Max depth: {source['max_depth']}")
    
    # Cross-reference with error analysis if available
    error_analysis_file = 'detailed_error_analysis.json'
    if os.path.exists(error_analysis_file):
        print("\n=== Cross-reference with Error Analysis ===")
        
        with open(error_analysis_file, 'r', encoding='utf-8') as f:
            error_data = json.load(f)
        
        # Get sources with URL_DEPTH_EXCEEDS error
        url_depth_errors = []
        for error_type, sources in error_data.get('errors_by_type', {}).items():
            if error_type == '400':
                for source in sources:
                    if source.get('reason') == 'URL_DEPTH_EXCEEDS':
                        url_depth_errors.append(source['source_id'])
        
        print(f"Sources with URL_DEPTH_EXCEEDS error: {len(url_depth_errors)}")
        
        # Check if all error sources have high depth
        if url_depth_errors:
            print("\nDepth analysis for error sources:")
            for source_id in url_depth_errors[:10]:  # Show first 10
                if source_id in config['depth_config']:
                    source_config = config['depth_config'][source_id]
                    print(f"  {source_id}: base_depth={source_config['base_depth']}, max_depth={source_config['max_depth']}")
    
    print("\n✅ Configuration generated successfully!")

if __name__ == "__main__":
    main()