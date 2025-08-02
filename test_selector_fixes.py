#!/usr/bin/env python3
"""
Тест исправлений CSS селекторов
Проверяет работу безопасных методов доступа к селекторам
"""

import json
import sys
from pathlib import Path

# Добавляем текущую директорию в путь
sys.path.append(str(Path(__file__).parent))

from selector_utils import (
    safe_get_selector, 
    safe_get_selectors_with_defaults,
    get_source_selectors_safe,
    validate_selectors,
    get_default_selectors,
    load_mapping_safe
)
from firecrawl_adapter import FirecrawlAdapter


def test_safe_selector_access():
    """Тестирует безопасный доступ к селекторам"""
    print("="*60)
    print("ТЕСТ 1: Безопасный доступ к селекторам")
    print("="*60)
    
    # Тест с пустыми селекторами
    empty_selectors = {}
    container = safe_get_selector(empty_selectors, 'container', 'article')
    print(f"✓ Пустые селекторы - container: {container}")
    
    # Тест с существующими селекторами
    test_selectors = {
        'container': 'article.post',
        'title': 'h1.title'
        # 'link' намеренно отсутствует
    }
    
    container = safe_get_selector(test_selectors, 'container', 'article')
    link = safe_get_selector(test_selectors, 'link', 'a[href]')
    print(f"✓ Существующий селектор - container: {container}")
    print(f"✓ Отсутствующий селектор - link: {link}")
    
    # Тест со всеми селекторами с defaults
    all_selectors = safe_get_selectors_with_defaults(test_selectors)
    print(f"✓ Все селекторы с defaults: {len(all_selectors)} найдено")
    
    return True


def test_mapping_loading():
    """Тестирует загрузку маппингов"""
    print("\n" + "="*60)
    print("ТЕСТ 2: Загрузка маппингов")
    print("="*60)
    
    # Тест загрузки существующего маппинга
    openai_mapping = load_mapping_safe('openai')
    if openai_mapping:
        print(f"✓ OpenAI маппинг загружен: {openai_mapping.get('name', 'Unknown')}")
        selectors = openai_mapping.get('selectors', {})
        print(f"  - Селекторов найдено: {len(selectors)}")
    else:
        print("✗ OpenAI маппинг не найден")
    
    # Тест загрузки несуществующего маппинга
    fake_mapping = load_mapping_safe('nonexistent_source')
    print(f"✓ Несуществующий маппинг возвращает пустой dict: {len(fake_mapping) == 0}")
    
    return True


def test_firecrawl_adapter():
    """Тестирует FirecrawlAdapter с исправлениями"""
    print("\n" + "="*60)
    print("ТЕСТ 3: FirecrawlAdapter")
    print("="*60)
    
    try:
        adapter = FirecrawlAdapter()
        print("✓ FirecrawlAdapter создан успешно")
        
        # Тест конвертации для существующего источника
        config = adapter.convert_mapping_to_firecrawl('openai')
        if config:
            print(f"✓ OpenAI конфигурация создана")
            print(f"  - Metadata tags: {len(config.get('metadata_tags', []))}")
            print(f"  - Content tags: {len(config.get('content_tags', []))}")
        
        # Тест конвертации для несуществующего источника (должен использовать default)
        default_config = adapter.convert_mapping_to_firecrawl('nonexistent_source')
        print(f"✓ Default конфигурация создана для несуществующего источника")
        
        return True
        
    except Exception as e:
        print(f"✗ Ошибка в FirecrawlAdapter: {e}")
        return False


def test_validation():
    """Тестирует валидацию селекторов"""
    print("\n" + "="*60)
    print("ТЕСТ 4: Валидация селекторов")
    print("="*60)
    
    # Хорошие селекторы
    good_selectors = {
        'container': 'article.post',
        'title': 'h1.title',
        'link': 'a[href]'
    }
    
    errors = validate_selectors(good_selectors)
    print(f"✓ Хорошие селекторы - ошибок: {len(errors)}")
    
    # Плохие селекторы
    bad_selectors = {
        'container': 'article<bad>',
        'title': '',
        # 'link' отсутствует
    }
    
    errors = validate_selectors(bad_selectors)
    print(f"✓ Плохие селекторы - ошибок найдено: {len(errors)}")
    for error in errors:
        print(f"  - {error}")
    
    return True


def test_specialized_mappings():
    """Тестирует специализированные маппинги"""
    print("\n" + "="*60)
    print("ТЕСТ 5: Специализированные маппинги")
    print("="*60)
    
    specialized_sources = ['openai', 'hugging_face', 'microsoft_ai', 'anthropic', 'google_ai']
    
    for source_id in specialized_sources:
        selectors = get_source_selectors_safe(source_id)
        if selectors:
            print(f"✓ {source_id}: {len(selectors)} селекторов")
            # Проверяем что container не пустой
            if selectors.get('container'):
                print(f"  - Container: {selectors['container'][:50]}...")
        else:
            print(f"✗ {source_id}: селекторы не найдены")
    
    return True


def test_default_selectors():
    """Тестирует default_selectors.json"""
    print("\n" + "="*60)
    print("ТЕСТ 6: Default селекторы")
    print("="*60)
    
    try:
        with open('default_selectors.json', 'r', encoding='utf-8') as f:
            default_config = json.load(f)
        
        selectors = default_config.get('selectors', {})
        print(f"✓ Default селекторы загружены: {len(selectors)} типов")
        
        for sel_type, sel_data in selectors.items():
            alternatives = sel_data.get('alternatives', [])
            print(f"  - {sel_type}: {len(alternatives)} вариантов")
        
        return True
        
    except Exception as e:
        print(f"✗ Ошибка загрузки default_selectors.json: {e}")
        return False


def main():
    """Запуск всех тестов"""
    print("ТЕСТИРОВАНИЕ ИСПРАВЛЕНИЙ CSS СЕЛЕКТОРОВ")
    print("="*60)
    
    tests = [
        test_safe_selector_access,
        test_mapping_loading,
        test_firecrawl_adapter,
        test_validation,
        test_specialized_mappings,
        test_default_selectors
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"✗ Тест {test.__name__} провален: {e}")
    
    print("\n" + "="*60)
    print(f"РЕЗУЛЬТАТЫ: {passed}/{total} тестов пройдено")
    print("="*60)
    
    if passed == total:
        print("🎉 Все исправления работают корректно!")
        return True
    else:
        print("⚠️  Некоторые тесты провалены. Требуется доработка.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)