#!/usr/bin/env python3
"""
Утилиты для работы с CSS селекторами
Обеспечивает безопасный доступ к селекторам и их обработку
"""

from typing import Dict, Any, Optional, List, Union
import json
from pathlib import Path
from centralized_logging import get_logger

logger = get_logger(__name__)


def safe_get_selector(selectors: Dict[str, Any], key: str, default: Optional[str] = None) -> Optional[str]:
    """
    Безопасно получает селектор из словаря селекторов
    
    Args:
        selectors: Словарь селекторов
        key: Ключ селектора ('container', 'title', 'date', etc.)
        default: Значение по умолчанию
        
    Returns:
        Селектор или значение по умолчанию
    """
    if not isinstance(selectors, dict):
        logger.warning(f"selectors is not a dict: {type(selectors)}")
        return default
        
    value = selectors.get(key, default)
    
    # Если селектор пустой, возвращаем default
    if not value or (isinstance(value, str) and not value.strip()):
        return default
        
    return value


def safe_get_selectors_with_defaults(selectors: Dict[str, Any]) -> Dict[str, str]:
    """
    Получает все селекторы с безопасными значениями по умолчанию
    
    Args:
        selectors: Словарь селекторов
        
    Returns:
        Словарь с безопасными селекторами
    """
    default_selectors = get_default_selectors()
    
    return {
        'container': safe_get_selector(selectors, 'container', default_selectors['container']),
        'title': safe_get_selector(selectors, 'title', default_selectors['title']),
        'link': safe_get_selector(selectors, 'link', default_selectors['link']),
        'date': safe_get_selector(selectors, 'date', default_selectors['date']),
        'content': safe_get_selector(selectors, 'content', default_selectors['content']),
        'description': safe_get_selector(selectors, 'description', default_selectors['description']),
        'image': safe_get_selector(selectors, 'image', default_selectors['image']),
        'category': safe_get_selector(selectors, 'category', default_selectors['category']),
        'author': safe_get_selector(selectors, 'author', default_selectors['author'])
    }


def get_default_selectors() -> Dict[str, str]:
    """
    Получает оптимизированные универсальные селекторы по умолчанию
    
    Returns:
        Словарь с универсальными селекторами
    """
    return {
        'container': 'article, .article, .post, .news-item, .entry',
        'title': 'h1, h2, h3, .title, .headline',
        'link': 'a[href], .title a, .headline a',
        'date': 'time, .date, .publish-date, [datetime]',
        'content': '.content, .article-content, .post-content, .text',
        'description': '.description, .summary, .excerpt, p',
        'image': 'img, .image, .thumbnail, .featured-image',
        'category': '.category, .tag, .topic, .section',
        'author': '.author, .by, .byline, .writer'
    }


def load_mapping_safe(source_id: str, mappings_dir: str = 'mappings') -> Dict[str, Any]:
    """
    Безопасно загружает маппинг для источника
    
    Args:
        source_id: ID источника
        mappings_dir: Директория с маппингами
        
    Returns:
        Словарь маппинга или пустой словарь при ошибке
    """
    try:
        mapping_file = Path(mappings_dir) / f"{source_id}.json"
        
        if not mapping_file.exists():
            logger.debug(f"Mapping file not found for {source_id}")
            return {}
            
        with open(mapping_file, 'r', encoding='utf-8') as f:
            mapping = json.load(f)
            
        # Убеждаемся, что есть секция selectors
        if 'selectors' not in mapping:
            mapping['selectors'] = {}
            
        return mapping
        
    except Exception as e:
        logger.error(f"Error loading mapping for {source_id}: {e}")
        return {}


def get_source_selectors_safe(source_id: str, mappings_dir: str = 'mappings') -> Dict[str, str]:
    """
    Безопасно получает селекторы для источника с fallback на defaults
    
    Args:
        source_id: ID источника  
        mappings_dir: Директория с маппингами
        
    Returns:
        Словарь селекторов с безопасными значениями
    """
    mapping = load_mapping_safe(source_id, mappings_dir)
    selectors = mapping.get('selectors', {})
    
    return safe_get_selectors_with_defaults(selectors)


def validate_selectors(selectors: Dict[str, Any]) -> List[str]:
    """
    Валидирует селекторы и возвращает список ошибок
    
    Args:
        selectors: Словарь селекторов для проверки
        
    Returns:
        Список найденных ошибок
    """
    errors = []
    
    if not isinstance(selectors, dict):
        errors.append("Selectors must be a dictionary")
        return errors
    
    required_keys = ['container', 'title', 'link']
    for key in required_keys:
        if key not in selectors or not selectors[key]:
            errors.append(f"Missing or empty required selector: {key}")
    
    # Проверка на базовые CSS-селекторы
    for key, value in selectors.items():
        if isinstance(value, str) and value:
            # Проверка на некорректные символы
            invalid_chars = ['<', '>', '{', '}', '"', "'"]
            for char in invalid_chars:
                if char in value:
                    errors.append(f"Invalid character '{char}' in selector '{key}': {value}")
    
    return errors


def normalize_selector(selector: str) -> str:
    """
    Нормализует CSS селектор (убирает лишние пробелы, etc.)
    
    Args:
        selector: CSS селектор
        
    Returns:
        Нормализованный селектор
    """
    if not isinstance(selector, str):
        return ''
        
    # Убираем лишние пробелы
    selector = ' '.join(selector.split())
    
    # Убираем лишние запятые
    parts = [part.strip() for part in selector.split(',') if part.strip()]
    
    return ', '.join(parts)


def merge_selectors(*selector_groups: Union[str, List[str]]) -> str:
    """
    Объединяет несколько групп селекторов в одну строку
    
    Args:
        *selector_groups: Группы селекторов (строки или списки)
        
    Returns:
        Объединенная строка селекторов
    """
    all_selectors = []
    
    for group in selector_groups:
        if isinstance(group, str):
            selectors = [s.strip() for s in group.split(',') if s.strip()]
            all_selectors.extend(selectors)
        elif isinstance(group, list):
            all_selectors.extend([str(s).strip() for s in group if str(s).strip()])
    
    # Убираем дубликаты, сохраняя порядок
    unique_selectors = []
    seen = set()
    
    for selector in all_selectors:
        if selector not in seen:
            unique_selectors.append(selector)
            seen.add(selector)
    
    return ', '.join(unique_selectors)


# Функции-хелперы для обратной совместимости
def get_container_selector(selectors: Dict[str, Any]) -> str:
    """Получает селектор контейнера"""
    return safe_get_selector(selectors, 'container', get_default_selectors()['container'])


def get_title_selector(selectors: Dict[str, Any]) -> str:
    """Получает селектор заголовка"""
    return safe_get_selector(selectors, 'title', get_default_selectors()['title'])


def get_link_selector(selectors: Dict[str, Any]) -> str:
    """Получает селектор ссылки"""
    return safe_get_selector(selectors, 'link', get_default_selectors()['link'])


def get_date_selector(selectors: Dict[str, Any]) -> str:
    """Получает селектор даты"""
    return safe_get_selector(selectors, 'date', get_default_selectors()['date'])


def get_content_selector(selectors: Dict[str, Any]) -> str:
    """Получает селектор контента"""
    return safe_get_selector(selectors, 'content', get_default_selectors()['content'])


if __name__ == "__main__":
    # Тестирование функций
    test_selectors = {
        'container': 'article.post',
        'title': 'h1.title',
        # 'link' отсутствует намеренно для тестирования
    }
    
    print("Тестирование selector_utils:")
    
    # Тест safe_get_selector
    container = safe_get_selector(test_selectors, 'container', 'default')
    link = safe_get_selector(test_selectors, 'link', 'a[href]')
    print(f"Container: {container}")
    print(f"Link: {link}")
    
    # Тест safe_get_selectors_with_defaults
    safe_selectors = safe_get_selectors_with_defaults(test_selectors)
    print(f"Safe selectors: {safe_selectors}")
    
    # Тест валидации
    errors = validate_selectors(test_selectors)
    print(f"Validation errors: {errors}")
    
    # Тест слияния селекторов
    merged = merge_selectors('h1, h2', ['h3', 'h4'], 'h5, h6')
    print(f"Merged selectors: {merged}")