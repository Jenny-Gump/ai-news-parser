"""
Source Converter Utility
Converts AI sources from ai-sources.md to Firecrawl configurations
"""
import re
import json
import os
from typing import List, Dict, Optional
from urllib.parse import urlparse
from pathlib import Path


class SourceConverter:
    """Convert between different source formats"""
    
    def __init__(self):
        self.source_types = {
            # Blog patterns
            'blog': ['blog', 'thinking', 'resources', 'engineering', 'tech-blog'],
            # News patterns
            'news': ['news', 'press', 'announcements', 'media'],
            # AI company patterns
            'ai_company': ['ai', 'ml', 'deeplearning', 'machine-learning'],
            # Research patterns
            'research': ['research', 'papers', 'publications']
        }
        
        # Default configurations per source type
        self.type_configs = {
            'blog': {
                'metadata_tags': ['h1', 'h2', 'h3', 'time', 'meta', 'article', '.post', '.entry'],
                'content_tags': ['article', 'main', '.content', '.post-content', '.entry-content', 'p', 'h1', 'h2', 'h3', 'img'],
                'article_patterns': [r'/blog/', r'/post/', r'/\d{4}/\d{2}/', r'/article/'],
                'metadata_wait': 1000,
                'content_wait': 2000
            },
            'news': {
                'metadata_tags': ['h1', 'h2', 'h3', 'time', 'meta', 'article', '.news-item'],
                'content_tags': ['article', 'main', '.article-content', '.news-content', 'p', 'h1', 'h2', 'h3', 'img'],
                'article_patterns': [r'/news/', r'/press/', r'/\d{4}/\d{2}/', r'/story/'],
                'metadata_wait': 1500,
                'content_wait': 3000
            },
            'ai_company': {
                'metadata_tags': ['h1', 'h2', 'h3', 'time', 'meta', 'article', '.blog-post', '.news-post'],
                'content_tags': ['article', 'main', '.post-content', '.article-body', 'p', 'h1', 'h2', 'h3', 'img', 'video'],
                'article_patterns': [r'/blog/', r'/news/', r'/insights/', r'/resources/'],
                'metadata_wait': 2000,
                'content_wait': 3000
            },
            'research': {
                'metadata_tags': ['h1', 'h2', 'h3', 'time', 'meta', '.paper', '.publication'],
                'content_tags': ['article', 'main', '.content', '.paper-content', 'p', 'h1', 'h2', 'h3', 'img', 'table'],
                'article_patterns': [r'/papers/', r'/publications/', r'/research/', r'/arxiv/'],
                'metadata_wait': 2000,
                'content_wait': 4000
            }
        }
        
    def parse_ai_sources_md(self, file_path: str) -> List[Dict]:
        """Parse sources from ai-sources.md file"""
        sources = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                
            # Parse sections to categorize sources
            current_section = None
            section_pattern = r'^#{2,3}\s+(.+)$'
            link_pattern = r'^\d+\.\s*\[([^\]]+)\]\(([^\)]+)\)(?:\s*-\s*(.+))?'
            
            for line in content.split('\n'):
                # Check for section headers
                section_match = re.match(section_pattern, line.strip())
                if section_match:
                    current_section = section_match.group(1).lower()
                    continue
                    
                # Parse numbered links
                match = re.match(link_pattern, line.strip())
                if match:
                    name = match.group(1).strip()
                    url = match.group(2).strip()
                    description = match.group(3).strip() if match.group(3) else ''
                    
                    # Generate source ID from URL
                    domain = urlparse(url).netloc.replace('www.', '')
                    source_id = self._generate_source_id(domain)
                    
                    # Determine source type
                    source_type = self._determine_source_type(url, name, current_section)
                    
                    sources.append({
                        'id': source_id,
                        'name': name,
                        'url': url,
                        'web_url': url,
                        'description': description,
                        'source_type': source_type,
                        'category': current_section,
                        'enabled': True
                    })
                    
            return sources
            
        except Exception as e:
            print(f"Error parsing ai-sources.md: {e}")
            return []
            
    def _generate_source_id(self, domain: str) -> str:
        """Generate a clean source ID from domain"""
        # Remove common prefixes
        domain = domain.replace('www.', '').replace('blog.', '').replace('news.', '')
        
        # Replace dots and hyphens with underscores
        source_id = domain.replace('.', '_').replace('-', '_')
        
        # Remove invalid characters
        source_id = re.sub(r'[^a-zA-Z0-9_]', '', source_id)
        
        return source_id.lower()
        
    def _determine_source_type(self, url: str, name: str, section: Optional[str]) -> str:
        """Determine the source type based on URL, name, and section"""
        combined_text = f"{url} {name} {section or ''}".lower()
        
        # Check URL patterns
        if any(pattern in url for pattern in ['/blog', '/thinking', '/engineering']):
            return 'blog'
        elif any(pattern in url for pattern in ['/news', '/press', '/announcements']):
            return 'news'
        elif any(pattern in url for pattern in ['/research', '/papers', '/publications']):
            return 'research'
            
        # Check section
        if section:
            for type_name, patterns in self.source_types.items():
                if any(pattern in section for pattern in patterns):
                    return type_name
                    
        # Check name
        for type_name, patterns in self.source_types.items():
            if any(pattern in combined_text for pattern in patterns):
                return type_name
                
        # Default to blog for AI companies
        return 'ai_company'
        
    def generate_firecrawl_config(self, source: Dict) -> Dict:
        """Generate Firecrawl configuration for a source"""
        source_type = source.get('source_type', 'blog')
        base_config = self.type_configs.get(source_type, self.type_configs['blog']).copy()
        
        # Add common exclude tags and remove selectors
        base_config['exclude_tags'] = ['nav', 'footer', 'aside', 'header', '.ads', '.social', '.comments']
        base_config['remove_selectors'] = [
            '.ads', '.advertisement', '.social-share', '.newsletter-signup',
            '.popup', '.modal', '.cookie-notice', '.gdpr-notice'
        ]
        
        # Customize based on specific domains
        domain = urlparse(source['url']).netloc
        
        # Special configurations for known domains
        if 'medium.com' in domain:
            base_config['article_patterns'] = [r'/@[\w-]+/[\w-]+-[\w]+', r'/p/[\w]+']
            base_config['content_tags'].extend(['.postArticle-content', '.section-content'])
            
        elif 'substack.com' in domain:
            base_config['article_patterns'] = [r'/p/[\w-]+']
            base_config['content_tags'].extend(['.post-content', '.body'])
            
        elif 'github.com' in domain or 'github.io' in domain:
            base_config['article_patterns'] = [r'/blog/', r'/posts/', r'/\d{4}/\d{2}/\d{2}/']
            base_config['content_tags'].extend(['.markdown-body', '.post-content'])
            
        elif 'wordpress' in domain or 'wp.com' in domain:
            base_config['content_tags'].extend(['.entry-content', '.post-content', '.content-area'])
            
        return base_config
        
    def create_source_mapping(self, source: Dict, firecrawl_config: Dict) -> Dict:
        """Create a complete source mapping with Firecrawl config"""
        return {
            'id': source['id'],
            'name': source['name'],
            'url': source['url'],
            'web_url': source['web_url'],
            'description': source.get('description', ''),
            'source_type': source['source_type'],
            'category': source.get('category'),
            'enabled': source.get('enabled', True),
            'firecrawl_config': firecrawl_config,
            'created_at': '2025-07-30',
            'updated_at': '2025-07-30'
        }
        
    def export_sources_json(self, sources: List[Dict], output_path: str):
        """Export sources to JSON file"""
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(sources, f, indent=2, ensure_ascii=False)
        print(f"Exported {len(sources)} sources to {output_path}")
        
    def export_individual_configs(self, sources: List[Dict], output_dir: str):
        """Export individual Firecrawl configs for each source"""
        os.makedirs(output_dir, exist_ok=True)
        
        for source in sources:
            config_file = os.path.join(output_dir, f"{source['id']}.json")
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(source['firecrawl_config'], f, indent=2)
                
        print(f"Exported {len(sources)} individual configs to {output_dir}")
        
    def convert_all(self, ai_sources_path: str, output_dir: str = 'firecrawl_configs'):
        """Convert all sources from ai-sources.md"""
        print(f"Converting sources from {ai_sources_path}...")
        
        # Parse sources
        sources = self.parse_ai_sources_md(ai_sources_path)
        print(f"Parsed {len(sources)} sources")
        
        # Generate configurations
        configured_sources = []
        for source in sources:
            config = self.generate_firecrawl_config(source)
            mapping = self.create_source_mapping(source, config)
            configured_sources.append(mapping)
            
        # Export results
        self.export_sources_json(configured_sources, os.path.join(output_dir, 'sources_firecrawl.json'))
        self.export_individual_configs(configured_sources, os.path.join(output_dir, 'configs'))
        
        # Print summary
        print("\nSource Type Distribution:")
        type_counts = {}
        for source in configured_sources:
            source_type = source['source_type']
            type_counts[source_type] = type_counts.get(source_type, 0) + 1
            
        for source_type, count in sorted(type_counts.items()):
            print(f"  {source_type}: {count}")
            
        return configured_sources
    
    def generate_single_phase_config(self, source: Dict) -> Dict:
        """Generate configuration optimized for single-phase parsing"""
        base_config = self.generate_firecrawl_config(source)
        
        # Single-phase optimizations
        single_phase_config = {
            **base_config,
            # Optimized for full content extraction in one pass
            'extract_full_content': True,
            'include_images': True,
            'include_videos': True,
            'wait_for_content': base_config.get('content_wait', 2000),
            
            # Enhanced content extraction
            'content_selectors': {
                'title': ['h1', 'meta[property="og:title"]', 'title'],
                'author': [
                    'meta[name="author"]',
                    '.author-name',
                    '.by-author',
                    'span[itemprop="author"]'
                ],
                'date': [
                    'time[datetime]',
                    'meta[property="article:published_time"]',
                    '.published-date',
                    '.post-date'
                ],
                'content': base_config.get('content_tags', []),
                'images': ['img[src]', 'picture source', 'figure img'],
                'videos': ['video[src]', 'iframe[src*="youtube"]', 'iframe[src*="vimeo"]']
            },
            
            # Quality filters
            'min_content_length': 200,
            'max_content_length': 50000,
            'required_fields': ['title', 'content'],
            
            # Performance settings
            'timeout': 30000,  # 30 seconds
            'screenshot': False,  # Disable screenshots for performance
            'onlyMainContent': True,
            
            # Respect robots.txt and rate limiting
            'respectRobotsTxt': True,
            'headers': {
                'User-Agent': 'Mozilla/5.0 (compatible; AINewsBot/1.0; +http://ainews.com/bot)'
            }
        }
        
        return single_phase_config
    
    def export_single_phase_configs(self, sources: List[Dict], output_dir: str = 'single_phase_configs'):
        """Export configurations optimized for single-phase parsing"""
        os.makedirs(output_dir, exist_ok=True)
        
        single_phase_sources = []
        for source in sources:
            config = self.generate_single_phase_config(source)
            single_phase_source = {
                **source,
                'single_phase_config': config,
                'parsing_mode': 'single_phase'
            }
            single_phase_sources.append(single_phase_source)
            
        # Export main configuration
        self.export_sources_json(
            single_phase_sources, 
            os.path.join(output_dir, 'sources_single_phase.json')
        )
        
        # Export individual configs
        configs_dir = os.path.join(output_dir, 'configs')
        os.makedirs(configs_dir, exist_ok=True)
        
        for source in single_phase_sources:
            config_file = os.path.join(configs_dir, f"{source['id']}.json")
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(source['single_phase_config'], f, indent=2)
                
        print(f"Exported {len(single_phase_sources)} single-phase configurations")
        return single_phase_sources


def main():
    """Test the source converter"""
    converter = SourceConverter()
    
    # Convert sources
    ai_sources_path = "/Users/skynet/Desktop/AI DEV/ainews/docs/ai-sources.md"
    sources = converter.convert_all(ai_sources_path)
    
    # Show sample configuration
    if sources:
        print(f"\nSample configuration for {sources[0]['name']}:")
        print(json.dumps(sources[0]['firecrawl_config'], indent=2))


if __name__ == "__main__":
    main()