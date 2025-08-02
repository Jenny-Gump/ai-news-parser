import json
import sqlite3
from database import Database
from centralized_logging import get_logger
logger = get_logger(__name__)

db = Database()
with open('sources.json', 'r') as f:
    sources_data = json.load(f)
    sources = sources_data['sources'] if 'sources' in sources_data else sources_data

logger.info(f"Синхронизация {len(sources)} источников с БД")

# Сначала очищаем связанные таблицы
with db.get_connection() as conn:
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("DELETE FROM media_files")  
    conn.execute("DELETE FROM articles")
    conn.execute("DELETE FROM sources")
    conn.execute("PRAGMA foreign_keys = ON")
    logger.info("Очистили все таблицы")

# Добавляем источники из sources.json
added_count = 0
with db.get_connection() as conn:
    for source in sources:
        try:
            conn.execute("""
                INSERT INTO sources (
                    source_id, name, url, selectors, 
                    total_articles, success_rate, last_status
                ) VALUES (?, ?, ?, ?, 0, 0.0, 'active')
            """, (
                source['id'],
                source['name'],
                source['url'],
                json.dumps(source.get('selectors', {}))  # Use empty dict if no selectors
            ))
            added_count += 1
        except sqlite3.IntegrityError as e:
            logger.warning(f"Источник {source['id']} уже существует: {e}")
        except Exception as e:
            logger.error(f"Ошибка при добавлении источника {source['id']}: {e}")

logger.info(f"Синхронизация завершена. Добавлено источников: {added_count}/{len(sources)}")