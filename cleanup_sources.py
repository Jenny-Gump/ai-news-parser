#!/usr/bin/env python3
"""
Script to clean up sources based on testing results from August 1, 2025
"""
import json
import sqlite3
from pathlib import Path

# Sources to delete completely
SOURCES_TO_DELETE = [
    'ada', 'adobe_ai', 'ai_safety_research', 'airbus_ai', 'alibaba_ai', 
    'alibaba_damo_academy', 'alibaba_damo_academy_blog', 'alphasense_blog',
    'amazon_lex', 'arxiv_cs_ai', 'arxiv_cs_lg', 'audioscenic_news', 
    'augmedix_resources', 'autodesk_ai', 'automation_anywhere_blog',
    'aylien_blog', 'b12_blog', 'baidu_research', 'bain_ai', 'bamboohr_ai',
    'bardeen_ai', 'bayer_ai', 'bcg_ai', 'bentley_systems_ai', 'berkeley_ai_research',
    'blue_prism_blog', 'boeing_ai', 'booking_ai', 'bot_framework'
]

# URL replacements
URL_REPLACEMENTS = {
    'accenture_ai': 'https://www.accenture.com/',
    'adobe_marketing_ai': 'https://blog.adobe.com/en/topics/news',
    'angellist_ai': 'https://www.angellist.com/blog',
    'azure_openai': 'https://azure.microsoft.com/en-us/blog/'
}

def update_sources_json():
    """Update sources.json file"""
    sources_file = Path('sources.json')
    
    with open(sources_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    sources = data['sources']
    
    # Remove sources marked for deletion
    original_count = len(sources)
    sources = [s for s in sources if s['id'] not in SOURCES_TO_DELETE]
    deleted_count = original_count - len(sources)
    
    # Update URLs for remaining sources
    updated_count = 0
    for source in sources:
        if source['id'] in URL_REPLACEMENTS:
            old_url = source['url']
            source['url'] = URL_REPLACEMENTS[source['id']]
            print(f"Updated {source['id']}: {old_url} -> {source['url']}")
            updated_count += 1
    
    # Save updated data
    data['sources'] = sources
    with open(sources_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    print(f"Sources JSON updated:")
    print(f"  - Deleted: {deleted_count} sources")
    print(f"  - Updated URLs: {updated_count} sources")
    print(f"  - Total remaining: {len(sources)} sources")

def update_database():
    """Update database to remove deleted sources"""
    db_path = Path('data/ainews.db')
    
    if not db_path.exists():
        print(f"Database not found at {db_path}")
        return
    
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    # Delete articles from deleted sources
    placeholders = ','.join(['?' for _ in SOURCES_TO_DELETE])
    cursor.execute(f"DELETE FROM articles WHERE source_id IN ({placeholders})", SOURCES_TO_DELETE)
    deleted_articles = cursor.rowcount
    
    # Delete sources from sources table if it exists
    try:
        cursor.execute(f"DELETE FROM sources WHERE source_id IN ({placeholders})", SOURCES_TO_DELETE)
        deleted_sources = cursor.rowcount
    except sqlite3.OperationalError:
        deleted_sources = 0
        print("Sources table not found in database")
    
    # Update URLs in sources table if it exists
    updated_sources = 0
    for source_id, new_url in URL_REPLACEMENTS.items():
        try:
            cursor.execute("UPDATE sources SET url = ? WHERE source_id = ?", (new_url, source_id))
            if cursor.rowcount > 0:
                updated_sources += 1
        except sqlite3.OperationalError:
            pass
    
    conn.commit()
    conn.close()
    
    print(f"Database updated:")
    print(f"  - Deleted articles: {deleted_articles}")
    print(f"  - Deleted sources: {deleted_sources}")
    print(f"  - Updated source URLs: {updated_sources}")

def main():
    """Main cleanup function"""
    print("=== AI News Sources Cleanup ===")
    print(f"Deleting {len(SOURCES_TO_DELETE)} sources")
    print(f"Updating URLs for {len(URL_REPLACEMENTS)} sources")
    print()
    
    # Update sources.json
    update_sources_json()
    print()
    
    # Update database
    update_database()
    print()
    
    print("Cleanup completed!")

if __name__ == "__main__":
    main()