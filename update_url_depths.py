#!/usr/bin/env python3
"""
Update URL Depths Configuration
Updates the URL depths configuration when new sources are added
"""
import json
import os
from datetime import datetime
from urllib.parse import urlparse
from typing import Dict, Any, List

def calculate_url_depth(url: str) -> int:
    """Calculate the depth of a URL from the domain root"""
    parsed = urlparse(url)
    path_parts = parsed.path.strip('/').split('/')
    path_parts = [part for part in path_parts if part]
    return len(path_parts)

def update_url_depths_config(
    sources_file: str = 'sources.json', 
    config_file: str = 'url_depths_config.json',
    additional_depth: int = 3
) -> Dict[str, Any]:
    """
    Update URL depths configuration with new sources
    
    Args:
        sources_file: Path to sources.json
        config_file: Path to existing url_depths_config.json
        additional_depth: Additional depth to add to base depth
        
    Returns:
        Updated sources information
    """
    # Load current sources
    with open(sources_file, 'r', encoding='utf-8') as f:
        sources_data = json.load(f)
    
    # Load existing config
    if os.path.exists(config_file):
        with open(config_file, 'r', encoding='utf-8') as f:
            config = json.load(f)
    else:
        # Create new config structure
        config = {
            'depth_config': {},
            'metadata': {
                'generated_at': datetime.utcnow().isoformat() + 'Z',
                'total_sources': 0,
                'formula': 'max_depth = base_depth + additional_depth',
                'additional_depth': additional_depth
            }
        }
    
    # Track updates
    new_sources = []
    updated_sources = []
    
    # Process each source
    for source in sources_data['sources']:
        source_id = source['id']
        url = source['url']
        
        # Calculate depth
        base_depth = calculate_url_depth(url)
        max_depth = base_depth + additional_depth
        
        # Check if this is a new source or needs update
        if source_id not in config['depth_config']:
            new_sources.append({
                'id': source_id,
                'name': source['name'],
                'url': url,
                'base_depth': base_depth,
                'max_depth': max_depth
            })
            
            # Add to config
            config['depth_config'][source_id] = {
                'base_depth': base_depth,
                'max_depth': max_depth,
                'url': url
            }
        else:
            # Check if URL changed
            existing = config['depth_config'][source_id]
            if existing['url'] != url:
                updated_sources.append({
                    'id': source_id,
                    'name': source['name'],
                    'old_url': existing['url'],
                    'new_url': url,
                    'old_base_depth': existing['base_depth'],
                    'new_base_depth': base_depth,
                    'old_max_depth': existing['max_depth'],
                    'new_max_depth': max_depth
                })
                
                # Update config
                config['depth_config'][source_id] = {
                    'base_depth': base_depth,
                    'max_depth': max_depth,
                    'url': url
                }
    
    # Update metadata
    config['metadata']['updated_at'] = datetime.utcnow().isoformat() + 'Z'
    config['metadata']['total_sources'] = len(config['depth_config'])
    
    # Save updated config
    with open(config_file, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2)
    
    return {
        'new_sources': new_sources,
        'updated_sources': updated_sources,
        'total_sources': len(config['depth_config'])
    }

def main():
    """Update URL depths configuration"""
    print("=== URL Depths Configuration Updater ===\n")
    
    # Check if config exists
    config_exists = os.path.exists('url_depths_config.json')
    
    if not config_exists:
        print("⚠️  No existing configuration found. Creating new one...")
    else:
        print("✅ Found existing configuration. Checking for updates...")
    
    # Update configuration
    result = update_url_depths_config()
    
    print(f"\nTotal sources in config: {result['total_sources']}")
    
    # Report new sources
    if result['new_sources']:
        print(f"\n📌 New sources added: {len(result['new_sources'])}")
        for source in result['new_sources'][:10]:  # Show first 10
            print(f"  - {source['name']} ({source['id']})")
            print(f"    URL: {source['url']}")
            print(f"    Depth: {source['base_depth']} → {source['max_depth']}")
    
    # Report updated sources
    if result['updated_sources']:
        print(f"\n🔄 Sources with URL changes: {len(result['updated_sources'])}")
        for source in result['updated_sources'][:5]:  # Show first 5
            print(f"  - {source['name']} ({source['id']})")
            print(f"    Old URL: {source['old_url']}")
            print(f"    New URL: {source['new_url']}")
            print(f"    Depth: {source['old_base_depth']}→{source['new_base_depth']} (max: {source['new_max_depth']})")
    
    if not result['new_sources'] and not result['updated_sources']:
        print("\n✅ Configuration is up to date. No changes needed.")
    else:
        print("\n✅ Configuration updated successfully!")

if __name__ == "__main__":
    main()