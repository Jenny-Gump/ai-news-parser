"""
Улучшенный модуль для извлечения полных текстов и медиа из статей
"""
import requests
from bs4 import BeautifulSoup
import newspaper
from typing import Optional, Dict, List, Tuple
import time
import random
from urllib.parse import urlparse, urljoin
from datetime import datetime
import hashlib
import mimetypes
from pathlib import Path
import shutil
from PIL import Image
import io

# Try to import trafilatura
try:
    import trafilatura
    TRAFILATURA_AVAILABLE = True
except ImportError:
    TRAFILATURA_AVAILABLE = False

from database import Database
from logger import Logger
# from browser_scraper import BrowserScraper  # Removed - using Firecrawl now
# from scraper_factory import ScraperFactory  # Removed - using Firecrawl now


class MediaExtractor:
    """Класс для извлечения и сохранения медиафайлов"""
    
    def __init__(self, base_dir: str = "data/media"):
        self.base_dir = Path(base_dir)
        self.logger = Logger("media_extractor")
        
        # Создаем структуру директорий
        self.images_dir = self.base_dir / "images"
        self.videos_dir = self.base_dir / "videos"
        self.thumbnails_dir = self.base_dir / "thumbnails"
        
        for dir_path in [self.images_dir, self.videos_dir, self.thumbnails_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        # Настройки
        self.max_image_size = 10 * 1024 * 1024  # 10MB
        self.max_video_size = 100 * 1024 * 1024  # 100MB
        self.thumbnail_size = (300, 300)
        self.allowed_image_types = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
        self.allowed_video_types = {'.mp4', '.webm', '.avi', '.mov'}
    
    def extract_media_urls(self, html: str, base_url: str) -> List[Dict]:
        """Извлекает URLs медиафайлов из HTML"""
        soup = BeautifulSoup(html, 'html.parser')
        media_items = []
        
        # Извлекаем изображения
        for img in soup.find_all('img'):
            src = img.get('src')
            if not src:
                continue
            
            # Преобразуем относительные URL в абсолютные
            full_url = urljoin(base_url, src)
            
            media_items.append({
                'url': full_url,
                'type': 'image',
                'alt_text': img.get('alt', ''),
                'caption': self._find_image_caption(img)
            })
        
        # Извлекаем видео
        for video in soup.find_all(['video', 'iframe']):
            if video.name == 'video':
                # HTML5 video
                src = video.get('src')
                if not src:
                    source = video.find('source')
                    if source:
                        src = source.get('src')
                
                if src:
                    media_items.append({
                        'url': urljoin(base_url, src),
                        'type': 'video'
                    })
            
            elif video.name == 'iframe':
                # YouTube, Vimeo и другие embed
                src = video.get('src')
                if src and any(provider in src for provider in ['youtube.com', 'vimeo.com']):
                    media_items.append({
                        'url': src,
                        'type': 'video',
                        'caption': 'Embedded video'
                    })
        
        return media_items
    
    def _find_image_caption(self, img_tag) -> Optional[str]:
        """Пытается найти подпись к изображению"""
        # Проверяем figcaption
        parent = img_tag.parent
        if parent and parent.name == 'figure':
            figcaption = parent.find('figcaption')
            if figcaption:
                return figcaption.get_text(strip=True)
        
        # Проверяем title атрибут
        title = img_tag.get('title')
        if title:
            return title
        
        return None
    
    def download_media(self, url: str, media_type: str, 
                      article_id: int) -> Tuple[Optional[str], Optional[int], Optional[str]]:
        """
        Скачивает медиафайл
        Возвращает: (file_path, file_size, error)
        """
        try:
            # Определяем тип и проверяем размер
            response = requests.head(url, timeout=10, allow_redirects=True)
            content_length = int(response.headers.get('Content-Length', 0))
            
            if media_type == 'image' and content_length > self.max_image_size:
                return None, None, f"Image too large: {content_length} bytes"
            elif media_type == 'video' and content_length > self.max_video_size:
                return None, None, f"Video too large: {content_length} bytes"
            
            # Скачиваем файл
            response = requests.get(url, stream=True, timeout=30)
            response.raise_for_status()
            
            # Определяем расширение файла
            content_type = response.headers.get('Content-Type', '')
            ext = mimetypes.guess_extension(content_type) or self._get_extension_from_url(url)
            
            if not ext:
                return None, None, "Could not determine file extension"
            
            # Генерируем имя файла
            url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
            timestamp = datetime.now().strftime('%Y/%m')
            
            if media_type == 'image':
                base_path = self.images_dir / timestamp
            else:
                base_path = self.videos_dir / timestamp
            
            base_path.mkdir(parents=True, exist_ok=True)
            
            filename = f"{url_hash}_{article_id}{ext}"
            file_path = base_path / filename
            
            # Сохраняем файл
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            file_size = file_path.stat().st_size
            
            # Создаем миниатюру для изображений
            if media_type == 'image':
                self._create_thumbnail(file_path, article_id)
            
            return str(file_path), file_size, None
            
        except Exception as e:
            self.logger.error(f"Error downloading {url}: {str(e)}")
            return None, None, str(e)
    
    def _get_extension_from_url(self, url: str) -> Optional[str]:
        """Получает расширение файла из URL"""
        path = urlparse(url).path
        if '.' in path:
            ext = '.' + path.split('.')[-1].lower()
            if ext in self.allowed_image_types or ext in self.allowed_video_types:
                return ext
        return None
    
    def _create_thumbnail(self, image_path: Path, article_id: int):
        """Создает миниатюру изображения"""
        try:
            with Image.open(image_path) as img:
                # Конвертируем в RGB если нужно
                if img.mode in ('RGBA', 'LA'):
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                    img = background
                
                # Создаем миниатюру
                img.thumbnail(self.thumbnail_size, Image.Resampling.LANCZOS)
                
                # Сохраняем
                thumb_dir = self.thumbnails_dir / image_path.parent.relative_to(self.images_dir)
                thumb_dir.mkdir(parents=True, exist_ok=True)
                
                thumb_path = thumb_dir / f"thumb_{image_path.name}"
                img.save(thumb_path, 'JPEG', quality=85)
                
        except Exception as e:
            self.logger.error(f"Error creating thumbnail: {str(e)}")


class EnhancedArticleScraper:
    """Улучшенный класс для полного парсинга статей"""
    
    def __init__(self, database: Database, logger: Logger):
        self.db = database
        self.logger = logger
        self.media_extractor = MediaExtractor()
        
        # HTTP сессия для обычных запросов
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
        
        # Browser scraper будет создаваться при необходимости
        self.browser_scraper = None
        
        # Rate limiting
        self.last_request_time = {}
        self.min_delay = 2.0
        
        # Парсеры для разных сайтов
        self.site_parsers = {
            'techcrunch.com': self._parse_techcrunch,
            'bbc.com': self._parse_bbc,
            'wired.com': self._parse_generic,
            'theverge.com': self._parse_generic,
            'arstechnica.com': self._parse_generic,
            'default': self._parse_generic
        }
    
    def process_article(self, article_id: str) -> Dict[str, bool]:
        """
        Полная обработка статьи: текст + медиа
        Возвращает словарь с результатами
        """
        results = {
            'content_parsed': False,
            'media_extracted': False,
            'media_downloaded': False
        }
        
        # Получаем данные статьи по article_id
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM articles WHERE article_id = ?", (article_id,))
            row = cursor.fetchone()
            article = dict(row) if row else None
        
        if not article:
            self.logger.error(f"Article {article_id} not found")
            return results
        
        url = article['url']
        self.logger.info(f"Processing article {article_id}: {url}")
        
        # В новой БД нет parsing_jobs, используем статусы в articles и media_files
        # Обновляем статус парсинга
        self.db.update_article_status(article_id, 'parsing')
        
        try:
            # Always use HTTP scraper - ScraperFactory removed
            use_browser = False  # ScraperFactory.should_use_browser(url)
            
            # Always use HTTP scraper now - browser scraper removed
            if False:  # Disabled browser scraper - using Firecrawl instead
                pass
            else:
                # Используем обычный HTTP scraper
                self.logger.info(f"Using HTTP scraper for {url}")
                
                # Скачиваем HTML
                html = self._fetch_page(url)
                if not html:
                    self.db.update_article_status(article_id, 'failed', "Failed to fetch page")
                    return results
                
                # Парсим контент
                content = self._extract_content(html, url)
                
                # Извлекаем медиа для HTTP scraper
                media_urls = self.media_extractor.extract_media_urls(html, url)
            
            if content and len(content) > 200:
                self.db.update_article_content(article_id, content, 'completed')
                results['content_parsed'] = True
            else:
                self.db.update_article_status(article_id, 'failed', "Insufficient content extracted")
            
            # Обрабатываем медиафайлы
            
            if media_urls:
                results['media_extracted'] = True
                downloaded_count = 0
                
                for media_item in media_urls:
                    # Добавляем в БД
                    media_item['article_id'] = article_id
                    media_item['source_id'] = article.get('source_id', 'unknown')
                    media_id = self.db.insert_media(media_item)
                    
                    if media_id:
                        # Скачиваем файл
                        file_path, file_size, error = self.media_extractor.download_media(
                            media_item['url'],
                            media_item['type'],
                            article_id
                        )
                        
                        if file_path:
                            self.db.update_media_status(
                                media_id, 'downloaded', 
                                file_path=file_path
                            )
                            downloaded_count += 1
                        else:
                            self.db.update_media_status(
                                media_id, 'failed',
                                error=error
                            )
                
                # Счетчик медиа обновляется автоматически в insert_media
                
                if downloaded_count > 0:
                    results['media_downloaded'] = True
                    # Медиа успешно загружены
                    pass
                else:
                    self.logger.warning(f"No media downloaded for article {article_id}")
            else:
                self.logger.info(f"No media found in article {article_id}")
            
        except Exception as e:
            self.logger.error(f"Error processing article {article_id}: {str(e)}")
            self.db.update_article_status(article_id, 'failed', str(e))
        
        return results
    
    def _fetch_page(self, url: str) -> Optional[str]:
        """Скачивает страницу с rate limiting"""
        # Rate limiting
        domain = urlparse(url).netloc
        if domain in self.last_request_time:
            elapsed = time.time() - self.last_request_time[domain]
            if elapsed < self.min_delay:
                sleep_time = self.min_delay - elapsed + random.uniform(0.5, 1.5)
                time.sleep(sleep_time)
        
        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            self.last_request_time[domain] = time.time()
            return response.text
        except Exception as e:
            self.logger.error(f"Error fetching {url}: {str(e)}")
            return None
    
    def _extract_content(self, html: str, url: str) -> Optional[str]:
        """Извлекает текстовый контент с использованием Trafilatura и fallback методов"""
        # Сначала пробуем Trafilatura (если доступна)
        if TRAFILATURA_AVAILABLE:
            try:
                content = trafilatura.extract(html, include_comments=False, include_tables=True)
                if content and len(content) > 200:
                    self.logger.info(f"Successfully extracted content using Trafilatura: {len(content)} chars")
                    return content
            except Exception as e:
                self.logger.debug(f"Trafilatura extraction failed: {str(e)}")
        
        # Fallback к специализированным парсерам сайтов
        domain = urlparse(url).netloc.replace('www.', '')
        parser = self.site_parsers.get(domain, self.site_parsers['default'])
        
        try:
            content = parser(html, url)
            if content and len(content) > 200:
                self.logger.info(f"Successfully extracted content using site parser: {len(content)} chars")
                return content
        except Exception as e:
            self.logger.error(f"Site parser failed: {str(e)}")
        
        # Последний fallback
        return self._parse_fallback(html)
    
    def _parse_generic(self, html: str, url: str) -> Optional[str]:
        """Универсальный парсер с Trafilatura и newspaper3k fallback"""
        # Пробуем Trafilatura сначала
        if TRAFILATURA_AVAILABLE:
            try:
                content = trafilatura.extract(html, include_comments=False, include_tables=True)
                if content and len(content) > 200:
                    return content.strip()
            except Exception as e:
                self.logger.debug(f"Trafilatura failed in generic parser: {str(e)}")
        
        # Fallback к newspaper3k
        try:
            article = newspaper.Article(url)
            article.set_html(html)
            article.parse()
            
            if article.text and len(article.text) > 200:
                return article.text.strip()
        except Exception as e:
            self.logger.debug(f"Newspaper3k failed: {str(e)}")
        
        return self._parse_fallback(html)
    
    def _parse_fallback(self, html: str) -> Optional[str]:
        """Запасной парсер с BeautifulSoup"""
        soup = BeautifulSoup(html, 'html.parser')
        
        # Удаляем ненужные элементы
        for tag in soup(['script', 'style', 'nav', 'header', 'footer', 'aside', 'advertisement']):
            tag.decompose()
        
        # Ищем основной контент с расширенными селекторами
        content_selectors = [
            'article', '[role="main"]', 'main', '.main-content',
            '.article-content', '.post-content', '.entry-content',
            '.content', '.post-body', '.article-body', '.story-body'
        ]
        
        for selector in content_selectors:
            element = soup.select_one(selector)
            if element:
                paragraphs = element.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote', 'li'])
                text = '\n\n'.join(p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True))
                if len(text) > 200:
                    self.logger.info(f"Fallback parser extracted {len(text)} chars using selector {selector}")
                    return text
        
        # Последняя попытка - все параграфы
        all_paragraphs = soup.find_all('p')
        text = '\n\n'.join(
            p.get_text(strip=True) for p in all_paragraphs 
            if len(p.get_text(strip=True)) > 50
        )
        
        if len(text) > 200:
            self.logger.info(f"Fallback parser extracted {len(text)} chars from all paragraphs")
            return text
        
        self.logger.warning("All content extraction methods failed")
        return None
    
    def _parse_techcrunch(self, html: str, url: str) -> Optional[str]:
        """Парсер для TechCrunch"""
        soup = BeautifulSoup(html, 'html.parser')
        
        article = soup.find('div', class_='article-content')
        if article:
            # Удаляем рекламу
            for ad in article.find_all(class_=['ad', 'related', 'newsletter']):
                ad.decompose()
            
            paragraphs = article.find_all(['p', 'h2', 'h3', 'blockquote'])
            text = '\n\n'.join(p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True))
            if text:
                return text
        
        return self._parse_generic(html, url)
    
    def _parse_bbc(self, html: str, url: str) -> Optional[str]:
        """Парсер для BBC"""
        soup = BeautifulSoup(html, 'html.parser')
        
        article = soup.find('article')
        if article:
            text_blocks = article.find_all(['div', 'p'], attrs={'data-component': 'text-block'})
            if text_blocks:
                text = '\n\n'.join(block.get_text(strip=True) for block in text_blocks)
                if text:
                    return text
        
        return self._parse_generic(html, url)
    
    def process_pending_articles(self, limit: int = 50):
        """Обрабатывает непарсенные статьи"""
        articles = self.db.get_pending_articles(limit=limit)
        
        self.logger.info(f"Found {len(articles)} articles to process")
        
        stats = {
            'total': len(articles),
            'content_success': 0,
            'media_success': 0,
            'failed': 0
        }
        
        for i, article in enumerate(articles, 1):
            self.logger.info(f"Processing {i}/{len(articles)}: {article['title']}")
            
            # Обновляем статус на "в процессе"
            self.db.update_article_status(article['article_id'], 'parsing')
            
            results = self.process_article(article['article_id'])
            
            if results['content_parsed']:
                stats['content_success'] += 1
            if results['media_downloaded']:
                stats['media_success'] += 1
            if not results['content_parsed']:
                stats['failed'] += 1
            
            # Задержка между статьями
            if i < len(articles):
                time.sleep(random.uniform(3, 6))
        
        self.logger.info(
            f"Processing complete. Content: {stats['content_success']}/{stats['total']}, "
            f"Media: {stats['media_success']}/{stats['total']}, "
            f"Failed: {stats['failed']}"
        )
        
        # Закрываем browser scraper если он был создан
        self._cleanup_browser_scraper()
        
        return stats
    
    def _cleanup_browser_scraper(self):
        """Закрывает browser scraper если он был инициализирован"""
        if self.browser_scraper:
            try:
                self.browser_scraper.__exit__(None, None, None)
                self.browser_scraper = None
                self.logger.info("Browser scraper closed")
            except Exception as e:
                self.logger.error(f"Error closing browser scraper: {e}")