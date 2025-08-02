#!/usr/bin/env python3
"""
Quick validation demo - проверяет первые 10 источников для демонстрации
"""

import json
import asyncio
from source_validator import SourceValidator

async def main():
    # Создаем валидатор
    validator = SourceValidator()
    
    # Ограничиваем количество источников для быстрой демонстрации
    validator.sources = validator.sources[:10]
    
    print(f"Запускаем демо-валидацию для {len(validator.sources)} источников...")
    
    # Запускаем валидацию
    await validator.validate_all_sources()
    
    # Генерируем отчет
    report = validator.generate_report()
    
    # Сохраняем демо-отчет
    validator.save_report(report, 'demo_validation_report.json')
    
    # Выводим результаты
    print("\n" + "="*80)
    print("РЕЗУЛЬТАТЫ ДЕМО-ВАЛИДАЦИИ")
    print("="*80)
    
    for result in report['detailed_results']:
        print(f"\n📌 {result['name']} ({result['id']})")
        print(f"   URL: {result['url']}")
        print(f"   Доступен: {'✅' if result['accessible'] else '❌'} ({result['status']})")
        
        if result['accessible'] and result['selectors_found']:
            working = sum(1 for v in result['selectors_found'].values() if v)
            total = len(result['selectors_found'])
            print(f"   Селекторы: {working}/{total} работают")
            
        if result['issues']:
            print("   Проблемы:")
            for issue in result['issues'][:3]:  # Первые 3 проблемы
                print(f"   - {issue}")
                
        if result['recommendations']:
            print("   Рекомендации:")
            for rec in result['recommendations'][:2]:  # Первые 2 рекомендации
                print(f"   - {rec}")

if __name__ == "__main__":
    asyncio.run(main())