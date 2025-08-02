#!/usr/bin/env python3
"""
Validate Fixed Sources
Быстрая валидация только исправленных источников
"""

import json
import asyncio
from fast_validator import FastValidator
import logging

# Import centralized logging system
from centralized_logging import get_logger

logger = get_logger(__name__)

async def main():
    """Валидация только исправленных источников"""
    
    # Загружаем список исправленных источников
    with open('critical_fixes_report.json', 'r') as f:
        fixes_report = json.load(f)
    
    fixed_ids = [fix['id'] for fix in fixes_report['fixes']]
    
    logger.info(f"Проверяем {len(fixed_ids)} исправленных источников...")
    
    # Создаем валидатор
    validator = FastValidator()
    
    # Фильтруем только исправленные источники
    fixed_sources = [s for s in validator.sources if s['id'] in fixed_ids]
    validator.sources = fixed_sources
    
    # Запускаем валидацию
    await validator.validate_all_sources()
    
    # Генерируем отчет
    report = validator.generate_report()
    
    # Анализируем результаты
    print("\n" + "="*60)
    print("РЕЗУЛЬТАТЫ ВАЛИДАЦИИ ИСПРАВЛЕННЫХ ИСТОЧНИКОВ")
    print("="*60)
    
    for source_id in fixed_ids:
        result = validator.validation_results.get(source_id)
        if result:
            print(f"\n{result['name']} ({source_id}):")
            print(f"  URL: {result['url']}")
            print(f"  Доступен: {'✅' if result['accessible'] else '❌'} ({result['status']})")
            
            if result['accessible']:
                working_selectors = [k for k, v in result['selectors_found'].items() if v]
                broken_selectors = [k for k, v in result['selectors_found'].items() if not v]
                
                print(f"  Рабочие селекторы: {', '.join(working_selectors) if working_selectors else 'НЕТ'}")
                print(f"  Сломанные селекторы: {', '.join(broken_selectors) if broken_selectors else 'НЕТ'}")
                
                # Показываем примеры найденных данных
                if result.get('sample_data'):
                    print("  Примеры данных:")
                    for data_type, samples in result['sample_data'].items():
                        if samples:
                            print(f"    {data_type}: {samples[0][:50]}...")
    
    # Сводка
    print("\n" + "="*60)
    print("СВОДКА:")
    accessible = sum(1 for r in validator.validation_results.values() if r['accessible'])
    fully_working = sum(1 for r in validator.validation_results.values() 
                       if r['accessible'] and all(r['selectors_found'].values()))
    partially_working = sum(1 for r in validator.validation_results.values() 
                          if r['accessible'] and any(r['selectors_found'].values()) 
                          and not all(r['selectors_found'].values()))
    
    print(f"Доступных: {accessible}/{len(fixed_ids)}")
    print(f"Полностью рабочих: {fully_working}/{len(fixed_ids)}")
    print(f"Частично рабочих: {partially_working}/{len(fixed_ids)}")
    print("="*60)
    
    # Сохраняем детальный отчет
    with open('fixed_sources_validation.json', 'w') as f:
        json.dump({
            'timestamp': report['timestamp'],
            'fixed_sources': fixed_ids,
            'results': validator.validation_results,
            'summary': {
                'total': len(fixed_ids),
                'accessible': accessible,
                'fully_working': fully_working,
                'partially_working': partially_working
            }
        }, f, ensure_ascii=False, indent=2)
    
    print("\nДетальный отчет сохранен в: fixed_sources_validation.json")

if __name__ == "__main__":
    asyncio.run(main())