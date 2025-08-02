"""
Firecrawl Service for AI News Parser
Handles async metadata extraction and full content parsing with proper error handling
"""
import os
import asyncio
import aiohttp
from typing import Dict, List, Optional, Any
from datetime import datetime
import json
from urllib.parse import urljoin
import re
import time
from centralized_logging import get_logger, LogContext
from network_config import network_config
from unsupported_sites_config import is_site_unsupported, get_fallback_method


class FirecrawlService:
    """Core service for Firecrawl API integration"""
    
    def __init__(self, api_key: str = None):
        self.logger = get_logger('ai_news_parser.firecrawl_service')
        self.api_key = api_key or os.getenv('FIRECRAWL_API_KEY')
        if not self.api_key:
            raise ValueError("FIRECRAWL_API_KEY environment variable is required. Please set it in your .env file.")
        self.base_url = "https://api.firecrawl.dev/v1"
        self.session = None
        
        self.logger.info(
            "FirecrawlService initialized",
            api_url=self.base_url,
            has_api_key=bool(self.api_key)
        )
        
        # Rate limiting and cost tracking
        self.request_count = 0
        self.total_cost = 0.0
        self.daily_limit = 3_333  # Plan: 100k/30 days
        self.requests_per_minute = 500  # 50 concurrent browsers
        self.last_request_time = 0
        
        # Retry configuration
        self.max_retries = 5  # increased for problematic sites
        self.retry_delay = 2.0  # seconds - increased for server errors
        self.retry_backoff = 2.0  # exponential backoff multiplier
        
    async def __aenter__(self):
        """Async context manager entry"""
        # Default timeout will be overridden per request based on source
        self.session = aiohttp.ClientSession(
            headers={
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json'
            },
            timeout=aiohttp.ClientTimeout(total=180, connect=30, sock_read=150)
        )
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
            
    def _ensure_session(self):
        """Ensure aiohttp session exists for standalone usage"""
        if not self.session:
            self.session = aiohttp.ClientSession(
                headers={
                    'Authorization': f'Bearer {self.api_key}',
                    'Content-Type': 'application/json'
                },
                timeout=aiohttp.ClientTimeout(total=180, connect=30, sock_read=150)
            )
            
    async def _rate_limit(self):
        """Implement rate limiting"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        # Ensure we don't exceed rate limit (100 requests per minute)
        min_interval = 60.0 / self.requests_per_minute
        if time_since_last < min_interval:
            await asyncio.sleep(min_interval - time_since_last)
            
        self.last_request_time = time.time()
        
    def _validate_extract_params(self, params: Dict) -> Dict:
        """
        Validate and fix Extract API parameters
        
        Args:
            params: Parameters for Extract API
            
        Returns:
            Validated and corrected parameters
        """
        # Check if we have old format
        if 'url' in params and 'urls' not in params:
            self.logger.warning(
                "Detected old Extract API format with 'url' field. Converting to 'urls' array.",
                old_format=True
            )
            params['urls'] = [params.pop('url')]
            
        # Check if we have systemPrompt instead of prompt
        if 'systemPrompt' in params:
            self.logger.warning(
                "Detected old Extract API format with 'systemPrompt'. Converting to 'prompt'.",
                old_format=True
            )
            params['prompt'] = params.pop('systemPrompt')
            
        # Check if timeout is at root level instead of in scrapeOptions
        if 'timeout' in params and 'scrapeOptions' not in params:
            self.logger.warning(
                "Detected timeout at root level. Moving to scrapeOptions.",
                old_format=True
            )
            params['scrapeOptions'] = {
                'timeout': params.pop('timeout')
            }
        elif 'timeout' in params and 'scrapeOptions' in params:
            # Move timeout to scrapeOptions if both exist
            params['scrapeOptions']['timeout'] = params.pop('timeout')
            
        # Ensure required fields
        if 'urls' not in params:
            raise ValueError("Extract API requires 'urls' field as an array")
            
        if not isinstance(params['urls'], list):
            params['urls'] = [params['urls']]
            
        if 'prompt' not in params:
            self.logger.warning("No prompt provided for Extract API")
            
        return params
        
    async def _make_request(self, endpoint: str, method: str = 'POST', source_id: str = 'unknown', **kwargs) -> Dict:
        """Make HTTP request with retry logic and network configuration"""
        # Check circuit breaker
        if not network_config.is_source_available(source_id):
            raise Exception(f"Source {source_id} is temporarily unavailable (circuit breaker open)")
            
        self._ensure_session()
        url = self.base_url + endpoint  # Direct concatenation instead of urljoin
        request_start = time.time()
        
        # Log API request
        request_data = kwargs.get('json', {})
        self.logger.log_api_request(
            api_name='firecrawl',
            endpoint=endpoint,
            method=method,
            request_url=url,
            request_data_size=len(json.dumps(request_data)) if request_data else 0
        )
        
        last_error = None
        operation = 'content' if 'scrape' in endpoint else 'metadata'
        
        for attempt in range(self.max_retries):
            attempt_start = time.time()
            
            # Get timeout for this source and operation
            timeout_seconds = network_config.get_timeout_for_source(source_id, operation)
            
            # Increase timeout on retry
            if attempt > 0:
                timeout_seconds = int(timeout_seconds * network_config.RETRY_CONFIG['timeout_multiplier'])
            
            # Create custom timeout for this request
            request_timeout = aiohttp.ClientTimeout(
                total=timeout_seconds,
                connect=min(30, timeout_seconds // 3),
                sock_read=timeout_seconds - 30
            )
            
            try:
                await self._rate_limit()
                
                with LogContext.api_call('firecrawl', endpoint=endpoint):
                    async with self.session.request(method, url, timeout=request_timeout, **kwargs) as response:
                        data = await response.json()
                        response_time = time.time() - attempt_start
                        
                        if response.status == 200:
                            # Log successful response
                            self.logger.log_api_response(
                                api_name='firecrawl',
                                endpoint=endpoint,
                                status_code=response.status,
                                duration=response_time,
                                cost=self._estimate_cost(endpoint, request_data),
                                response_size=len(json.dumps(data))
                            )
                            # Record success for circuit breaker
                            network_config.record_success(source_id)
                            return data
                        elif response.status == 429:  # Rate limit
                            retry_after = int(response.headers.get('Retry-After', 60))
                            last_error = Exception(f"429 Rate Limited - Retry after {retry_after}s")
                            self.logger.warning(
                                f"Rate limited. Waiting {retry_after} seconds",
                                retry_after=retry_after,
                                attempt=attempt + 1,
                                endpoint=endpoint,
                                source_id=source_id
                            )
                            if network_config.should_retry(source_id, attempt, last_error):
                                await asyncio.sleep(retry_after)
                                continue
                        elif response.status == 400:  # Bad request - parse detailed error
                            error_msg = data.get('error', 'Bad request')
                            error_details = data.get('details', {})
                            
                            # Check for specific error types
                            if 'website is no longer supported' in error_msg.lower():
                                self.logger.error(
                                    f"Website no longer supported by Firecrawl",
                                    endpoint=endpoint,
                                    error_type='unsupported_website',
                                    url=kwargs.get('json', {}).get('urls', ['unknown'])[0] if endpoint == '/extract' else kwargs.get('json', {}).get('url', 'unknown'),
                                    source_id=source_id
                                )
                                last_error = Exception(f"Firecrawl: Website no longer supported")
                            elif 'invalid schema' in error_msg.lower():
                                self.logger.error(
                                    f"Invalid schema for Extract API",
                                    endpoint=endpoint,
                                    error_type='invalid_schema',
                                    schema=kwargs.get('json', {}).get('schema'),
                                    source_id=source_id
                                )
                                last_error = Exception(f"Firecrawl: Invalid schema - {error_msg}")
                            elif 'missing required field' in error_msg.lower():
                                self.logger.error(
                                    f"Missing required field in request",
                                    endpoint=endpoint,
                                    error_type='missing_field',
                                    error_details=error_details,
                                    source_id=source_id
                                )
                                last_error = Exception(f"Firecrawl: Missing required field - {error_msg}")
                            else:
                                self.logger.error(
                                    f"Bad request error: {error_msg}",
                                    endpoint=endpoint,
                                    error_type='bad_request',
                                    error_details=error_details,
                                    request_data=kwargs.get('json', {}),
                                    source_id=source_id
                                )
                                last_error = Exception(f"Firecrawl API error (400): {error_msg}")
                            
                            self.logger.log_api_response(
                                api_name='firecrawl',
                                endpoint=endpoint,
                                status_code=response.status,
                                duration=response_time,
                                error=error_msg
                            )
                            # Don't retry 400 errors - they won't get better
                            network_config.record_failure(source_id, last_error)
                            raise last_error
                        elif response.status >= 500:  # Server error, retry
                            last_error = Exception(f"HTTP {response.status} Server Error")
                            if network_config.should_retry(source_id, attempt, last_error):
                                retry_config = network_config.get_retry_config(source_id, attempt, last_error)
                                delay = retry_config['retry_delay']
                                self.logger.warning(
                                    f"Server error {response.status}. Retrying in {delay}s",
                                    status_code=response.status,
                                    retry_delay=delay,
                                    attempt=attempt + 1,
                                    endpoint=endpoint,
                                    source_id=source_id
                                )
                                await asyncio.sleep(delay)
                                continue
                        else:
                            error_msg = data.get('error', f'HTTP {response.status}')
                            last_error = Exception(f"Firecrawl API error: {error_msg}")
                            self.logger.log_api_response(
                                api_name='firecrawl',
                                endpoint=endpoint,
                                status_code=response.status,
                                duration=response_time,
                                error=error_msg
                            )
                            if not network_config.should_retry(source_id, attempt, last_error):
                                network_config.record_failure(source_id, last_error)
                                raise last_error
                        
            except asyncio.TimeoutError as e:
                response_time = time.time() - attempt_start
                last_error = e
                if network_config.should_retry(source_id, attempt, last_error):
                    retry_config = network_config.get_retry_config(source_id, attempt, last_error)
                    delay = retry_config['retry_delay']
                    self.logger.warning(
                        f"Request timeout. Attempt {attempt + 1}/{self.max_retries}. Retrying with increased timeout",
                        attempt=attempt + 1,
                        max_retries=self.max_retries,
                        endpoint=endpoint,
                        duration=response_time,
                        source_id=source_id,
                        current_timeout=timeout_seconds,
                        next_timeout=int(timeout_seconds * network_config.RETRY_CONFIG['timeout_multiplier'])
                    )
                    await asyncio.sleep(delay)
                    continue
                self.logger.error(
                    "Request timeout after all retries",
                    endpoint=endpoint,
                    source_id=source_id,
                    total_attempts=self.max_retries,
                    total_duration=time.time() - request_start
                )
                network_config.record_failure(source_id, last_error)
                raise
            except Exception as e:
                response_time = time.time() - attempt_start
                last_error = e
                if network_config.should_retry(source_id, attempt, last_error):
                    retry_config = network_config.get_retry_config(source_id, attempt, last_error)
                    delay = retry_config['retry_delay']
                    self.logger.warning(
                        f"Request failed: {e}. Attempt {attempt + 1}/{self.max_retries}",
                        error=str(e),
                        attempt=attempt + 1,
                        max_retries=self.max_retries,
                        endpoint=endpoint,
                        duration=response_time,
                        source_id=source_id,
                        retry_delay=delay
                    )
                    await asyncio.sleep(delay)
                    continue
                self.logger.error(
                    f"Request failed after all retries: {e}",
                    exc_info=e,
                    endpoint=endpoint,
                    source_id=source_id,
                    total_attempts=self.max_retries,
                    total_duration=time.time() - request_start
                )
                network_config.record_failure(source_id, last_error)
                raise
                
        total_duration = time.time() - request_start
        self.logger.error(
            f"Failed after {self.max_retries} attempts",
            endpoint=endpoint,
            total_attempts=self.max_retries,
            total_duration=total_duration
        )
        raise Exception(f"Failed after {self.max_retries} attempts")
        
    async def scrape_metadata(self, url: str, source_config: Dict) -> Dict:
        """
        Phase 1: Fast metadata extraction
        Optimized for speed with minimal content parsing
        """
        start_time = time.time()
        
        with LogContext.operation('scrape_metadata', url=url):
            try:
                # Build scrape parameters for metadata - use only valid API params
                params = {
                    'url': url,
                    'formats': ['markdown', 'links'],  # Get markdown and links
                    'onlyMainContent': False,  # Need full page for article links
                    'waitFor': source_config.get('metadata_wait', 1000)  # Wait for page to load
                }
                
                self.logger.info(
                    f"Starting metadata scrape for {url}",
                    url=url,
                    wait_time=params['waitFor'],
                    phase='metadata_scrape_start'
                )
                
                # Make API request with source_id for network config
                response = await self._make_request('/scrape', json=params, source_id=source_config.get('id', 'unknown'))
                
                self.request_count += 1
                cost = 0.001  # Approximate cost for metadata scrape
                self.total_cost += cost
                
                # Extract metadata and article links from proper data structure
                data = response.get('data', response)  # Handle both response formats
                self.logger.info("DEBUG: About to extract metadata")
                metadata = self._extract_metadata(data)
                self.logger.info("DEBUG: Metadata extraction completed")
                
                self.logger.info("DEBUG: About to extract article links")
                article_links = self._extract_article_links(data, url, source_config)
                self.logger.info(f"DEBUG: Article links extraction completed, type: {type(article_links)}, count: {len(article_links) if hasattr(article_links, '__len__') else 'no len'}")
                
                duration = time.time() - start_time
                self.logger.info(f"DEBUG: Duration calculated: {duration}")
                
                # Check if article_links is safe to log
                try:
                    self.logger.info(f"DEBUG: About to log completion, articles_found will be: {len(article_links)}")
                except Exception as e:
                    self.logger.error(f"DEBUG: Error getting len(article_links): {e}")
                    return {'success': False, 'error': f'Error processing article_links: {e}'}
                
                self.logger.info("DEBUG: About to log metadata scrape completed")
                self.logger.info(
                    f"Metadata scrape completed",
                    url=url,
                    articles_found=len(article_links),
                    duration=duration,
                    cost=cost,
                    phase='metadata_scrape_complete'
                )
                self.logger.info("DEBUG: Metadata scrape completed log finished")
                
                self.logger.info("Before log_metrics section")
                
                # Skip log_metrics for now to test if it's the blocker
                self.logger.info("Skipping log_metrics call temporarily")
                
                return {
                    'success': True,
                    'metadata': metadata,
                    'article_links': article_links,
                    'cost': cost,
                    'raw_content': data.get('markdown', ''),
                    'timestamp': datetime.now().isoformat()
                }
                
            except Exception as e:
                duration = time.time() - start_time
                self.logger.error(
                    f"Failed to scrape metadata from {url}: {e}",
                    exc_info=e,
                    url=url,
                    duration=duration,
                    phase='metadata_scrape_error'
                )
                return {
                    'success': False,
                    'error': str(e),
                    'metadata': None,
                    'article_links': [],
                    'timestamp': datetime.now().isoformat()
                }
            
    async def scrape_full_content(self, url: str, source_config: Dict) -> Dict:
        """
        Full content extraction for single-phase parser
        Comprehensive parsing with all content and media URLs
        """
        start_time = time.time()
        
        with LogContext.operation('scrape_full_content', url=url):
            try:
                # Build scrape parameters for full content - use only valid API params
                params = {
                    'url': url,
                    'formats': ['markdown', 'html', 'links'],
                    'onlyMainContent': True,  # Focus on article content
                    'waitFor': source_config.get('content_wait', 3000)  # More time for full content
                }
                
                self.logger.info(
                    f"Starting full content scrape for {url}",
                    url=url,
                    wait_time=params['waitFor'],
                    phase='content_scrape_start'
                )
                
                # Make API request with source_id for network config
                response = await self._make_request('/scrape', json=params, source_id=source_config.get('id', 'unknown'))
                
                self.request_count += 1
                cost = 0.01  # Approximate cost for full content scrape
                self.total_cost += cost
                
                if not response.get('data'):
                    self.logger.warning(
                        "No data in response",
                        url=url,
                        phase='content_scrape_empty'
                    )
                    return {'success': False, 'error': 'No data in response'}
                    
                data = response.get('data', response)  # Handle both response formats
                
                # Extract content and media
                content = data.get('markdown', '')
                html = data.get('html', '')
                metadata = data.get('metadata', {})
                links = data.get('links', [])
                
                # Extract media URLs with enhanced method
                media_urls = self.extract_enhanced_media(data, html, content, url)
                
                # Clean and process content
                clean_content = self._clean_content(content)
                
                # Extract structured data for single-phase parser
                result = {
                    'success': True,
                    'title': metadata.get('title', '') or self._extract_title_from_content(content),
                    'content': clean_content,
                    'description': metadata.get('description', ''),
                    'published_date': metadata.get('publishedTime', '') or self._extract_date_from_content(content),
                    'author': metadata.get('author', ''),
                    'tags': self._extract_tags(metadata),
                    'media': self._process_media_for_parser(media_urls, url),
                    'language': metadata.get('language', 'en'),
                    'html': html,
                    'metadata': metadata,
                    'links': links,
                    'cost': cost,
                    'word_count': len(clean_content.split()),
                    'timestamp': datetime.now().isoformat()
                }
                
                duration = time.time() - start_time
                
                self.logger.info(
                    f"Full content scrape completed",
                    url=url,
                    content_length=len(clean_content),
                    word_count=result['word_count'],
                    media_count=len(media_urls),
                    duration=duration,
                    cost=cost,
                    phase='content_scrape_complete'
                )
                
                # Log metrics - using proper method signature
                self.logger.log_metrics({
                    'content_scrape_duration': duration,
                    'content_scrape_cost': cost,
                    'content_length': len(content)
                }, tags={'source': source_config.get('id', 'unknown')})
                
                self.logger.log_metrics({
                    'content_word_count': result['word_count']
                }, tags={'source': source_config.get('id', 'unknown')})
                
                # Performance warning for slow scrapes
                if duration > 10:  # 10 seconds threshold
                    self.logger.log_performance_warning(
                        'content_scrape',
                        duration,
                        threshold=10
                    )
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                self.logger.error(
                    f"Failed to scrape full content from {url}: {e}",
                    exc_info=e,
                    url=url,
                    duration=duration,
                    phase='content_scrape_error'
                )
                return {
                    'success': False,
                    'error': str(e),
                    'content': '',
                    'timestamp': datetime.now().isoformat()
                }
    
    def _process_media_for_parser(self, media_urls: List[Dict], base_url: str) -> List[Dict]:
        """Process media URLs into structured format for parser"""
        # Now media_urls is already a list of dicts from extract_enhanced_media
        media_items = []
        seen_urls = set()
        
        for media in media_urls:
            url = media.get('url', '')
            
            if url in seen_urls:
                continue
            seen_urls.add(url)
            
            # URL should already be absolute from extract_enhanced_media
            if not url.startswith(('http://', 'https://')):
                continue
                
            # Use the type from extract_enhanced_media or determine it
            media_type = media.get('type', 'unknown')
            if media_type == 'unknown':
                lower_url = url.lower()
                if any(ext in lower_url for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg']):
                    media_type = 'image'
                elif any(ext in lower_url for ext in ['.mp4', '.webm', '.avi', '.mov']):
                    media_type = 'video'
                
            media_items.append({
                'url': url,
                'type': media_type,
                'alt_text': media.get('alt_text'),
                'source': media.get('source', 'unknown'),
                'metadata': media.get('metadata', {})
            })
            
        return media_items
            
    def _extract_metadata(self, result: Dict) -> Dict:
        """Extract metadata from scrape result"""
        content = result.get('markdown', '')
        metadata = result.get('metadata', {})
        
        # Extract title from content if not in metadata
        title = metadata.get('title', '')
        if not title:
            title = self._extract_title_from_content(content)
            
        # Extract date
        published_date = metadata.get('publishedTime', '')
        if not published_date:
            published_date = self._extract_date_from_content(content)
            
        return {
            'title': title,
            'description': metadata.get('description', ''),
            'date': published_date,
            'author': metadata.get('author', ''),
            'image': metadata.get('image', ''),
            'tags': self._extract_tags(metadata),
            'language': metadata.get('language', 'en'),
            'siteName': metadata.get('siteName', '')
        }
        
    def _extract_title_from_content(self, content: str) -> str:
        """Extract title from markdown content"""
        lines = content.split('\n')
        for line in lines:
            line = line.strip()
            if line.startswith('# ') and len(line) > 2:
                return line[2:].strip()
        return ''
        
    def _extract_date_from_content(self, content: str) -> str:
        """Extract date from content using patterns"""
        # Common date patterns
        date_patterns = [
            r'(\d{4}-\d{2}-\d{2})',  # YYYY-MM-DD
            r'(\d{1,2}/\d{1,2}/\d{4})',  # MM/DD/YYYY
            r'(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}',
            r'\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{4}'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                return match.group(0)
        return ''
        
    def _extract_tags(self, metadata: Dict) -> List[str]:
        """Extract tags from metadata"""
        tags = []
        
        # Check various tag fields
        for field in ['keywords', 'tags', 'category', 'categories']:
            value = metadata.get(field, '')
            if value:
                if isinstance(value, str):
                    tags.extend([t.strip() for t in value.split(',') if t.strip()])
                elif isinstance(value, list):
                    tags.extend(value)
                    
        return list(set(tags))  # Remove duplicates
        
    def _extract_article_links(self, result: Dict, base_url: str, source_config: Dict) -> List[Dict]:
        """Extract article links from the page"""
        content = result.get('markdown', '')
        links = result.get('links', [])
        
        # Debug logging
        self.logger.info(f"DEBUG _extract_article_links: source_id={source_config.get('id', 'unknown')}, base_url={base_url}")
        self.logger.info(f"DEBUG _extract_article_links: markdown length={len(content)}, links count={len(links)}")
        
        article_links = []
        seen_urls = set()
        
        # Pattern matching for article URLs - Updated for modern sites
        article_patterns = source_config.get('article_patterns', [
            r'/\d{4}/\d{2}/',  # Date-based URLs
            r'/article/',
            r'/post/',
            r'/blog/',
            r'/news/',
            r'/story/',
            r'/content/[^/?]+',  # 500.co uses /content/article-name (must have article name)
            # Modern patterns
            r'/products/[^/?]+',     # Google Blog uses /products/gemini/...
            r'/technology/[^/?]+',   # Google Blog uses /technology/ai/...
            r'/research/[^/?]+',     # Google Blog uses /technology/research/...
            r'/ai/[^/?]+',           # AI-specific paths with content
            r'/gemini/[^/?]+',       # Gemini-specific content
            # Generic patterns for actual content (not just category pages)
            r'/.+/.+/.+',         # Any path with at least 3 segments (more specific than articles)
        ])
        
        # Comprehensive skip patterns to filter out non-articles
        skip_patterns = [
            # Image and media files
            r'/_next/image\?',              # Next.js optimized images
            r'\.(jpg|jpeg|png|gif|webp|svg|ico|css|js|pdf|mp4|webm|avi|mov)(\?|$)',  # File extensions
            r'/images/',                    # Image directories
            r'/media/',                     # Media directories
            r'/assets/',                    # Asset directories
            r'/static/',                    # Static files
            
            # Navigation and structural pages
            r'/newsletter-subscribe',       # Newsletter signup
            r'/#',                         # Fragment links
            r'/portfolio$',                # Main portfolio page
            r'/focus/[^/]*$',             # Focus category pages
            r'/content/?$',               # Base content directory
            r'/blog/?$',                  # Base blog directory
            r'/news/?$',                  # Base news directory
            r'/category/',                # Category pages
            r'/tag/',                     # Tag pages
            r'/search',                   # Search pages
            r'/contact',                  # Contact pages
            r'/about',                    # About pages
            r'/privacy',                  # Privacy pages
            r'/terms',                    # Terms pages
            r'/login',                    # Login pages
            r'/register',                 # Register pages
            r'/subscribe',                # Subscribe pages
            
            # External and irrelevant links
            r'mailto:',                   # Email links
            r'tel:',                      # Phone links
            r'javascript:',               # JavaScript links
            r'//[^/]*facebook\.com',      # Social media
            r'//[^/]*twitter\.com',       # Social media
            r'//[^/]*linkedin\.com',      # Social media
            r'//[^/]*youtube\.com',       # Social media
            r'//[^/]*instagram\.com',     # Social media
        ]
        
        def is_valid_article_url(url: str, title: str) -> bool:
            """Check if URL is a valid article link"""
            # Must be a valid HTTP URL
            if not url.startswith(('http://', 'https://')):
                return False
            
            # Must be from the same domain
            try:
                from urllib.parse import urlparse
                base_domain = urlparse(base_url).netloc.lower()
                url_domain = urlparse(url).netloc.lower()
                if not (url_domain == base_domain or url_domain.endswith('.' + base_domain)):
                    return False
            except Exception:
                return False
            
            # Check against skip patterns first (more comprehensive)
            if any(re.search(skip_pattern, url, re.IGNORECASE) for skip_pattern in skip_patterns):
                return False
            
            # Must match at least one article pattern
            if not any(re.search(pattern, url) for pattern in article_patterns):
                return False
            
            # Title-based filtering for better quality
            if title:
                title_lower = title.lower().strip()
                # Skip obviously non-article titles
                navigation_titles = [
                    'home', 'about', 'contact', 'privacy', 'terms', 'login', 'register',
                    'subscribe', 'newsletter', 'search', 'menu', 'navigation', 'footer',
                    'header', 'sidebar', 'category', 'tag', 'archive', 'more', 'read more',
                    'click here', 'learn more', 'get started', 'sign up', 'log in',
                    'facebook', 'twitter', 'linkedin', 'youtube', 'instagram'
                ]
                if any(nav_term in title_lower for nav_term in navigation_titles):
                    return False
                
                # Skip very short or very long titles (likely not articles)
                if len(title_lower) < 10 or len(title_lower) > 200:
                    return False
            
            return True
        
        # Extract from markdown links
        markdown_links = re.findall(r'\[([^\]]+)\]\(([^\)]+)\)', content)
        for title, url in markdown_links:
            if url.startswith('/'):
                url = urljoin(base_url, url)
            elif not url.startswith('http'):
                continue
                
            if is_valid_article_url(url, title) and url not in seen_urls:
                seen_urls.add(url)
                article_links.append({
                    'url': url,
                    'title': title.strip(),
                    'source': 'markdown'
                })
                    
        # Also check links from API response
        for link in links:
            if isinstance(link, dict):
                url = link.get('url', link.get('href', ''))
                title = link.get('text', '')
            else:
                url = str(link)
                title = ''
                
            if url.startswith('/'):
                url = urljoin(base_url, url)
                
            if is_valid_article_url(url, title) and url not in seen_urls:
                seen_urls.add(url)
                article_links.append({
                    'url': url,
                    'title': title,
                    'source': 'links'
                })
                    
        return article_links[:50]  # Limit to 50 most recent articles
        
    def _extract_media_urls(self, result: Dict, html: str) -> List[str]:
        """Extract media URLs from content (Legacy method - use extract_enhanced_media for new code)"""
        media_urls = []
        seen_urls = set()
        
        # Media extensions
        image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.ico']
        video_extensions = ['.mp4', '.webm', '.avi', '.mov']
        
        # From metadata
        if result.get('metadata', {}).get('image'):
            media_urls.append(result['metadata']['image'])
            seen_urls.add(result['metadata']['image'])
            
        # From links
        for link in result.get('links', []):
            if isinstance(link, dict):
                url = link.get('url', link.get('href', ''))
            else:
                url = str(link)
                
            lower_url = url.lower()
            if any(ext in lower_url for ext in image_extensions + video_extensions):
                if url not in seen_urls:
                    media_urls.append(url)
                    seen_urls.add(url)
                    
        # From HTML content
        if html:
            # Extract img tags
            img_pattern = r'<img[^>]+src=["\']([^"\']+)["\']'
            for match in re.finditer(img_pattern, html, re.IGNORECASE):
                url = match.group(1)
                if url not in seen_urls:
                    media_urls.append(url)
                    seen_urls.add(url)
                    
            # Extract video tags
            video_pattern = r'<video[^>]+src=["\']([^"\']+)["\']'
            for match in re.finditer(video_pattern, html, re.IGNORECASE):
                url = match.group(1)
                if url not in seen_urls:
                    media_urls.append(url)
                    seen_urls.add(url)
                    
        return media_urls
    
    def extract_enhanced_media(self, result: Dict, html: str, markdown: str, base_url: str) -> List[Dict]:
        """
        Enhanced media extraction with metadata and better parsing
        
        Args:
            result: Firecrawl API result
            html: HTML content
            markdown: Markdown content  
            base_url: Base URL for resolving relative URLs
            
        Returns:
            List of media objects with metadata
        """
        media_items = []
        seen_urls = set()
        
        # Extract from metadata (OpenGraph, Twitter cards)
        metadata = result.get('metadata', {})
        if metadata.get('image'):
            media_items.append({
                'url': self._resolve_media_url(metadata['image'], base_url),
                'type': 'image',
                'alt_text': metadata.get('title', ''),
                'source': 'metadata_og',
                'metadata': {'og_image': True}
            })
            seen_urls.add(metadata['image'])
        
        # Extract from HTML with detailed parsing
        if html:
            # Enhanced image extraction
            img_pattern = r'<img[^>]*?src=["\']([^"\']+)["\'][^>]*?(?:alt=["\']([^"\']*)["\'])?[^>]*?(?:width=["\']?(\d+)["\']?)?[^>]*?(?:height=["\']?(\d+)["\']?)?[^>]*?>'
            for match in re.finditer(img_pattern, html, re.IGNORECASE):
                url = self._resolve_media_url(match.group(1), base_url)
                alt_text = match.group(2) or ''
                width = match.group(3)
                height = match.group(4)
                
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    media_items.append({
                        'url': url,
                        'type': 'image',
                        'alt_text': alt_text,
                        'source': 'html_img',
                        'metadata': {
                            'width': int(width) if width else None,
                            'height': int(height) if height else None
                        }
                    })
            
            # Enhanced video extraction
            video_pattern = r'<video[^>]*?src=["\']([^"\']+)["\'][^>]*?(?:poster=["\']([^"\']*)["\'])?[^>]*?>'
            for match in re.finditer(video_pattern, html, re.IGNORECASE):
                url = self._resolve_media_url(match.group(1), base_url)
                poster = self._resolve_media_url(match.group(2), base_url) if match.group(2) else None
                
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    media_items.append({
                        'url': url,
                        'type': 'video',
                        'alt_text': '',
                        'source': 'html_video',
                        'metadata': {'poster': poster}
                    })
            
            # YouTube/Vimeo embed extraction
            iframe_patterns = [
                r'<iframe[^>]*?src=["\']([^"\']*(?:youtube\.com|youtu\.be)[^"\']*)["\'][^>]*>',
                r'<iframe[^>]*?src=["\']([^"\']*vimeo\.com[^"\']*)["\'][^>]*>',
                r'<iframe[^>]*?src=["\']([^"\']*dailymotion\.com[^"\']*)["\'][^>]*>'
            ]
            
            for pattern in iframe_patterns:
                for match in re.finditer(pattern, html, re.IGNORECASE):
                    url = match.group(1)
                    if url and url not in seen_urls:
                        seen_urls.add(url)
                        platform = 'youtube' if 'youtube' in url or 'youtu.be' in url else \
                                  'vimeo' if 'vimeo' in url else 'dailymotion'
                        
                        media_items.append({
                            'url': url,
                            'type': 'video_embed',
                            'alt_text': f'{platform.title()} video',
                            'source': 'html_iframe',
                            'metadata': {'platform': platform}
                        })
            
            # Picture element with multiple sources
            picture_pattern = r'<picture[^>]*?>(.*?)</picture>'
            for picture_match in re.finditer(picture_pattern, html, re.IGNORECASE | re.DOTALL):
                picture_content = picture_match.group(1)
                
                # Extract source elements
                source_pattern = r'<source[^>]*?srcset=["\']([^"\']+)["\'][^>]*?(?:media=["\']([^"\']*)["\'])?[^>]*?>'
                for source_match in re.finditer(source_pattern, picture_content, re.IGNORECASE):
                    srcset = source_match.group(1)
                    media_query = source_match.group(2) or ''
                    
                    # Parse srcset (may contain multiple URLs with descriptors)
                    for src_item in srcset.split(','):
                        src_url = src_item.strip().split()[0]  # Take first part (URL)
                        url = self._resolve_media_url(src_url, base_url)
                        
                        if url and url not in seen_urls:
                            seen_urls.add(url)
                            media_items.append({
                                'url': url,
                                'type': 'image',
                                'alt_text': '',
                                'source': 'html_picture',
                                'metadata': {'media_query': media_query, 'responsive': True}
                            })
        
        # Extract from Markdown
        if markdown:
            # Standard markdown images ![alt](url)
            md_img_pattern = r'!\[([^\]]*)\]\(([^\)]+)\)'
            for match in re.finditer(md_img_pattern, markdown):
                alt_text = match.group(1)
                url = self._resolve_media_url(match.group(2), base_url)
                
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    media_items.append({
                        'url': url,
                        'type': 'image',
                        'alt_text': alt_text,
                        'source': 'markdown',
                        'metadata': {}
                    })
        
        # Extract from API links
        for link in result.get('links', []):
            if isinstance(link, dict):
                url = link.get('url', link.get('href', ''))
                text = link.get('text', '')
            else:
                url = str(link)
                text = ''
            
            if url and self._is_media_url(url) and url not in seen_urls:
                seen_urls.add(url)
                media_type = self._determine_media_type(url)
                media_items.append({
                    'url': url,
                    'type': media_type,
                    'alt_text': text,
                    'source': 'api_links',
                    'metadata': {}
                })
        
        # Filter and validate
        valid_media = []
        for item in media_items:
            if self._validate_media_item(item):
                valid_media.append(item)
        
        return valid_media
    
    def _resolve_media_url(self, url: str, base_url: str) -> Optional[str]:
        """Resolve relative URLs to absolute"""
        if not url:
            return None
        
        url = url.strip()
        
        # Already absolute
        if url.startswith(('http://', 'https://')):
            return url
        
        # Relative URLs
        if url.startswith('/') and base_url:
            return urljoin(base_url, url)
        elif base_url and not url.startswith(('mailto:', 'javascript:', 'data:')):
            return urljoin(base_url, url)
        
        return None
    
    def _is_media_url(self, url: str) -> bool:
        """Check if URL is likely a media file"""
        if not url:
            return False
        
        url_lower = url.lower()
        media_extensions = {
            '.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.ico', '.bmp',
            '.mp4', '.webm', '.avi', '.mov', '.mkv', '.m4v'
        }
        
        return any(ext in url_lower for ext in media_extensions)
    
    def _determine_media_type(self, url: str) -> str:
        """Determine media type from URL"""
        url_lower = url.lower()
        
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.ico', '.bmp'}
        video_extensions = {'.mp4', '.webm', '.avi', '.mov', '.mkv', '.m4v'}
        
        if any(ext in url_lower for ext in image_extensions):
            return 'image'
        elif any(ext in url_lower for ext in video_extensions):
            return 'video'
        elif 'youtube.com' in url_lower or 'youtu.be' in url_lower or 'vimeo.com' in url_lower:
            return 'video_embed'
        else:
            return 'unknown'
    
    def _validate_media_item(self, item: Dict) -> bool:
        """Validate media item"""
        url = item.get('url', '')
        
        if not url:
            return False
        
        # Must be valid HTTP(S) URL
        if not url.startswith(('http://', 'https://')):
            return False
        
        # Skip data URLs (too large for storage)
        if url.startswith('data:'):
            return False
        
        # Skip obviously invalid URLs
        invalid_patterns = [
            'javascript:', 'mailto:', 'tel:',
            'about:blank', '#', 'void(0)'
        ]
        
        if any(pattern in url.lower() for pattern in invalid_patterns):
            return False
        
        return True
        
    def _clean_content(self, content: str) -> str:
        """Clean and normalize content"""
        if not content:
            return ''
            
        # Remove excessive whitespace
        content = re.sub(r'\n{3,}', '\n\n', content)
        content = re.sub(r' {2,}', ' ', content)
        
        # Remove common artifacts
        artifacts = [
            r'Share this article',
            r'Subscribe to our newsletter',
            r'Follow us on',
            r'Advertisement',
            r'Related Articles',
            r'Read More:',
            r'ADVERTISEMENT'
        ]
        
        for artifact in artifacts:
            content = re.sub(artifact, '', content, flags=re.IGNORECASE)
            
        return content.strip()
        
    def _estimate_cost(self, endpoint: str, request_data: Dict) -> float:
        """Estimate API cost based on endpoint and request"""
        if endpoint == '/scrape':
            formats = request_data.get('formats', [])
            if 'html' in formats:
                return 0.01  # Full content scrape
            else:
                return 0.001  # Metadata only
        return 0.001  # Default cost
    
    async def extract_articles(self, url: str, source_config: Dict) -> Dict:
        """
        Phase 1: Intelligent article discovery using Firecrawl Extract API
        Uses AI to find article links instead of regex patterns
        """
        start_time = time.time()
        source_id = source_config.get('id', 'unknown')
        
        # Проверяем, не является ли сайт неподдерживаемым
        site_check = is_site_unsupported(source_id, url)
        if site_check.get('unsupported'):
            config = site_check['config']
            self.logger.warning(f"Site {source_id} is unsupported by Firecrawl: {config['reason']}")
            return {
                'articles': [],
                'raw_articles': 0,
                'valid_articles': 0,
                'filtered_out': 0,
                'error': f"Site unsupported: {config['reason']}"
            }
        
        with LogContext.operation('extract_articles', url=url):
            try:
                # AI extraction schema for articles
                article_schema = {
                    "type": "object",
                    "properties": {
                        "articles": {
                            "type": "array",
                            "items": {
                                "type": "object", 
                                "properties": {
                                    "title": {"type": "string"},
                                    "url": {"type": "string"},
                                    "published_date": {"type": "string"},
                                    "summary": {"type": "string"},
                                    "is_news_article": {"type": "boolean"}
                                },
                                "required": ["title", "url", "is_news_article"]
                            }
                        }
                    }
                }
                
                # AI instructions for article extraction
                extraction_instructions = """
                Extract AI and technology news articles from this page.
                
                INCLUDE:
                - Recent news articles about AI, machine learning, technology
                - Blog posts with clear publication dates
                - Research announcements and product updates
                - Articles published in the last 30 days
                
                EXCLUDE:
                - Navigation links (About, Contact, Home)
                - Category pages and tag pages
                - Job postings and career pages
                - Advertisement links
                - Social media links
                - Archive or old content (older than 30 days)
                
                For each article:
                - Extract the exact title as it appears
                - Get the full URL (resolve relative URLs)
                - Find publication date if available
                - Write a brief summary if visible on the page
                - Mark is_news_article as true only for actual articles
                
                Focus on quality over quantity - better to miss some articles than include navigation links.
                Limit to maximum 10 most recent articles.
                """
                
                # Build extract parameters - correct structure for Firecrawl v1 Extract API
                params = {
                    'urls': [url],  # Extract API requires array of URLs
                    'prompt': extraction_instructions,  # Use prompt for instructions
                    'schema': article_schema,  # Schema for structured extraction
                    'scrapeOptions': {
                        'onlyMainContent': False,  # Need full page to find article links
                        'timeout': 30000  # 30 seconds for extraction
                    }
                }
                
                # Validate parameters before sending
                params = self._validate_extract_params(params)
                
                self.logger.info(
                    f"Starting AI article extraction for {url}",
                    url=url,
                    timeout=params['scrapeOptions']['timeout'],
                    phase='extract_start',
                    params_debug=json.dumps(params, indent=2)
                )
                
                # Make API request with source_id for network config
                response = await self._make_request('/extract', json=params, source_id=source_config.get('id', 'unknown'))
                
                self.request_count += 1
                cost = 0.005  # Approximate cost for extraction
                self.total_cost += cost
                
                if not response.get('success', False):
                    error_msg = response.get('error', 'Unknown extraction error')
                    self.logger.error(
                        f"AI extraction failed for {url}: {error_msg}",
                        error_type='extraction_failed',
                        error_message=error_msg,
                        phase='extract_error'
                    )
                    return {
                        'success': False,
                        'error': error_msg,
                        'articles': [],
                        'cost': cost,
                        'timestamp': datetime.now().isoformat()
                    }
                
                # Parse extracted articles
                extracted_data = response.get('data', {})
                raw_articles = extracted_data.get('articles', [])
                
                # Filter and validate articles
                valid_articles = []
                for article in raw_articles:
                    if self._validate_extracted_article(article, url):
                        valid_articles.append(article)
                
                duration = time.time() - start_time
                
                self.logger.info(
                    f"AI extraction completed for {url}",
                    url=url,
                    raw_articles=len(raw_articles),
                    valid_articles=len(valid_articles),
                    filtered_out=len(raw_articles) - len(valid_articles),
                    duration=duration,
                    cost=cost,
                    phase='extract_complete'
                )
                
                # Log metrics
                self.logger.log_metrics(
                    'extract_duration',
                    duration,
                    tags={'source': source_config.get('id', 'unknown')}
                )
                
                self.logger.log_metrics(
                    'articles_extracted',
                    len(valid_articles),
                    tags={'source': source_config.get('id', 'unknown')}
                )
                
                return {
                    'success': True,
                    'articles': valid_articles,
                    'raw_articles_count': len(raw_articles),
                    'valid_articles_count': len(valid_articles),
                    'cost': cost,
                    'duration': duration,
                    'timestamp': datetime.now().isoformat()
                }
                
            except Exception as e:
                duration = time.time() - start_time
                self.logger.error(
                    f"Failed to extract articles from {url}: {e}",
                    exc_info=e,
                    url=url,
                    duration=duration,
                    phase='extract_error'
                )
                return {
                    'success': False,
                    'error': str(e),
                    'articles': [],
                    'timestamp': datetime.now().isoformat()
                }
    
    def _validate_extracted_article(self, article: Dict[str, Any], base_url: str) -> bool:
        """
        Validate extracted article data
        
        Args:
            article: Article data from AI extraction
            base_url: Base URL of the source
            
        Returns:
            True if article is valid
        """
        # Must be marked as news article by AI
        if not article.get('is_news_article', False):
            return False
        
        # Must have title and URL
        title = article.get('title', '').strip()
        url = article.get('url', '').strip()
        
        if not title or not url:
            return False
        
        # URL must be valid and from same domain
        if not url.startswith(('http://', 'https://')):
            return False
        
        # Extract domain from base_url and article URL
        try:
            from urllib.parse import urlparse
            base_domain = urlparse(base_url).netloc.lower()
            article_domain = urlparse(url).netloc.lower()
            
            # Must be from same domain or subdomain
            if not (article_domain == base_domain or article_domain.endswith('.' + base_domain)):
                return False
        except Exception:
            return False
        
        # Title should not look like navigation
        navigation_indicators = [
            'about us', 'contact', 'privacy policy', 'terms of service',
            'careers', 'jobs', 'newsletter', 'subscribe', 'login', 'register'
        ]
        
        title_lower = title.lower()
        if any(indicator in title_lower for indicator in navigation_indicators):
            return False
        
        return True

    def get_stats(self) -> Dict:
        """Get service statistics"""
        stats = {
            'request_count': self.request_count,
            'total_cost': round(self.total_cost, 4),
            'avg_cost_per_request': round(self.total_cost / max(self.request_count, 1), 4),
            'daily_limit': self.daily_limit,
            'remaining_requests': self.daily_limit - self.request_count,
            'api_key_masked': f"{self.api_key[:8]}...{self.api_key[-4:]}" if self.api_key else None
        }
        
        # Log current stats
        self.logger.info(
            "Firecrawl service statistics",
            stats=stats,
            cost_per_day_projection=stats['total_cost'] * (self.daily_limit / max(self.request_count, 1))
        )
        
        return stats
        
    async def close(self):
        """Close the service and cleanup resources"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.logger.info(
                "FirecrawlService closed",
                total_requests=self.request_count,
                total_cost=self.total_cost
            )