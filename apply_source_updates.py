#!/usr/bin/env python3
"""Apply source URL updates and deletions based on user feedback"""

import json
import os
from datetime import datetime

# Parse user updates from the file
updates = {
    # URL updates
    'canva_ai': 'https://www.canva.com/newsroom/news/',
    'capgemini_ai': 'https://www.capgemini.com/news/',
    'glassdoor_ai': 'https://www.glassdoor.com/blog/category/research/',
    'google_ads_ai': 'https://blog.google/',
    'google_deepmind_climate': 'https://deepmind.google/discover/blog/',
    'hcl_ai': 'https://www.hcltech.com/trends-and-insights/ai',
    'nvidia_edge_ai': 'https://blogs.nvidia.com/blog/category/generative-ai/',
    'nvidia_gameworks_ai': 'https://developer.nvidia.com/blog/category/generative-ai/',
}

# Sources to delete
sources_to_delete = [
    'careerbuilder_ai',
    'monster_ai', 
    'myfitnesspal_ai',
    'nestle_ai',
    'yandex_ai',
    'ziprecruiter_ai',
    'zwift_ai',
    'google_scholar',
    'mythic',
    'naver_ai'
]

def main():
    print("Applying source updates and deletions...")
    print("="*60)
    
    # Load current sources
    with open('sources.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
        sources = data['sources']
    
    print(f"Current sources count: {len(sources)}")
    
    # Apply URL updates
    updated_count = 0
    for source in sources:
        if source['id'] in updates:
            old_url = source['url']
            new_url = updates[source['id']]
            source['url'] = new_url
            print(f"✅ Updated {source['id']}: {old_url} -> {new_url}")
            updated_count += 1
    
    # Remove sources marked for deletion
    original_count = len(sources)
    sources = [s for s in sources if s['id'] not in sources_to_delete]
    deleted_count = original_count - len(sources)
    
    print(f"\n❌ Deleted {deleted_count} sources:")
    for source_id in sources_to_delete:
        print(f"   - {source_id}")
    
    # Save updated sources
    data['sources'] = sources
    
    # Create backup first
    backup_file = f"sources_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(backup_file, 'w', encoding='utf-8') as f:
        # Load original for backup
        with open('sources.json', 'r', encoding='utf-8') as orig:
            original_data = json.load(orig)
        json.dump(original_data, f, indent=2, ensure_ascii=False)
    
    # Save updated sources
    with open('sources.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    print(f"\n📊 Summary:")
    print(f"   - Updated URLs: {updated_count}")
    print(f"   - Deleted sources: {deleted_count}")
    print(f"   - Final sources count: {len(sources)}")
    print(f"   - Backup saved as: {backup_file}")
    
    # Update URL depths config if it exists
    if os.path.exists('url_depths_config.json'):
        print(f"\n🔧 Updating URL depths config...")
        with open('url_depths_config.json', 'r') as f:
            depths_data = json.load(f)
        
        depth_config = depths_data.get('depth_config', {})
        
        # Update URLs in depth config
        for source_id, new_url in updates.items():
            if source_id in depth_config:
                depth_config[source_id]['url'] = new_url
                # Recalculate depth
                from urllib.parse import urlparse
                parsed = urlparse(new_url.rstrip('/'))
                path = parsed.path.rstrip('/')
                segments = [s for s in path.split('/') if s] if path and path != '/' else []
                base_depth = len(segments)
                depth_config[source_id]['base_depth'] = base_depth
                depth_config[source_id]['max_depth'] = base_depth + 3
                print(f"   ✅ Updated depth for {source_id}: depth={base_depth}")
        
        # Remove deleted sources from depth config
        for source_id in sources_to_delete:
            if source_id in depth_config:
                del depth_config[source_id]
                print(f"   ❌ Removed {source_id} from depths config")
        
        # Update metadata
        depths_data['metadata']['total_sources'] = len(sources)
        depths_data['metadata']['updated_at'] = datetime.now().isoformat()
        
        # Save updated depths config
        with open('url_depths_config.json', 'w') as f:
            json.dump(depths_data, f, indent=2)
        
        print(f"   📊 URL depths config updated")
    
    print(f"\n✅ All updates applied successfully!")

if __name__ == "__main__":
    main()