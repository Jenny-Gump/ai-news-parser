"""
Заглушка для совместимости - основная функциональность в web_scraper.py
"""
from centralized_logging import get_logger
logger = get_logger(__name__)

class RSSParser:
    def __init__(self, db, config):
        self.db = db 
        self.config = config
        logger.warning("RSSParser deprecated - используйте WebScraper для парсинга источников")