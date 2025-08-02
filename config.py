"""
Модуль для работы с конфигурацией источников RSS
"""
import json
import os
from typing import List, Dict, Optional


class Config:
    """Класс для управления конфигурацией RSS источников"""
    
    def __init__(self, config_file: str = "sources.json"):
        self.config_file = config_file
        self.sources = self._load_sources()
    
    def _load_sources(self) -> List[Dict]:
        """Загружает источники из JSON файла"""
        if not os.path.exists(self.config_file):
            raise FileNotFoundError(f"Файл конфигурации {self.config_file} не найден")
        
        with open(self.config_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('sources', [])
    
    def get_all_sources(self) -> List[Dict]:
        """Возвращает все источники"""
        return self.sources
    
    def get_enabled_sources(self) -> List[Dict]:
        """Возвращает только активные источники"""
        return [source for source in self.sources if source.get('enabled', True)]
    
    def get_source_by_id(self, source_id: str) -> Optional[Dict]:
        """Получает источник по ID"""
        for source in self.sources:
            if source.get('id') == source_id:
                return source
        return None
    
    def enable_source(self, source_id: str) -> bool:
        """Включает источник"""
        source = self.get_source_by_id(source_id)
        if source:
            source['enabled'] = True
            self._save_sources()
            return True
        return False
    
    def disable_source(self, source_id: str) -> bool:
        """Отключает источник"""
        source = self.get_source_by_id(source_id)
        if source:
            source['enabled'] = False
            self._save_sources()
            return True
        return False
    
    def _save_sources(self):
        """Сохраняет источники в файл"""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump({'sources': self.sources}, f, indent=2, ensure_ascii=False)
    
    def add_source(self, source: Dict) -> bool:
        """Добавляет новый источник"""
        if not all(key in source for key in ['id', 'name', 'url', 'category']):
            return False
        
        if self.get_source_by_id(source['id']):
            return False
        
        source['enabled'] = source.get('enabled', True)
        self.sources.append(source)
        self._save_sources()
        return True
    
    def remove_source(self, source_id: str) -> bool:
        """Удаляет источник"""
        source = self.get_source_by_id(source_id)
        if source:
            self.sources.remove(source)
            self._save_sources()
            return True
        return False