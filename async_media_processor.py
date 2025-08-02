#!/usr/bin/env python3
"""
Async Media Processor - Phase 3 для двухфазной архитектуры RSS парсинга
Асинхронная обработка медиа-контента: изображения, видео, мета-данные
"""
import os
import asyncio
import aiohttp
import aiofiles
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any, Tuple
import json
import hashlib
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse
from dotenv import load_dotenv
from database import Database
from centralized_logging import get_logger, LogContext
from media_config_loader import MediaConfigLoader
import time
import uuid

# Load environment variables
load_dotenv()


class AsyncMediaProcessor:
    """
    Асинхронный процессор медиа-контента для статей
    Извлекает и кэширует изображения, видео и метаданные
    """
    
    def __init__(self):
        self.logger = get_logger('ai_news_parser.media_processor')
        self.db = Database()
        
        # Настройки медиа-обработки
        self.max_concurrent = 5  # Параллельные загрузки медиа
        self.max_file_size = 10 * 1024 * 1024  # 10MB максимум
        self.timeout = 30  # Таймаут загрузки
        
        # Поддерживаемые форматы
        self.image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.ico', '.bmp'}
        self.video_extensions = {'.mp4', '.webm', '.avi', '.mov', '.mkv', '.m4v'}
        
        # MIME типы
        self.image_mime_types = {
            'image/jpeg', 'image/png', 'image/gif', 'image/webp', 
            'image/svg+xml', 'image/x-icon', 'image/bmp'
        }
        self.video_mime_types = {
            'video/mp4', 'video/webm', 'video/avi', 'video/quicktime',
            'video/x-msvideo', 'video/x-matroska'
        }
        
        # Создаём базовую директорию для медиа
        self.media_base_dir = Path("media")
        self.media_base_dir.mkdir(exist_ok=True)
        
        # Загрузчик конфигураций медиа-фильтров
        try:
            self.config_loader = MediaConfigLoader()
            self.global_config = self.config_loader.load_global_config()
            
            # Получаем статистику конфигураций
            config_summary = self.config_loader.get_config_summary()
            self.logger.info(
                "MediaConfigLoader initialized successfully",
                global_patterns=config_summary.get('global_patterns_count', 0),
                available_sources=config_summary.get('sources_count', 0),
                config_sources=config_summary.get('available_sources', [])
            )
            
        except Exception as e:
            self.logger.error(f"Failed to load media configurations: {e}")
            # Fallback на базовые настройки
            self.config_loader = None
            self.global_config = {
                'exclude_patterns': [
                    r'author_profile_images', r'logo\.', r'icon\.', r'favicon',
                    r'/social/', r'/share/', r'banner', r'advertisement', 
                    r'avatar', r'profile_pic', r'profile-image', r'author-avatar'
                ],
                'exclude_sizes': ['w=96', 'w=48', 'w=32', 'h=96', 'h=48', 'h=32'],
                'min_width': 200,
                'max_per_article': 20,
                'max_failures_per_domain': 5
            }
            self.logger.warning("Using fallback media filter configuration")
        
        # Circuit breaker для проблемных URL
        self.failed_urls = set()
        self.max_failures_per_domain = self.global_config.get('max_failures_per_domain', 5)
        self.domain_failures = {}
        
        self.logger.info(
            "AsyncMediaProcessor initialized",
            max_concurrent=self.max_concurrent,
            max_file_size=self.max_file_size,
            media_dir=str(self.media_base_dir),
            config_loader_enabled=self.config_loader is not None,
            max_failures_per_domain=self.max_failures_per_domain
        )
    
    async def process_article_media(self, article_id: str, content: str, html: str = "", 
                                  base_url: str = "", source_id: str = "", 
                                  enhanced_media: List[Dict] = None) -> Dict:
        """
        Обрабатывает медиа-контент для статьи
        
        Args:
            article_id: ID статьи
            content: Markdown контент статьи
            html: HTML контент (если доступен)
            base_url: Базовый URL для resolve относительных ссылок
            source_id: ID источника для организации файлов
            enhanced_media: Расширенные медиа данные из Firecrawl (если доступны)
            
        Returns:
            Статистика обработки медиа
        """
        start_time = time.time()
        
        with LogContext.operation('process_article_media', article_id=article_id, source_id=source_id):
            self.logger.info(
                "Starting media processing for article",
                article_id=article_id,
                source_id=source_id,
                content_length=len(content),
                html_length=len(html)
            )
            
            # Используем enhanced_media если доступно, иначе извлекаем из контента
            if enhanced_media:
                raw_media_urls = enhanced_media
                self.logger.info(
                    "Using enhanced media data from Firecrawl",
                    article_id=article_id,
                    enhanced_media_count=len(enhanced_media)
                )
            else:
                raw_media_urls = self._extract_media_urls(content, html, base_url)
            
            initial_count = len(raw_media_urls)
            
            # Дедупликация медиа URL
            media_urls = self._deduplicate_media_urls(raw_media_urls, source_id)
            deduped_count = len(media_urls)
            
            # Фильтрация нежелательных медиа
            media_urls = self._filter_unwanted_media(media_urls, source_id)
            final_count = len(media_urls)
            
            self.logger.info(
                "Media filtering statistics",
                article_id=article_id,
                source_id=source_id,
                raw_count=initial_count,
                after_dedup=deduped_count,
                after_filter=final_count,
                duplicates_removed=initial_count - deduped_count,
                unwanted_removed=deduped_count - final_count
            )
            
            if not media_urls:
                self.logger.info(
                    "No media URLs found in article",
                    article_id=article_id
                )
                return {
                    'success': True,
                    'media_processed': 0,
                    'media_downloaded': 0,
                    'media_failed': 0,
                    'duration': time.time() - start_time
                }
            
            self.logger.info(
                f"Found {len(media_urls)} media URLs",
                article_id=article_id,
                media_count=len(media_urls),
                media_types=self._count_media_types(media_urls)
            )
            
            # Инициализируем статистику
            stats = {
                'media_processed': 0,
                'media_downloaded': 0,
                'media_failed': 0,
                'media_skipped': 0,
                'errors': []
            }
            
            # Создаём семафор для контроля параллелизма
            semaphore = asyncio.Semaphore(self.max_concurrent)
            
            # Создаём единую сессию для всех запросов
            async with aiohttp.ClientSession() as session:
                # Создаём задачи для обработки медиа
                tasks = []
                for media_info in media_urls:
                    task = self._process_single_media(
                        media_info, article_id, source_id, semaphore, session
                    )
                    tasks.append(task)
                
                # Ждем завершения всех задач
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Обрабатываем результаты
                for media_info, result in zip(media_urls, results):
                    stats['media_processed'] += 1
                    
                    if isinstance(result, Exception):
                        stats['media_failed'] += 1
                        stats['errors'].append({
                            'url': media_info['url'],
                            'error': str(result)
                        })
                        self.logger.error(
                            f"Media processing failed: {result}",
                            article_id=article_id,
                            media_url=media_info['url'][:100]
                        )
                    elif result and result.get('success'):
                        if result.get('downloaded'):
                            stats['media_downloaded'] += 1
                        else:
                            stats['media_skipped'] += 1
                    else:
                        stats['media_failed'] += 1
            
            # Обновляем media_count в статье
            await self._update_article_media_count(article_id, stats['media_downloaded'])
            
            # Финальная статистика
            duration = time.time() - start_time
            stats['duration'] = duration
            stats['success'] = True
            
            self.logger.info(
                "Media processing completed",
                article_id=article_id,
                **stats,
                avg_time_per_media=duration / max(stats['media_processed'], 1)
            )
            
            return stats
    
    def _extract_media_urls(self, content: str, html: str, base_url: str) -> List[Dict]:
        """
        Извлекает медиа URL из контента
        """
        media_urls = []
        seen_urls = set()
        
        # Извлекаем из Markdown
        # Изображения: ![alt](url)
        markdown_images = re.findall(r'!\[([^\]]*)\]\(([^\)]+)\)', content)
        for alt_text, url in markdown_images:
            url = self._resolve_url(url, base_url)
            if url and url not in seen_urls:
                seen_urls.add(url)
                media_urls.append({
                    'url': url,
                    'type': 'image',
                    'alt_text': alt_text.strip(),
                    'source': 'markdown'
                })
        
        # Извлекаем из HTML если доступен
        if html:
            # Изображения из HTML
            img_pattern = r'<img[^>]+src=["\']([^"\']+)["\'][^>]*(?:alt=["\']([^"\']*)["\'])?[^>]*>'
            for match in re.finditer(img_pattern, html, re.IGNORECASE):
                url = self._resolve_url(match.group(1), base_url)
                alt_text = match.group(2) or ""
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    media_urls.append({
                        'url': url,
                        'type': 'image',
                        'alt_text': alt_text.strip(),
                        'source': 'html_img'
                    })
            
            # Видео из HTML
            video_pattern = r'<video[^>]+src=["\']([^"\']+)["\'][^>]*>'
            for match in re.finditer(video_pattern, html, re.IGNORECASE):
                url = self._resolve_url(match.group(1), base_url)
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    media_urls.append({
                        'url': url,
                        'type': 'video',
                        'alt_text': '',
                        'source': 'html_video'
                    })
            
            # YouTube/Vimeo embeds
            iframe_pattern = r'<iframe[^>]+src=["\']([^"\']*(?:youtube\.com|youtu\.be|vimeo\.com)[^"\']*)["\'][^>]*>'
            for match in re.finditer(iframe_pattern, html, re.IGNORECASE):
                url = match.group(1)
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    media_urls.append({
                        'url': url,
                        'type': 'video_embed',
                        'alt_text': '',
                        'source': 'html_iframe'
                    })
        
        # Фильтруем валидные URL
        valid_media = []
        for media in media_urls:
            if self._is_valid_media_url(media['url']):
                valid_media.append(media)
        
        return valid_media
    
    def _resolve_url(self, url: str, base_url: str) -> Optional[str]:
        """
        Разрешает относительные URL в абсолютные
        """
        if not url or not url.strip():
            return None
        
        url = url.strip()
        
        # Уже абсолютный URL
        if url.startswith(('http://', 'https://')):
            return url
        
        # Относительный URL
        if url.startswith('/') and base_url:
            return urljoin(base_url, url)
        
        # Относительный без слеша
        if base_url and not url.startswith(('mailto:', 'javascript:', 'data:')):
            return urljoin(base_url, url)
        
        return None
    
    def _is_valid_media_url(self, url: str) -> bool:
        """
        Проверяет, является ли URL валидным медиа
        """
        if not url or url in self.failed_urls:
            return False
        
        try:
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                return False
            
            # Проверяем домен на количество ошибок
            domain = parsed.netloc.lower()
            if self.domain_failures.get(domain, 0) >= self.max_failures_per_domain:
                return False
            
            # Проверяем расширение
            path_lower = parsed.path.lower()
            if any(path_lower.endswith(ext) for ext in self.image_extensions | self.video_extensions):
                return True
            
            # Разрешаем URL без расширения (будем проверять MIME-type)
            return True
            
        except Exception:
            return False
    
    def _deduplicate_media_urls(self, media_urls: List[Dict], source_id: str) -> List[Dict]:
        """
        Удаляет дубликаты медиа URL с использованием конфигураций из MediaConfigLoader
        """
        unique_media = {}
        
        # Получаем конфигурацию для источника
        if self.config_loader:
            try:
                source_config = self.config_loader.get_config_for_source(source_id)
            except Exception as e:
                self.logger.warning(f"Failed to load config for source {source_id}: {e}")
                source_config = self.global_config
        else:
            # Fallback - используем legacy rules для известных источников
            legacy_rules = {
                'theverge': {'remove_crop_params': True, 'dedupe_base_url': True},
                'the_verge_ai': {'remove_crop_params': True, 'dedupe_base_url': True},
                'techcrunch': {},
                'arstechnica': {}
            }
            source_config = legacy_rules.get(source_id, {})
        
        for media in media_urls:
            url = media['url']
            base_url = url.split('?')[0]  # Убираем query параметры
            
            # Обработка crop параметров для The Verge и похожих источников
            if (source_config.get('remove_crop_params') or 
                source_config.get('normalize_crop_urls') or 
                'cdn.vox-cdn.com' in url):
                
                # Убираем версии из имени файла (IMG_3296.0.jpeg -> IMG_3296.jpeg)
                parts = base_url.split('/')
                if len(parts) > 1 and parts[-1].count('.') > 1:
                    filename = parts[-1]
                    name_parts = filename.split('.')
                    if len(name_parts) > 2 and name_parts[-2].isdigit():
                        # Восстанавливаем оригинальное имя без версии
                        parts[-1] = f"{'.'.join(name_parts[:-2])}.{name_parts[-1]}"
                        base_url = '/'.join(parts)
                
                # Убираем размеры из пути (например, /300x200/image.jpg -> /image.jpg)
                base_url = re.sub(r'/\d+x\d+/', '/', base_url)
                base_url = re.sub(r'_\d+x\d+', '', base_url)
            
            # Применяем dedupe_base_url логику
            if source_config.get('dedupe_base_url', True):
                # Сохраняем только первый вариант каждого изображения
                if base_url not in unique_media:
                    unique_media[base_url] = media
            else:
                # Без дедупликации по base_url
                unique_media[url] = media
        
        result = list(unique_media.values())
        
        # Ограничиваем количество вариантов если указано в конфиге
        max_variants = source_config.get('max_variants_per_base', None)
        if max_variants and len(result) > max_variants:
            self.logger.debug(f"Limiting variants from {len(result)} to {max_variants} for source {source_id}")
            result = result[:max_variants]
                
        return result
    
    def _filter_unwanted_media(self, media_urls: List[Dict], source_id: str) -> List[Dict]:
        """
        Фильтрует нежелательные медиафайлы с использованием конфигураций из MediaConfigLoader
        """
        filtered_media = []
        
        # Получаем конфигурацию для источника
        if self.config_loader:
            try:
                source_config = self.config_loader.get_config_for_source(source_id)
            except Exception as e:
                self.logger.warning(f"Failed to load config for source {source_id}: {e}")
                source_config = self.global_config
        else:
            # Fallback на глобальную конфигурацию
            source_config = self.global_config
        
        # Получаем паттерны исключения
        exclude_patterns = source_config.get('exclude_patterns', [])
        exclude_sizes = source_config.get('exclude_sizes', [])
        exclude_domains = source_config.get('exclude_domains', [])
        exclude_extensions = source_config.get('exclude_extensions', [])
        exclude_mime_types = source_config.get('exclude_mime_types', [])
        
        for media in media_urls:
            url = media['url'].lower()
            alt_text = media.get('alt_text', '').lower()
            
            # Проверяем паттерны исключения в URL
            skip = False
            for pattern in exclude_patterns:
                if re.search(pattern, url, re.IGNORECASE):
                    self.logger.debug(f"Skipping media due to pattern {pattern}: {url[:100]}")
                    skip = True
                    break
            
            if skip:
                continue
            
            # Проверяем размеры в URL
            for size_param in exclude_sizes:
                if size_param in url:
                    self.logger.debug(f"Skipping small media: {url[:100]}")
                    skip = True
                    break
            
            if skip:
                continue
            
            # Проверяем домены исключения
            for domain in exclude_domains:
                if domain in url:
                    self.logger.debug(f"Skipping media from excluded domain {domain}: {url[:100]}")
                    skip = True
                    break
            
            if skip:
                continue
            
            # Проверяем расширения исключения
            for ext in exclude_extensions:
                if url.endswith(ext):
                    self.logger.debug(f"Skipping media with excluded extension {ext}: {url[:100]}")
                    skip = True
                    break
            
            if skip:
                continue
            
            # Проверяем alt text на нежелательные паттерны
            unwanted_alt_patterns = ['logo', 'avatar', 'profile', 'author', 'icon', 'banner']
            for pattern in unwanted_alt_patterns:
                if pattern in alt_text:
                    self.logger.debug(f"Skipping media due to alt text: {alt_text}")
                    skip = True
                    break
            
            if not skip:
                filtered_media.append(media)
        
        # Ограничиваем количество медиа на статью
        max_media = source_config.get('max_per_article', 20)
        if len(filtered_media) > max_media:
            self.logger.info(f"Limiting media from {len(filtered_media)} to {max_media} items for source {source_id}")
            # Приоритизируем медиа с alt text
            filtered_media.sort(key=lambda x: (
                0 if x.get('alt_text') else 1,  # Сначала с alt text
                0 if x.get('source') == 'markdown' else 1  # Потом из markdown
            ))
            filtered_media = filtered_media[:max_media]
        
        return filtered_media
    
    def _count_media_types(self, media_urls: List[Dict]) -> Dict:
        """
        Подсчитывает типы медиа
        """
        counts = {'image': 0, 'video': 0, 'video_embed': 0, 'unknown': 0}
        for media in media_urls:
            media_type = media.get('type', 'unknown')
            counts[media_type] = counts.get(media_type, 0) + 1
        return counts
    
    async def _process_single_media(self, media_info: Dict, article_id: str, 
                                  source_id: str, semaphore: asyncio.Semaphore, 
                                  session: aiohttp.ClientSession) -> Dict:
        """
        Обрабатывает одно медиа
        """
        async with semaphore:
            return await self._download_and_save_media(media_info, article_id, source_id, session)
    
    async def _download_and_save_media(self, media_info: Dict, article_id: str, 
                                     source_id: str, session: aiohttp.ClientSession) -> Dict:
        """
        Скачивает и сохраняет медиа-файл
        """
        url = media_info['url']
        media_type = media_info.get('type', 'unknown')
        
        try:
            # Для video embeds не скачиваем, только сохраняем метаданные
            if media_type == 'video_embed':
                return await self._save_embed_metadata(media_info, article_id, source_id)
            
            # Проверяем HEAD запросом информацию о файле
            head_info = await self._get_head_info(url, session)
            if not head_info['valid']:
                return {'success': False, 'error': head_info['error']}
            
            # Генерируем уникальный ID для медиа
            media_id = str(uuid.uuid4())
            
            # Определяем путь для сохранения
            file_path = self._generate_file_path(source_id, article_id, media_id, head_info)
            
            # Проверяем, не существует ли уже такой файл
            if file_path.exists():
                self.logger.debug(f"Media file already exists: {file_path}")
                return await self._save_media_record(media_info, article_id, source_id, media_id, 
                                                   file_path, head_info, downloaded=False)
            
            # Скачиваем файл
            download_result = await self._download_file(url, file_path, session, head_info)
            if not download_result['success']:
                return download_result
            
            # Сохраняем запись в БД
            return await self._save_media_record(media_info, article_id, source_id, media_id, 
                                               file_path, head_info, downloaded=True)
            
        except Exception as e:
            self.logger.error(f"Error processing media {url}: {e}")
            self._record_domain_failure(url)
            return {'success': False, 'error': str(e)}
    
    async def _get_head_info(self, url: str, session: aiohttp.ClientSession) -> Dict:
        """
        Получает информацию о файле через HEAD запрос
        """
        try:
            async with session.head(url, timeout=10) as response:
                if response.status != 200:
                    return {'valid': False, 'error': f'HTTP {response.status}'}
                
                content_type = response.headers.get('content-type', '').lower()
                content_length = response.headers.get('content-length')
                
                # Проверяем MIME-type
                if not (content_type.startswith('image/') or content_type.startswith('video/')):
                    return {'valid': False, 'error': f'Invalid content type: {content_type}'}
                
                # Проверяем размер
                if content_length:
                    size = int(content_length)
                    if size > self.max_file_size:
                        return {'valid': False, 'error': f'File too large: {size} bytes'}
                else:
                    size = 0
                
                return {
                    'valid': True,
                    'mime_type': content_type,
                    'file_size': size,
                    'headers': dict(response.headers)
                }
                
        except Exception as e:
            return {'valid': False, 'error': str(e)}
    
    def _generate_file_path(self, source_id: str, article_id: str, media_id: str, head_info: Dict) -> Path:
        """
        Генерирует путь для сохранения файла
        """
        # Определяем расширение по MIME-type
        mime_type = head_info.get('mime_type', '')
        if 'jpeg' in mime_type:
            ext = '.jpg'
        elif 'png' in mime_type:
            ext = '.png'
        elif 'gif' in mime_type:
            ext = '.gif'
        elif 'webp' in mime_type:
            ext = '.webp'
        elif 'svg' in mime_type:
            ext = '.svg'
        elif 'mp4' in mime_type:
            ext = '.mp4'
        elif 'webm' in mime_type:
            ext = '.webm'
        else:
            ext = '.bin'
        
        # Создаём структуру директорий: media/source_id/YYYY-MM/
        date_dir = datetime.now().strftime('%Y-%m')
        source_dir = self.media_base_dir / source_id / date_dir
        source_dir.mkdir(parents=True, exist_ok=True)
        
        # Имя файла: media_id + расширение
        filename = f"{media_id}{ext}"
        
        return source_dir / filename
    
    async def _download_file(self, url: str, file_path: Path, session: aiohttp.ClientSession, 
                           head_info: Dict) -> Dict:
        """
        Скачивает файл
        """
        try:
            async with session.get(url, timeout=self.timeout) as response:
                if response.status != 200:
                    return {'success': False, 'error': f'HTTP {response.status}'}
                
                # Проверяем размер во время загрузки
                downloaded_size = 0
                
                async with aiofiles.open(file_path, 'wb') as f:
                    async for chunk in response.content.iter_chunked(8192):
                        downloaded_size += len(chunk)
                        if downloaded_size > self.max_file_size:
                            # Удаляем частично загруженный файл
                            try:
                                file_path.unlink()
                            except:
                                pass
                            return {'success': False, 'error': 'File too large during download'}
                        
                        await f.write(chunk)
                
                # Обновляем размер файла
                head_info['file_size'] = downloaded_size
                
                self.logger.debug(
                    f"Downloaded media file",
                    url=url[:100],
                    file_path=str(file_path),
                    file_size=downloaded_size
                )
                
                return {'success': True, 'file_size': downloaded_size}
                
        except Exception as e:
            # Удаляем частично загруженный файл
            try:
                if file_path.exists():
                    file_path.unlink()
            except:
                pass
            return {'success': False, 'error': str(e)}
    
    async def _save_embed_metadata(self, media_info: Dict, article_id: str, source_id: str) -> Dict:
        """
        Сохраняет метаданные для embed видео
        """
        try:
            media_id = str(uuid.uuid4())
            
            # Сохраняем в БД
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO media_files (
                        media_id, article_id, source_id, url, type, 
                        alt_text, status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    media_id, article_id, source_id, media_info['url'],
                    'video_embed', media_info.get('alt_text', ''),
                    'completed', datetime.now(timezone.utc)
                ))
            
            return {'success': True, 'downloaded': False, 'media_id': media_id}
            
        except Exception as e:
            self.logger.error(f"Error saving embed metadata: {e}")
            return {'success': False, 'error': str(e)}
    
    async def _save_media_record(self, media_info: Dict, article_id: str, source_id: str, 
                               media_id: str, file_path: Path, head_info: Dict, 
                               downloaded: bool) -> Dict:
        """
        Сохраняет запись о медиа в БД
        """
        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO media_files (
                        media_id, article_id, source_id, url, type, file_path,
                        file_size, mime_type, alt_text, status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    media_id, article_id, source_id, media_info['url'],
                    media_info.get('type', 'unknown'), str(file_path) if downloaded else None,
                    head_info.get('file_size', 0), head_info.get('mime_type', ''),
                    media_info.get('alt_text', ''), 'completed',
                    datetime.now(timezone.utc)
                ))
            
            return {
                'success': True, 
                'downloaded': downloaded, 
                'media_id': media_id,
                'file_path': str(file_path) if downloaded else None
            }
            
        except Exception as e:
            self.logger.error(f"Error saving media record: {e}")
            return {'success': False, 'error': str(e)}
    
    async def _update_article_media_count(self, article_id: str, media_count: int):
        """
        Обновляет media_count в таблице articles
        """
        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE articles SET media_count = ? WHERE article_id = ?",
                    (media_count, article_id)
                )
            
            self.logger.debug(f"Updated media_count for article {article_id}: {media_count}")
            
        except Exception as e:
            self.logger.error(f"Error updating media_count: {e}")
    
    def _record_domain_failure(self, url: str):
        """
        Записывает ошибку для домена
        """
        try:
            domain = urlparse(url).netloc.lower()
            self.domain_failures[domain] = self.domain_failures.get(domain, 0) + 1
            self.failed_urls.add(url)
        except:
            pass
    
    async def cleanup_old_media(self, days: int = 30) -> Dict:
        """
        Очищает старые медиа-файлы
        """
        self.logger.info(f"Starting media cleanup for files older than {days} days")
        
        try:
            # Находим старые записи в БД
            cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
            
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT media_id, file_path FROM media_files 
                    WHERE created_at < ? AND file_path IS NOT NULL
                """, (cutoff_date,))
                
                old_files = cursor.fetchall()
            
            deleted_count = 0
            freed_space = 0
            
            for media_id, file_path in old_files:
                try:
                    path = Path(file_path)
                    if path.exists():
                        file_size = path.stat().st_size
                        path.unlink()
                        freed_space += file_size
                        deleted_count += 1
                        
                        # Удаляем запись из БД
                        with self.db.get_connection() as conn:
                            cursor = conn.cursor()
                            cursor.execute("DELETE FROM media_files WHERE media_id = ?", (media_id,))
                except Exception as e:
                    self.logger.error(f"Error deleting media file {file_path}: {e}")
            
            self.logger.info(
                f"Media cleanup completed",
                deleted_files=deleted_count,
                freed_space_mb=freed_space / (1024 * 1024)
            )
            
            return {
                'success': True,
                'deleted_files': deleted_count,
                'freed_space_bytes': freed_space
            }
            
        except Exception as e:
            self.logger.error(f"Error during media cleanup: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_media_stats(self) -> Dict:
        """
        Возвращает статистику медиа
        """
        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                
                # Общая статистика
                cursor.execute("""
                    SELECT 
                        COUNT(*) as total,
                        COUNT(CASE WHEN file_path IS NOT NULL THEN 1 END) as downloaded,
                        COUNT(CASE WHEN type = 'image' THEN 1 END) as images,
                        COUNT(CASE WHEN type = 'video' THEN 1 END) as videos,
                        COUNT(CASE WHEN type = 'video_embed' THEN 1 END) as embeds,
                        SUM(CASE WHEN file_size IS NOT NULL THEN file_size ELSE 0 END) as total_size
                    FROM media_files
                """)
                
                stats = cursor.fetchone()
                
                return {
                    'total_media': stats[0],
                    'downloaded_files': stats[1],
                    'images': stats[2],
                    'videos': stats[3],
                    'video_embeds': stats[4],
                    'total_size_bytes': stats[5],
                    'total_size_mb': round(stats[5] / (1024 * 1024), 2) if stats[5] else 0,
                    'failed_domains': len(self.domain_failures),
                    'failed_urls': len(self.failed_urls)
                }
                
        except Exception as e:
            self.logger.error(f"Error getting media stats: {e}")
            return {}


async def test_media_processor():
    """Тестирует медиа-процессор"""
    
    processor = AsyncMediaProcessor()
    
    try:
        # Показываем текущую статистику
        print("\n=== Current Media Statistics ===")
        stats = processor.get_media_stats()
        print(json.dumps(stats, indent=2))
        
        # Тестируем обработку медиа для тестовой статьи
        test_content = """
        # Test Article
        
        Here's an image: ![Test Image](https://example.com/image.jpg)
        
        And another one: ![Another Image](https://httpbin.org/image/png)
        """
        
        test_html = """
        <div>
            <img src="https://httpbin.org/image/jpeg" alt="Test JPEG">
            <video src="https://sample-videos.com/zip/10/mp4/SampleVideo_1280x720_1mb.mp4">
        </div>
        """
        
        print("\n=== Testing Media Processing ===")
        results = await processor.process_article_media(
            article_id="test-article-001",
            content=test_content,
            html=test_html,
            base_url="https://example.com",
            source_id="test-source"
        )
        
        print("\n=== Processing Results ===")
        print(f"Success: {results['success']}")
        print(f"Media processed: {results['media_processed']}")
        print(f"Media downloaded: {results['media_downloaded']}")
        print(f"Media failed: {results['media_failed']}")
        print(f"Duration: {results['duration']:.2f} seconds")
        
        # Показываем обновленную статистику
        print("\n=== Updated Media Statistics ===")
        stats = processor.get_media_stats()
        print(json.dumps(stats, indent=2))
        
    except Exception as e:
        print(f"\n=== Error: {e} ===")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_media_processor())