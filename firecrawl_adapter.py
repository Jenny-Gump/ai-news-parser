"""
Firecrawl Adapter for AI News Parser
Converts existing source mappings to Firecrawl configuration
"""
import json
import os
from typing import Dict, List, Optional
from pathlib import Path
import random
from problematic_sources_config import get_source_config
from selector_utils import safe_get_selector, get_default_selectors, load_mapping_safe
from centralized_logging import get_logger

logger = get_logger(__name__)


class FirecrawlAdapter:
    """Adapter to convert existing mappings to Firecrawl configuration"""
    
    def __init__(self, mappings_dir: str = 'mappings'):
        self.mappings_dir = Path(mappings_dir)
        self.default_config = self._get_default_config()
        
        # Source-specific configurations
        self.source_configs = {
            # Accenture main site
            'accenture_ai': {
                'metadata_wait': 3000,
                'content_wait': 5000,
                'article_patterns': [
                    r'/insights/[^/]+$',  # /insights/article-name
                    r'/us-en/insights/[^/]+/[^/]+$',  # /us-en/insights/category/article
                    r'/us-en/insights/artificial-intelligence/[^/]+$',  # AI specific
                    r'/us-en/insights/technology/[^/]+$',  # Tech insights
                    r'/us-en/case-studies/[^/]+$'  # Case studies
                ]
            },
            # Complex JS-heavy sites need more wait time
            'techcrunch': {
                'metadata_wait': 2000,
                'content_wait': 5000,
                'article_patterns': [r'/\d{4}/\d{2}/\d{2}/', r'/article/']
            },
            'the-verge': {
                'metadata_wait': 2000,
                'content_wait': 4000,
                'article_patterns': [r'/\d{4}/\d{1,2}/\d{1,2}/', r'/news/']
            },
            'wired': {
                'metadata_wait': 2000,
                'content_wait': 4000,
                'article_patterns': [r'/story/', r'/article/']
            },
            'venturebeat': {
                'metadata_wait': 1500,
                'content_wait': 3500,
                'article_patterns': [r'/\d{4}/\d{2}/\d{2}/', r'/ai/']
            },
            'ars-technica': {
                'metadata_wait': 1500,
                'content_wait': 3000,
                'article_patterns': [r'/\d{4}/\d{2}/', r'/information-technology/']
            },
            'mit-technology-review': {
                'metadata_wait': 2000,
                'content_wait': 4000,
                'article_patterns': [r'/\d{4}/\d{2}/', r'/s/\d+/']
            },
            'forbes': {
                'metadata_wait': 3000,
                'content_wait': 5000,
                'article_patterns': [r'/sites/', r'/\d{4}/\d{2}/\d{2}/']
            },
            'zdnet': {
                'metadata_wait': 2000,
                'content_wait': 4000,
                'article_patterns': [r'/article/', r'/\d{4}/\d{2}/\d{2}/']
            },
            # Fast static sites
            'anthropic': {
                'metadata_wait': 500,
                'content_wait': 1000,
                'article_patterns': [r'/news/', r'/research/']
            },
            'openai': {
                'metadata_wait': 500,
                'content_wait': 1000,
                'article_patterns': [r'/blog/', r'/research/']
            },
            'google-ai': {
                'metadata_wait': 1000,
                'content_wait': 2000,
                'article_patterns': [r'/\d{4}/\d{2}/', r'/technology/ai/']
            },
            'deepmind': {
                'metadata_wait': 1000,
                'content_wait': 2000,
                'article_patterns': [r'/blog/', r'/discover/']
            },
            'hugging-face': {
                'metadata_wait': 1000,
                'content_wait': 2000,
                'article_patterns': [r'/blog/', r'/papers/']
            }
        }
        
    def convert_mapping_to_firecrawl(self, source_id: str) -> Dict:
        """Convert a source mapping to Firecrawl configuration"""
        try:
            # Try to load existing mapping using safe method
            mapping = load_mapping_safe(source_id, str(self.mappings_dir))
            
            # Get source-specific config or default
            source_config = self.source_configs.get(source_id, {})
            
            # Build Firecrawl configuration
            config = {
                # Timing configurations
                'metadata_wait': source_config.get('metadata_wait', self.default_config['metadata_wait']),
                'content_wait': source_config.get('content_wait', self.default_config['content_wait']),
                
                # Tag configurations for metadata extraction
                'metadata_tags': self._get_metadata_tags(mapping, source_config),
                
                # Tag configurations for content extraction
                'content_tags': self._get_content_tags(mapping, source_config),
                
                # Tags to exclude
                'exclude_tags': self._get_exclude_tags(mapping, source_config),
                
                # Selectors to remove
                'remove_selectors': self._get_remove_selectors(mapping, source_config),
                
                # Article URL patterns
                'article_patterns': source_config.get('article_patterns', self.default_config['article_patterns']),
                
                # Additional settings
                'max_articles': source_config.get('max_articles', 50),
                'follow_redirects': source_config.get('follow_redirects', True),
                'headers': source_config.get('headers', {}),
                
                # Store source ID for reference
                'id': source_id
            }
            
            # Apply special configuration for problematic sources
            special_config = get_source_config(source_id)
            if special_config:
                if 'timeout' in special_config:
                    config['timeout'] = special_config['timeout'] * 1000  # в миллисекунды
                if 'wait_for' in special_config:
                    config['content_wait'] = special_config['wait_for']
                if 'user_agent_rotation' in special_config:
                    config['headers'] = {
                        'User-Agent': self._get_random_user_agent()
                    }
                if 'verify_ssl' in special_config and not special_config['verify_ssl']:
                    config['verify_ssl'] = False
            
            logger.debug(f"Generated Firecrawl config for {source_id}: {json.dumps(config, indent=2)}")
            return config
            
        except Exception as e:
            logger.warning(f"Error converting mapping for {source_id}: {e}. Using default config.")
            return self.default_config.copy()
            
    def _load_mapping(self, source_id: str) -> Dict:
        """Load mapping file for a source"""
        mapping_file = self.mappings_dir / f"{source_id}.json"
        
        if not mapping_file.exists():
            logger.debug(f"No mapping file found for {source_id}")
            return {}
            
        try:
            with open(mapping_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading mapping for {source_id}: {e}")
            return {}
            
    def _get_metadata_tags(self, mapping: Dict, source_config: Dict) -> List[str]:
        """Get tags for metadata extraction"""
        # Start with defaults
        tags = ['h1', 'h2', 'h3', 'time', 'meta', 'a', 'link']
        
        # Add from mapping selectors using safe access
        selectors = mapping.get('selectors', {})
        if selectors:
            # Extract tag names from CSS selectors
            for selector_type in ['title', 'date', 'author', 'description']:
                selector = safe_get_selector(selectors, selector_type, '')
                if selector:
                    # Extract tag from selector (e.g., "h1.title" -> "h1")
                    tag = selector.split('[')[0].split('.')[0].split('#')[0].split(':')[0]
                    if tag and not any(c in tag for c in [' ', '>', '+', '~']):
                        tags.append(tag)
                        
        # Add source-specific tags
        if source_config.get('metadata_tags'):
            tags.extend(source_config['metadata_tags'])
            
        return list(set(tags))  # Remove duplicates
        
    def _get_content_tags(self, mapping: Dict, source_config: Dict) -> List[str]:
        """Get tags for content extraction"""
        # Start with defaults
        tags = ['article', 'main', 'content', 'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 
                'img', 'video', 'figure', 'picture', 'blockquote', 'ul', 'ol', 'li',
                'pre', 'code', 'table', 'iframe']
        
        # Add from mapping using safe access
        selectors = mapping.get('selectors', {})
        content_selector = safe_get_selector(selectors, 'content', '')
        
        if content_selector:
            # Common content containers
            content_patterns = {
                'post-content': ['div.post-content', 'div.entry-content'],
                'article-body': ['div.article-body', 'div.story-body'],
                'content-body': ['div.content-body', 'div.body-content'],
                'post': ['div.post', 'article.post'],
                'entry': ['div.entry', 'article.entry']
            }
            
            for pattern, additional_tags in content_patterns.items():
                if pattern in content_selector.lower():
                    tags.extend(additional_tags)
                    
        # Add source-specific tags
        if source_config.get('content_tags'):
            tags.extend(source_config['content_tags'])
            
        return list(set(tags))
        
    def _get_exclude_tags(self, mapping: Dict, source_config: Dict) -> List[str]:
        """Get tags to exclude"""
        # Default exclusions
        exclude = ['nav', 'footer', 'header', 'aside', 'script', 'style', 'noscript',
                   '.ads', '.advertisement', '.social-share', '.newsletter', '.sidebar',
                   '.related-articles', '.comments', '#comments', '.promo', '.banner']
        
        # Add from mapping
        if mapping.get('exclude_selectors'):
            exclude.extend(mapping['exclude_selectors'])
            
        # Add source-specific exclusions
        if source_config.get('exclude_tags'):
            exclude.extend(source_config['exclude_tags'])
            
        return list(set(exclude))
        
    def _get_remove_selectors(self, mapping: Dict, source_config: Dict) -> List[str]:
        """Get CSS selectors to remove from content"""
        # Default removals
        remove = ['.ads', '.advertisement', '.social-share', '.newsletter-signup',
                  '.related-posts', '.sidebar', '.popup', '.modal', '.overlay',
                  '.cookie-banner', '.gdpr-notice', '.subscription-box']
        
        # Add from mapping
        if mapping.get('remove_selectors'):
            remove.extend(mapping['remove_selectors'])
            
        # Add source-specific removals
        if source_config.get('remove_selectors'):
            remove.extend(source_config['remove_selectors'])
            
        return list(set(remove))
    
    def _get_random_user_agent(self) -> str:
        """Возвращает случайный User-Agent"""
        agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15'
        ]
        return random.choice(agents)
        
    def _get_default_config(self) -> Dict:
        """Get default Firecrawl configuration"""
        return {
            'metadata_wait': 1000,
            'content_wait': 3000,
            'metadata_tags': ['h1', 'h2', 'h3', 'time', 'meta', 'a'],
            'content_tags': ['article', 'main', 'content', 'p', 'h1', 'h2', 'h3', 'img'],
            'exclude_tags': ['nav', 'footer', 'header', 'aside', 'script', 'style'],
            'remove_selectors': ['.ads', '.advertisement', '.social-share'],
            'article_patterns': [
                r'/\d{4}/\d{2}/',  # Date-based URLs
                r'/article/',
                r'/post/',
                r'/blog/',
                r'/news/',
                r'/story/'
            ],
            'max_articles': 50,
            'follow_redirects': True,
            'headers': {}
        }
        
    def get_all_source_configs(self) -> Dict[str, Dict]:
        """Get configurations for all sources"""
        configs = {}
        
        # Get all mapping files
        if self.mappings_dir.exists():
            for mapping_file in self.mappings_dir.glob('*.json'):
                source_id = mapping_file.stem
                configs[source_id] = self.convert_mapping_to_firecrawl(source_id)
                
        return configs
        
    def validate_config(self, config: Dict) -> bool:
        """Validate a Firecrawl configuration"""
        required_keys = ['metadata_wait', 'content_wait', 'metadata_tags', 
                        'content_tags', 'exclude_tags', 'article_patterns']
        
        for key in required_keys:
            if key not in config:
                logger.error(f"Missing required key in config: {key}")
                return False
                
        # Validate wait times
        if config['metadata_wait'] < 0 or config['content_wait'] < 0:
            logger.error("Wait times must be non-negative")
            return False
            
        # Validate lists
        list_keys = ['metadata_tags', 'content_tags', 'exclude_tags', 
                     'remove_selectors', 'article_patterns']
        for key in list_keys:
            if key in config and not isinstance(config[key], list):
                logger.error(f"{key} must be a list")
                return False
                
        return True