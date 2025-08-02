import json
import os
from typing import List, Dict
from centralized_logging import get_logger
logger = get_logger(__name__)

class UnifiedConfig:
    def __init__(self):
        # Загружаем RSS источники из полной конфигурации
        rss_path = 'sources.json'  # Ссылка на ../rss_sources.json
        if os.path.exists(rss_path):
            with open(rss_path, 'r', encoding='utf-8') as f:
                rss_data = json.load(f)
                # Обрабатываем полную структуру источников
                self.rss_sources = []
                sources = rss_data.get('sources', [])
                for source_data in sources:
                    if source_data.get('type') == 'rss':
                        rss_source = {
                            'id': source_data['id'],
                            'source_id': source_data['id'],  # Add source_id field that database expects
                            'name': source_data['name'],
                            'url': source_data['rss_url'],
                            'type': 'rss',
                            'enabled': True,
                            'category': 'ai' if source_data.get('ai_related', False) else 'technology',
                            'source_type': 'СМИ',
                            'last_status': 'active'  # Add default status
                        }
                        self.rss_sources.append(rss_source)
                logger.info(f"Loaded {len(self.rss_sources)} RSS sources from full configuration")
        else:
            logger.warning(f"RSS sources file not found: {rss_path}")
            self.rss_sources = []
            
        # Загружаем scraping источники из sources.json
        self.scraping_sources = []
        # Используем уже загруженные sources для scraping
        for source_data in sources:
            # Все источники без поля type считаются scraping источниками
            if not source_data.get('type') or source_data.get('type') == 'scraping':
                scraping_source = {
                    'id': source_data['id'],
                    'source_id': source_data['id'],  # Add source_id field that database expects
                    'name': source_data['name'],
                    'type': 'scraping',
                    'web_url': source_data.get('url', ''),
                    'enabled': True,
                    'url': source_data.get('url', ''),
                    'category': 'ai',
                    'last_status': 'active'  # Add default status
                }
                self.scraping_sources.append(scraping_source)
        logger.info(f"Loaded {len(self.scraping_sources)} scraping sources from sources.json")
    
    def get_rss_sources(self) -> List[Dict]:
        """Возвращает активные RSS источники"""
        return [s for s in self.rss_sources if s.get('enabled', True)]
        
    def get_scraping_sources(self, limit: int = None) -> List[Dict]:
        """Возвращает активные scraping источники"""
        enabled_sources = [s for s in self.scraping_sources if s.get('enabled', True)]
        if limit:
            return enabled_sources[:limit]
        return enabled_sources
    
    def get_all_sources(self) -> Dict[str, List[Dict]]:
        """Возвращает все источники, разделенные по типам"""
        return {
            'rss': self.get_rss_sources(),
            'scraping': self.get_scraping_sources()  # Без лимита
        }
    
    def get_source_by_id(self, source_id: str) -> Dict:
        """Находит источник по ID среди всех типов"""
        # Ищем среди RSS
        for source in self.rss_sources:
            if source['id'] == source_id:
                return source
        
        # Ищем среди scraping
        for source in self.scraping_sources:
            if source['id'] == source_id:
                return source
                
        return None
    
    def get_sources_count(self) -> Dict[str, int]:
        """Возвращает количество источников по типам"""
        return {
            'rss_total': len(self.rss_sources),
            'rss_enabled': len(self.get_rss_sources()),
            'scraping_total': len(self.scraping_sources),
            'scraping_enabled': len(self.get_scraping_sources(limit=1000)),  # Без лимита
            'total': len(self.rss_sources) + len(self.scraping_sources)
        }