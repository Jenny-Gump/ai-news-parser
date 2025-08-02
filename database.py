"""
Модуль для работы с новой структурой базы данных
Поддерживает единую БД ainews.db с правильной структурой
"""
import sqlite3
import os
import hashlib
import time
import json
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from contextlib import contextmanager
from centralized_logging import get_logger, LogContext

logger = get_logger(__name__)


class Database:
    """Класс для управления единой базой данных AI News"""
    
    def __init__(self, db_path: str = "data/ainews.db"):
        self.db_path = db_path
        self._ensure_db_directory()
        self._init_database()
    
    def _ensure_db_directory(self):
        """Создает директорию для БД если её нет"""
        db_dir = os.path.dirname(self.db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir)
    
    @contextmanager
    def get_connection(self):
        """Контекстный менеджер для работы с соединением БД"""
        conn = sqlite3.connect(self.db_path, timeout=30.0)  # 30 секунд timeout
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        # conn.execute("PRAGMA journal_mode = WAL")  # ОТКЛЮЧЕНО - вызывает блокировки
        conn.execute("PRAGMA busy_timeout = 30000")  # 30 секунд timeout для busy состояния
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def _init_database(self):
        """Проверяет структуру базы данных и автоматически применяет миграции"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            # Проверяем наличие таблиц
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name IN ('sources', 'articles', 'media_files')
            """)
            tables = [row['name'] for row in cursor.fetchall()]
            
            if len(tables) != 3:
                logger.info("База данных не инициализирована. Применяем миграции...")
                self._apply_migrations()
                logger.info("Миграции успешно применены.")
    
    def _apply_migrations(self):
        """Применяет миграции из папки migrations/"""
        migrations_dir = os.path.join(os.path.dirname(__file__), 'migrations')
        
        if not os.path.exists(migrations_dir):
            raise RuntimeError(f"Папка с миграциями не найдена: {migrations_dir}")
        
        # Найдем основную миграцию создания схемы
        schema_file = os.path.join(migrations_dir, 'create_new_schema.sql')
        
        if not os.path.exists(schema_file):
            raise RuntimeError(f"Файл создания схемы не найден: {schema_file}")
        
        try:
            with self.get_connection() as conn:
                # Читаем и выполняем основную миграцию
                with open(schema_file, 'r', encoding='utf-8') as f:
                    schema_sql = f.read()
                
                # Выполняем миграцию по частям (разделяем по ;)
                statements = [stmt.strip() for stmt in schema_sql.split(';') if stmt.strip()]
                
                for statement in statements:
                    if statement:
                        conn.execute(statement)
                        
                logger.info(f"Применена основная миграция: {schema_file}")
                
                # Применяем дополнительные миграции в порядке номеров
                migration_files = []
                for filename in os.listdir(migrations_dir):
                    if filename.endswith('.sql') and filename.startswith(('001_', '002_', '003_')):
                        migration_files.append(filename)
                
                migration_files.sort()  # Сортируем по номерам
                
                for migration_file in migration_files:
                    migration_path = os.path.join(migrations_dir, migration_file)
                    try:
                        with open(migration_path, 'r', encoding='utf-8') as f:
                            migration_sql = f.read()
                        
                        # Выполняем миграцию по частям
                        statements = [stmt.strip() for stmt in migration_sql.split(';') if stmt.strip()]
                        
                        for statement in statements:
                            if statement:
                                conn.execute(statement)
                                
                        logger.info(
                            f"Применена миграция: {migration_file}",
                            migration_file=migration_file,
                            statements_executed=len(statements)
                        )
                        
                    except Exception as e:
                        logger.warning(
                            f"Ошибка при применении миграции {migration_file}: {e}",
                            migration_file=migration_file,
                            error=str(e)
                        )
                        # Продолжаем с другими миграциями
                        continue
                        
        except Exception as e:
            logger.error(
                f"Ошибка при применении миграций: {e}",
                exc_info=e,
                migrations_dir=migrations_dir
            )
            raise RuntimeError(f"Не удалось применить миграции: {e}")
    
    @staticmethod
    def generate_article_id(url: str) -> str:
        """Генерирует article_id как SHA256 от URL"""
        return hashlib.sha256(url.encode()).hexdigest()[:16]
    
    @staticmethod
    def generate_media_id(article_id: str, url: str) -> str:
        """Генерирует media_id"""
        return hashlib.sha256(f"{article_id}_{url}".encode()).hexdigest()[:16]
    
    def _get_db_size(self) -> int:
        """Возвращает размер базы данных в байтах"""
        if os.path.exists(self.db_path):
            return os.path.getsize(self.db_path)
        return 0
    
    def _log_db_operation(self, operation: str, table: str, start_time: float, 
                         rows_affected: int = 0, success: bool = True, **kwargs):
        """Log database operation with metrics"""
        duration = time.time() - start_time
        
        logger.log_database_operation(
            operation=operation,
            table=table,
            duration=duration,
            rows_affected=rows_affected,
            success=success,
            **kwargs
        )
        
        # Log performance warning for slow operations
        if duration > 0.5:  # 500ms threshold
            logger.log_performance_warning(
                f'db_{operation}_{table}',
                duration,
                threshold=0.5
            )
    
    # === Методы для работы с источниками ===
    
    def get_sources(self, active_only: bool = True) -> List[Dict]:
        """Получает список источников"""
        start_time = time.time()
        
        with self.get_connection() as conn:
            query = "SELECT * FROM sources"
            if active_only:
                query += " WHERE last_status = 'active' OR last_status IS NULL"
            query += " ORDER BY name"
            
            cursor = conn.cursor()
            cursor.execute(query)
            results = [dict(row) for row in cursor.fetchall()]
            
        self._log_db_operation(
            operation='select',
            table='sources',
            start_time=start_time,
            rows_affected=len(results),
            active_only=active_only
        )
        
        return results
    
    def update_source_status(self, source_id: str, status: str, error: Optional[str] = None):
        """Обновляет статус источника"""
        start_time = time.time()
        
        try:
            with self.get_connection() as conn:
                cursor = conn.execute("""
                    UPDATE sources 
                    SET last_status = ?, last_error = ?, last_parsed = CURRENT_TIMESTAMP
                    WHERE source_id = ?
                """, (status, error, source_id))
                
                rows_affected = cursor.rowcount
                
            self._log_db_operation(
                operation='update',
                table='sources',
                start_time=start_time,
                rows_affected=rows_affected,
                source_id=source_id,
                status=status,
                has_error=bool(error)
            )
            
            logger.debug(
                f"Updated source {source_id} status to {status}",
                source_id=source_id,
                status=status,
                error=error
            )
        except Exception as e:
            self._log_db_operation(
                operation='update',
                table='sources',
                start_time=start_time,
                success=False,
                source_id=source_id,
                error=str(e)
            )
            
            logger.error(
                f"Failed to update source status for {source_id}: {e}",
                exc_info=e,
                source_id=source_id,
                status=status
            )
            raise
    
    def update_source_stats(self, source_id: str, success: bool = True):
        """Обновляет статистику источника"""
        start_time = time.time()
        
        with self.get_connection() as conn:
            if success:
                cursor = conn.execute("""
                    UPDATE sources 
                    SET total_articles = total_articles + 1,
                        success_rate = CAST((success_rate * total_articles + 1) AS REAL) / (total_articles + 1),
                        last_parsed = CURRENT_TIMESTAMP
                    WHERE source_id = ?
                """, (source_id,))
            else:
                cursor = conn.execute("""
                    UPDATE sources 
                    SET success_rate = CAST(success_rate * total_articles AS REAL) / (total_articles + 1),
                        last_parsed = CURRENT_TIMESTAMP
                    WHERE source_id = ?
                """, (source_id,))
            
            rows_affected = cursor.rowcount
            
        self._log_db_operation(
            operation='update_stats',
            table='sources',
            start_time=start_time,
            rows_affected=rows_affected,
            source_id=source_id,
            success=success
        )

    def get_source_stats(self, source_id: str) -> Optional[Dict]:
        """Получает статистику источника"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT success_rate, total_articles, last_status
                FROM sources
                WHERE source_id = ?
            """, (source_id,))
            
            result = cursor.fetchone()
            if result:
                return {
                    'success_rate': result[0] or 0,
                    'total_articles': result[1] or 0,
                    'last_status': result[2]
                }
            return None
    
    # === Методы для работы со статьями ===
    
    def article_exists(self, url: str) -> bool:
        """Проверяет, существует ли статья с данным URL"""
        start_time = time.time()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT 1 FROM articles WHERE url = ? LIMIT 1', (url,))
            exists = cursor.fetchone() is not None
            
        duration = time.time() - start_time
        if duration > 0.1:  # Log slow lookups
            logger.log_performance_warning(
                'article_exists_check',
                duration,
                threshold=0.1
            )
            
        return exists
    
    def insert_article(self, article: Dict) -> Optional[str]:
        """Вставляет новую статью в БД, возвращает article_id или None при ошибке"""
        start_time = time.time()
        
        required_fields = ['url', 'title', 'source_id']
        if not all(field in article for field in required_fields):
            error_msg = f"Отсутствуют обязательные поля: {required_fields}"
            logger.error(
                error_msg,
                provided_fields=list(article.keys()),
                missing_fields=[f for f in required_fields if f not in article]
            )
            return None
        
        # Генерируем article_id
        article_id = article.get('article_id') or self.generate_article_id(article['url'])
        
        # Проверяем дедупликацию
        if self.article_exists(article['url']):
            logger.debug(
                f"Статья уже существует: {article['url']}",
                url=article['url'],
                source_id=article['source_id'],
                duplicate=True
            )
            return None
        
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO articles (
                        article_id, source_id, url, title, description,
                        published_date, content_status, discovered_via, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, CURRENT_TIMESTAMP)
                """, (
                    article_id,
                    article['source_id'],
                    article['url'],
                    article['title'],
                    article.get('description'),
                    article.get('published_date'),
                    article.get('discovered_via', 'crawl')  # По умолчанию crawl для обратной совместимости
                ))
                
                # НЕ обновляем статистику здесь - создает блокировку!
                # self.update_source_stats(article['source_id'], success=True)
                
                self._log_db_operation(
                    operation='insert',
                    table='articles',
                    start_time=start_time,
                    rows_affected=1,
                    article_id=article_id,
                    source_id=article['source_id']
                )
                
                logger.debug(
                    f"Article inserted successfully",
                    article_id=article_id,
                    url=article['url'],
                    title=article['title'][:100]
                )
                
                return article_id
                
        except sqlite3.IntegrityError as e:
            self._log_db_operation(
                operation='insert',
                table='articles',
                start_time=start_time,
                success=False,
                error_type='IntegrityError',
                url=article['url']
            )
            
            error_msg = f"Ошибка целостности при вставке статьи: {e}"
            logger.warning(
                error_msg,
                error_type='IntegrityError',
                url=article['url'],
                article_id=article_id
            )
            # НЕ вызываем update_source_status здесь - это создает блокировку!
            return None
        except Exception as e:
            self._log_db_operation(
                operation='insert',
                table='articles',
                start_time=start_time,
                success=False,
                error=str(e)
            )
            
            error_msg = f"Ошибка при вставке статьи: {e}"
            logger.error(
                error_msg,
                exc_info=e,
                url=article['url'],
                article_id=article_id
            )
            # НЕ вызываем update_source_status здесь - это создает блокировку!
            return None
    
    def get_articles(self, limit: int = 100, offset: int = 0, 
                    source_id: Optional[str] = None,
                    status: Optional[str] = None) -> List[Dict]:
        """Получает список статей с фильтрацией"""
        start_time = time.time()
        
        with self.get_connection() as conn:
            query = "SELECT * FROM articles WHERE 1=1"
            params = []
            
            if source_id:
                query += " AND source_id = ?"
                params.append(source_id)
            
            if status:
                query += " AND content_status = ?"
                params.append(status)
            
            query += " ORDER BY published_date DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])
            
            cursor = conn.cursor()
            cursor.execute(query, params)
            results = [dict(row) for row in cursor.fetchall()]
            
        self._log_db_operation(
            operation='select',
            table='articles',
            start_time=start_time,
            rows_affected=len(results),
            filters={'source_id': source_id, 'status': status, 'limit': limit, 'offset': offset}
        )
        
        return results
    
    
    def get_article(self, article_id: str) -> Optional[Dict]:
        """Получает статью по ID"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM articles WHERE article_id = ?", (article_id,))
            row = cursor.fetchone()
            return dict(row) if row else None
    
    def update_article(self, article_id: str, data: Dict):
        """Обновляет поля статьи"""
        if not data:
            return
            
        start_time = time.time()
        
        # Построение динамического запроса
        fields = []
        values = []
        for key, value in data.items():
            if key not in ['article_id', 'created_at']:  # Защита от изменения ключевых полей
                fields.append(f"{key} = ?")
                values.append(value)
                
        if not fields:
            return
            
        values.append(article_id)
        query = f"UPDATE articles SET {', '.join(fields)} WHERE article_id = ?"
        
        with self.get_connection() as conn:
            conn.execute(query, values)
    
    def add_media(self, media_data: Dict) -> Optional[str]:
        """Добавляет медиафайл (алиас для insert_media)"""
        # Приводим к формату, ожидаемому insert_media
        media = {
            'article_id': media_data.get('article_id'),
            'source_id': self._get_source_id_for_article(media_data.get('article_id')),
            'url': media_data.get('url'),
            'file_path': media_data.get('local_path'),
            'file_size': media_data.get('size', 0),
            'type': media_data.get('media_type', 'image'),
            'status': 'downloaded'
        }
        return self.insert_media(media)
    
    def _get_source_id_for_article(self, article_id: str) -> Optional[str]:
        """Получает source_id для статьи"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT source_id FROM articles WHERE article_id = ?", (article_id,))
            row = cursor.fetchone()
            return row['source_id'] if row else None
    
    def update_article_content(self, article_id: str, content: str, status: str = 'completed'):
        """Обновляет контент статьи"""
        start_time = time.time()
        
        with self.get_connection() as conn:
            cursor = conn.execute("""
                UPDATE articles 
                SET content = ?, content_status = ?, parsed_at = CURRENT_TIMESTAMP
                WHERE article_id = ?
            """, (content, status, article_id))
            
            rows_affected = cursor.rowcount
            
        self._log_db_operation(
            operation='update_content',
            table='articles',
            start_time=start_time,
            rows_affected=rows_affected,
            article_id=article_id,
            content_length=len(content),
            status=status
        )
        
        logger.debug(
            f"Updated article content",
            article_id=article_id,
            content_length=len(content),
            status=status
        )
    
    def update_article_status(self, article_id: str, status: str, error: Optional[str] = None):
        """
        Обновляет статус статьи
        
        Args:
            article_id: ID статьи
            status: Новый статус ('pending', 'parsing', 'completed', 'failed')
            error: Сообщение об ошибке для статуса 'failed'
        """
        start_time = time.time()
        
        with self.get_connection() as conn:
            if status == 'failed' and error:
                cursor = conn.execute("""
                    UPDATE articles 
                    SET content_status = ?, content_error = ?
                    WHERE article_id = ?
                """, (status, error, article_id))
            else:
                cursor = conn.execute("""
                    UPDATE articles 
                    SET content_status = ?
                    WHERE article_id = ?
                """, (status, article_id))
            
            rows_affected = cursor.rowcount
            
        self._log_db_operation(
            operation='update_article_status',
            table='articles',
            start_time=start_time,
            rows_affected=rows_affected,
            article_id=article_id,
            status=status
        )
    
    
    # === Методы для работы с медиафайлами ===
    
    def insert_media(self, media: Dict) -> Optional[str]:
        """Вставляет информацию о медиафайле"""
        start_time = time.time()
        
        required_fields = ['article_id', 'source_id', 'url']
        if not all(field in media for field in required_fields):
            logger.warning(
                "Отсутствуют обязательные поля для media",
                provided_fields=list(media.keys()),
                missing_fields=[f for f in required_fields if f not in media]
            )
            return None
        
        # Проверяем размер файла
        file_size = media.get('file_size', 0)
        if file_size > 2097152:  # 2MB
            logger.warning(
                f"Файл слишком большой: {file_size/1024/1024:.1f}MB",
                file_size=file_size,
                max_size=2097152,
                media_url=media['url']
            )
            return None
        
        media_id = self.generate_media_id(media['article_id'], media['url'])
        
        with self.get_connection() as conn:
            try:
                conn.execute("""
                    INSERT INTO media_files (
                        media_id, article_id, source_id, url, file_path,
                        file_size, type, mime_type, width, height, alt_text,
                        status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """, (
                    media_id,
                    media['article_id'],
                    media['source_id'],
                    media['url'],
                    media.get('file_path'),
                    file_size,
                    media.get('type', 'image'),
                    media.get('mime_type'),
                    media.get('width'),
                    media.get('height'),
                    media.get('alt_text'),
                    media.get('status', 'pending')
                ))
                
                # Обновляем счетчик медиа в статье
                conn.execute("""
                    UPDATE articles 
                    SET media_count = media_count + 1
                    WHERE article_id = ?
                """, (media['article_id'],))
                
                return media_id
                
            except sqlite3.IntegrityError:
                return None
    
    def get_pending_media(self, limit: int = 10) -> List[Dict]:
        """Получает медиафайлы для загрузки"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM media_files 
                WHERE status = 'pending'
                ORDER BY created_at DESC
                LIMIT ?
            """, (limit,))
            return [dict(row) for row in cursor.fetchall()]
    
    def update_media_status(self, media_id: str, status: str, 
                           file_path: Optional[str] = None,
                           error: Optional[str] = None):
        """Обновляет статус медиафайла"""
        try:
            with self.get_connection() as conn:
                if file_path:
                    conn.execute("""
                        UPDATE media_files 
                        SET status = ?, file_path = ?, error = ?
                        WHERE media_id = ?
                    """, (status, file_path, error, media_id))
                else:
                    conn.execute("""
                        UPDATE media_files 
                        SET status = ?, error = ?
                        WHERE media_id = ?
                    """, (status, error, media_id))
                logger.debug(f"Updated media {media_id} status to {status}")
        except Exception as e:
            logger.error(f"Failed to update media status for {media_id}: {e}")
            raise
    
    # === Статистика ===
    
    def get_stats(self) -> Dict:
        """Получает общую статистику БД"""
        start_time = time.time()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Общее количество
            stats = {}
            cursor.execute("SELECT COUNT(*) FROM sources")
            stats['total_sources'] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM articles")
            stats['total_articles'] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM media_files")
            stats['total_media'] = cursor.fetchone()[0]
            
            # Статистика по статусам
            cursor.execute("""
                SELECT content_status, COUNT(*) as count 
                FROM articles 
                GROUP BY content_status
            """)
            stats['articles_by_status'] = {row['content_status']: row['count'] 
                                          for row in cursor.fetchall()}
            
            cursor.execute("""
                SELECT status, COUNT(*) as count 
                FROM media_files 
                GROUP BY status
            """)
            stats['media_by_status'] = {row['status']: row['count'] 
                                       for row in cursor.fetchall()}
            
            # Топ источников
            cursor.execute("""
                SELECT s.name, s.total_articles, s.success_rate
                FROM sources s
                WHERE s.total_articles > 0
                ORDER BY s.total_articles DESC
                LIMIT 10
            """)
            stats['top_sources'] = [dict(row) for row in cursor.fetchall()]
            
            # Добавляем размер БД
            stats['db_size'] = self._get_db_size()
            
        duration = time.time() - start_time
        logger.info(
            "Database statistics collected",
            total_articles=stats['total_articles'],
            total_sources=stats['total_sources'],
            total_media=stats['total_media'],
            db_size_mb=stats['db_size'] / 1024 / 1024,
            duration=duration
        )
        
        return stats
    
    def delete_old_articles(self, days: int = 30) -> int:
        """Удаляет старые статьи и возвращает количество удаленных"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            # Сначала получаем количество для удаления
            cursor.execute("""
                SELECT COUNT(*) FROM articles 
                WHERE created_at < datetime('now', '-' || ? || ' days')
            """, (days,))
            count = cursor.fetchone()[0]
            
            # Удаляем
            conn.execute("""
                DELETE FROM articles 
                WHERE created_at < datetime('now', '-' || ? || ' days')
            """, (days,))
            
            # Очистка через VACUUM происходит вне транзакции
            conn.commit()
            
        return count
    
    def vacuum(self):
        """Оптимизирует базу данных"""
        # VACUUM вне транзакции
        conn = sqlite3.connect(self.db_path)
        conn.execute("VACUUM")
        conn.close()
    
    # === Новые методы для однофазного парсера ===
    
    def get_recent_titles(self, hours: int = 48, exclude_source: Optional[str] = None) -> List[Dict]:
        """Получает заголовки статей за последние N часов"""
        with self.get_connection() as conn:
            query = """
                SELECT article_id, title, url, source_id, published_date
                FROM articles
                WHERE created_at >= datetime('now', '-' || ? || ' hours')
            """
            params = [hours]
            
            if exclude_source:
                query += " AND source_id != ?"
                params.append(exclude_source)
                
            query += " ORDER BY created_at DESC"
            
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]
    
    def save_content_fingerprint(self, article_id: str, fingerprint: str):
        """Сохраняет отпечаток контента для дедупликации"""
        with self.get_connection() as conn:
            # Добавляем поле fingerprint если его нет
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(articles)")
            columns = [row[1] for row in cursor.fetchall()]
            
            if 'content_fingerprint' not in columns:
                conn.execute("ALTER TABLE articles ADD COLUMN content_fingerprint TEXT")
                
            conn.execute("""
                UPDATE articles 
                SET content_fingerprint = ?
                WHERE article_id = ?
            """, (fingerprint, article_id))
    
    def get_content_fingerprints(self, limit: int = 1000) -> List[Dict]:
        """Получает отпечатки контента для сравнения"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Проверяем наличие колонки
            cursor.execute("PRAGMA table_info(articles)")
            columns = [row[1] for row in cursor.fetchall()]
            
            if 'content_fingerprint' not in columns:
                return []
                
            cursor.execute("""
                SELECT article_id, source_id, title, content_fingerprint
                FROM articles
                WHERE content_fingerprint IS NOT NULL
                ORDER BY created_at DESC
                LIMIT ?
            """, (limit,))
            
            return [dict(row) for row in cursor.fetchall()]
    
    def get_source_info(self, source_id: str) -> Optional[Dict]:
        """Получает информацию об источнике"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM sources WHERE source_id = ?
            """, (source_id,))
            
            row = cursor.fetchone()
            if row:
                return dict(row)
            return None
    
    def get_pending_articles_count(self) -> int:
        """Подсчитывает количество статей со статусом 'pending'"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*) as count FROM articles WHERE content_status = 'pending'
            """)
            
            row = cursor.fetchone()
            return row['count'] if row else 0
    
    def get_pending_articles(self, limit: int = 10, source_id: Optional[str] = None) -> List[Dict]:
        """
        Получает статьи со статусом 'pending' для парсинга контента
        
        Args:
            limit: Максимальное количество статей
            source_id: Фильтр по источнику (опционально)
            
        Returns:
            Список статей со статусом 'pending'
        """
        start_time = time.time()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            query = """
                SELECT article_id, source_id, url, title, description, 
                       published_date, retry_count, created_at
                FROM articles 
                WHERE content_status = 'pending'
            """
            
            params = []
            
            if source_id:
                query += " AND source_id = ?"
                params.append(source_id)
            
            # Сортируем по retry_count (меньше попыток - выше приоритет)
            # и по дате создания (новые статьи приоритетнее)
            query += " ORDER BY retry_count ASC, created_at DESC LIMIT ?"
            params.append(limit)
            
            cursor.execute(query, params)
            
            articles = []
            for row in cursor.fetchall():
                articles.append(dict(row))
            
            self._log_db_operation(
                operation='get_pending_articles',
                table='articles',
                start_time=start_time,
                rows_affected=len(articles),
                limit=limit,
                source_id=source_id
            )
            
            return articles
    
    def update_source_last_parsed(self, source_id: str, timestamp: Optional[datetime] = None):
        """Обновляет время последнего парсинга источника"""
        if timestamp is None:
            timestamp = datetime.now()
            
        with self.get_connection() as conn:
            conn.execute("""
                UPDATE sources 
                SET last_parsed = ?
                WHERE source_id = ?
            """, (timestamp, source_id))
    
    def count_recent_articles(self, source_id: str, hours: int = 1) -> int:
        """Подсчитывает количество статей от источника за последние N часов"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*) 
                FROM articles
                WHERE source_id = ?
                AND created_at >= datetime('now', '-' || ? || ' hours')
            """, (source_id, hours))
            
            return cursor.fetchone()[0]
    
    def log_circuit_breaker_event(self, source_id: str, event_type: str, details: Dict):
        """
        Логирует события circuit breaker в monitoring.db
        
        Args:
            source_id: ID источника
            event_type: Тип события (opened, closed, half_open)
            details: Детали события
        """
        try:
            monitoring_db_path = "data/monitoring.db"
            with sqlite3.connect(monitoring_db_path, timeout=30.0) as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS circuit_breaker_events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        source_id TEXT NOT NULL,
                        event_type TEXT NOT NULL,
                        failure_count INTEGER,
                        recovery_time TEXT,
                        details TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                conn.execute("""
                    INSERT INTO circuit_breaker_events 
                    (source_id, event_type, failure_count, recovery_time, details)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    source_id,
                    event_type,
                    details.get('failure_count', 0),
                    details.get('recovery_time'),
                    json.dumps(details)
                ))
                
                # Также обновляем статус источника
                conn.execute("""
                    UPDATE sources 
                    SET is_active = ?, 
                        error_count = CASE 
                            WHEN ? = 'opened' THEN error_count + 1 
                            ELSE error_count 
                        END,
                        last_error = CASE 
                            WHEN ? = 'opened' THEN ? 
                            ELSE last_error 
                        END
                    WHERE source_id = ?
                """, (
                    event_type != 'opened',  # is_active = False если opened
                    event_type,
                    event_type,
                    f"Circuit breaker {event_type}: {details.get('error', 'Multiple failures')}",
                    source_id
                ))
                
        except Exception as e:
            logger.error(f"Failed to log circuit breaker event: {e}", exc_info=e)
    
    # === Методы для двухфазной архитектуры ===
    
    def update_article_batch(self, updates: List[Tuple[str, Dict]]):
        """
        Batch обновление статей для производительности
        
        Args:
            updates: List of tuples (article_id, update_data)
        """
        if not updates:
            return
            
        start_time = time.time()
        
        try:
            with self.get_connection() as conn:
                for article_id, data in updates:
                    if not data:
                        continue
                        
                    # Построение динамического запроса
                    fields = []
                    values = []
                    for key, value in data.items():
                        if key not in ['article_id', 'created_at']:  # Защита от изменения ключевых полей
                            fields.append(f"{key} = ?")
                            values.append(value)
                            
                    if fields:
                        values.append(article_id)
                        query = f"UPDATE articles SET {', '.join(fields)} WHERE article_id = ?"
                        conn.execute(query, values)
                
                rows_affected = len([u for u in updates if u[1]])  # Count non-empty updates
                
            self._log_db_operation(
                operation='batch_update',
                table='articles',
                start_time=start_time,
                rows_affected=rows_affected,
                batch_size=len(updates)
            )
            
            logger.info(
                f"Batch updated {rows_affected} articles",
                batch_size=len(updates),
                rows_affected=rows_affected
            )
            
        except Exception as e:
            self._log_db_operation(
                operation='batch_update',
                table='articles',
                start_time=start_time,
                success=False,
                error=str(e)
            )
            
            logger.error(
                f"Failed batch update: {e}",
                exc_info=e,
                batch_size=len(updates)
            )
            raise
    
    def get_parsing_statistics(self) -> Dict:
        """
        Получает статистику по фазам парсинга
        
        Returns:
            Dictionary с детальной статистикой парсинга
        """
        start_time = time.time()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            stats = {}
            
            # Общая статистика по статусам
            cursor.execute("""
                SELECT content_status, COUNT(*) as count 
                FROM articles 
                GROUP BY content_status
            """)
            status_counts = {row['content_status']: row['count'] for row in cursor.fetchall()}
            
            stats['articles_by_status'] = status_counts
            stats['total_articles'] = sum(status_counts.values())
            stats['pending_articles'] = status_counts.get('pending', 0)
            stats['completed_articles'] = status_counts.get('completed', 0)
            stats['failed_articles'] = status_counts.get('failed', 0)
            stats['parsing_articles'] = status_counts.get('parsing', 0)
            
            # Статистика по источникам
            cursor.execute("""
                SELECT source_id, content_status, COUNT(*) as count
                FROM articles
                GROUP BY source_id, content_status
                ORDER BY source_id, content_status
            """)
            
            source_stats = {}
            for row in cursor.fetchall():
                source_id = row['source_id']
                status = row['content_status']
                count = row['count']
                
                if source_id not in source_stats:
                    source_stats[source_id] = {}
                source_stats[source_id][status] = count
            
            stats['source_breakdown'] = source_stats
            
            # Статистика производительности
            cursor.execute("""
                SELECT 
                    AVG(CASE WHEN parsed_at IS NOT NULL AND created_at IS NOT NULL 
                        THEN (julianday(parsed_at) - julianday(created_at)) * 24 * 60 
                        ELSE NULL END) as avg_parsing_minutes,
                    COUNT(CASE WHEN content_status = 'completed' THEN 1 END) as completed_today,
                    COUNT(CASE WHEN content_status = 'failed' THEN 1 END) as failed_today
                FROM articles
                WHERE created_at >= date('now', '-1 day')
            """)
            
            perf_row = cursor.fetchone()
            if perf_row:
                stats['avg_parsing_time_minutes'] = round(perf_row[0] or 0, 2)
                stats['completed_today'] = perf_row[1]
                stats['failed_today'] = perf_row[2]
            
            # Расчёт rates
            total_processed = stats['completed_articles'] + stats['failed_articles']
            if total_processed > 0:
                stats['completion_rate'] = round((stats['completed_articles'] / total_processed) * 100, 1)
                stats['failure_rate'] = round((stats['failed_articles'] / total_processed) * 100, 1)
            else:
                stats['completion_rate'] = 0
                stats['failure_rate'] = 0
            
            # Последние статьи по статусам
            cursor.execute("""
                SELECT article_id, title, url, content_status, created_at, parsed_at
                FROM articles
                WHERE content_status IN ('pending', 'parsing', 'failed')
                ORDER BY created_at DESC
                LIMIT 10
            """)
            
            recent_problematic = [dict(row) for row in cursor.fetchall()]
            stats['recent_problematic'] = recent_problematic
            
        duration = time.time() - start_time
        logger.info(
            "Parsing statistics collected",
            total_articles=stats['total_articles'],
            pending=stats['pending_articles'],
            completed=stats['completed_articles'],
            failed=stats['failed_articles'],
            completion_rate=stats['completion_rate'],
            duration=duration
        )
        
        return stats
    
    def get_articles_for_retry(self, limit: int = 10, max_retry_count: int = 3) -> List[Dict]:
        """
        Получает статьи со статусом 'failed', которые можно повторить
        
        Args:
            limit: Максимальное количество статей
            max_retry_count: Максимальное количество попыток
            
        Returns:
            List of articles for retry
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Добавляем поле retry_count если его нет
            cursor.execute("PRAGMA table_info(articles)")
            columns = [row[1] for row in cursor.fetchall()]
            
            if 'retry_count' not in columns:
                conn.execute("ALTER TABLE articles ADD COLUMN retry_count INTEGER DEFAULT 0")
            
            cursor.execute("""
                SELECT * FROM articles 
                WHERE content_status = 'failed' 
                AND (retry_count IS NULL OR retry_count < ?)
                ORDER BY created_at DESC
                LIMIT ?
            """, (max_retry_count, limit))
            
            return [dict(row) for row in cursor.fetchall()]
    
    def increment_article_retry_count(self, article_id: str):
        """
        Увеличивает счётчик попыток для статьи
        
        Args:
            article_id: ID статьи
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                # Добавляем поле если его нет
                cursor.execute("PRAGMA table_info(articles)")
                columns = [row[1] for row in cursor.fetchall()]
                
                if 'retry_count' not in columns:
                    conn.execute("ALTER TABLE articles ADD COLUMN retry_count INTEGER DEFAULT 0")
                
                conn.execute("""
                    UPDATE articles 
                    SET retry_count = COALESCE(retry_count, 0) + 1
                    WHERE article_id = ?
                """, (article_id,))
                
                logger.debug(
                    f"Incremented retry count for article {article_id}",
                    article_id=article_id
                )
                
        except Exception as e:
            logger.error(
                f"Failed to increment retry count for {article_id}: {e}",
                exc_info=e,
                article_id=article_id
            )
    
    def reset_stuck_parsing_articles(self, hours: int = 1) -> int:
        """
        Сбрасывает статьи, застрявшие в статусе 'parsing'
        
        Args:
            hours: Количество часов после которых статья считается застрявшей
            
        Returns:
            Количество сброшенных статей
        """
        start_time = time.time()
        
        try:
            with self.get_connection() as conn:
                cursor = conn.execute("""
                    UPDATE articles 
                    SET content_status = 'pending', 
                        content_error = 'Reset from stuck parsing state'
                    WHERE content_status = 'parsing' 
                    AND parsed_at < datetime('now', '-' || ? || ' hours')
                """, (hours,))
                
                reset_count = cursor.rowcount
                
            self._log_db_operation(
                operation='reset_stuck_articles',
                table='articles',
                start_time=start_time,
                rows_affected=reset_count,
                hours_threshold=hours
            )
            
            if reset_count > 0:
                logger.info(
                    f"Reset {reset_count} stuck articles from parsing to pending",
                    reset_count=reset_count,
                    hours_threshold=hours
                )
            
            return reset_count
            
        except Exception as e:
            self._log_db_operation(
                operation='reset_stuck_articles',
                table='articles',
                start_time=start_time,
                success=False,
                error=str(e)
            )
            
            logger.error(
                f"Failed to reset stuck articles: {e}",
                exc_info=e,
                hours_threshold=hours
            )
            raise
    
    def cleanup_old_failed_articles(self, days: int = 7) -> int:
        """
        Удаляет старые неудачные статьи
        
        Args:
            days: Возраст статей в днях
            
        Returns:
            Количество удалённых статей
        """
        start_time = time.time()
        
        try:
            with self.get_connection() as conn:
                cursor = conn.execute("""
                    DELETE FROM articles 
                    WHERE content_status = 'failed' 
                    AND created_at < datetime('now', '-' || ? || ' days')
                """, (days,))
                
                deleted_count = cursor.rowcount
                
            self._log_db_operation(
                operation='cleanup_failed_articles',
                table='articles',
                start_time=start_time,
                rows_affected=deleted_count,
                days_threshold=days
            )
            
            if deleted_count > 0:
                logger.info(
                    f"Cleaned up {deleted_count} old failed articles",
                    deleted_count=deleted_count,
                    days_threshold=days
                )
            
            return deleted_count
            
        except Exception as e:
            self._log_db_operation(
                operation='cleanup_failed_articles',
                table='articles',
                start_time=start_time,
                success=False,
                error=str(e)
            )
            
            logger.error(
                f"Failed to cleanup old failed articles: {e}",
                exc_info=e,
                days_threshold=days
            )
            raise
    
    def verify_schema(self) -> Dict[str, List[str]]:
        """
        Проверяет схему БД на наличие всех необходимых колонок
        
        Returns:
            Dict с результатами проверки: {'missing': [...], 'ok': [...]}
        """
        required_columns = {
            'articles': [
                'article_id', 'source_id', 'url', 'title', 
                'description', 'published_date', 'content', 
                'content_status', 'content_error', 'parsed_at',
                'media_count', 'created_at'
            ],
            'sources': [
                'source_id', 'name', 'url', 'type', 'has_rss',
                'last_status', 'last_error', 'success_rate', 
                'last_parsed', 'total_articles', 'selectors',
                'category', 'validation_status', 
                'circuit_breaker_failures', 'circuit_breaker_reset_time'
            ],
            'media_files': [
                'id', 'article_id', 'url', 'type', 'file_path',
                'created_at', 'media_id', 'source_id', 
                'file_size', 'mime_type', 'width', 'height',
                'alt_text', 'status', 'error'
            ]
        }
        
        results = {'missing': [], 'ok': []}
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            for table_name, required_cols in required_columns.items():
                # Получить текущие колонки таблицы
                cursor.execute(f"PRAGMA table_info({table_name})")
                existing_cols = {row['name'] for row in cursor.fetchall()}
                
                # Проверить наличие всех требуемых колонок
                for col in required_cols:
                    if col in existing_cols:
                        results['ok'].append(f"{table_name}.{col}")
                    else:
                        results['missing'].append(f"{table_name}.{col}")
                        logger.warning(
                            f"Missing column in database schema",
                            table=table_name,
                            column=col
                        )
        
        if results['missing']:
            logger.error(
                f"Database schema verification failed",
                missing_columns=len(results['missing']),
                missing_details=results['missing']
            )
        else:
            logger.info(
                "Database schema verification passed",
                total_columns=len(results['ok'])
            )
        
        return results