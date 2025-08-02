#!/usr/bin/env python3
"""
Применение всех исправлений и финальная проверка
"""

import os
import json
import shutil
from pathlib import Path
from datetime import datetime

print("=" * 80)
print("ПРИМЕНЕНИЕ ВСЕХ ИСПРАВЛЕНИЙ СЕЛЕКТОРОВ")
print("=" * 80)

# Применяем улучшенные маппинги из temp/improved_mappings
improved_dir = Path("temp/improved_mappings")
mappings_dir = Path("mappings")

if improved_dir.exists():
    files = list(improved_dir.glob("*.json"))
    print(f"\nНайдено {len(files)} улучшенных маппингов")
    
    applied = 0
    for mapping_file in files:
        try:
            target = mappings_dir / mapping_file.name
            shutil.copy2(mapping_file, target)
            applied += 1
            print(f"✓ Применен: {mapping_file.stem}")
        except Exception as e:
            print(f"✗ Ошибка при копировании {mapping_file.name}: {e}")
    
    print(f"\nВсего применено: {applied} маппингов")
else:
    print("Директория temp/improved_mappings не найдена")

# Запускаем финальную проверку
print("\n" + "=" * 80)
print("ЗАПУСК ФИНАЛЬНОЙ ПРОВЕРКИ")
print("=" * 80)

print("\nЗапуск phase1_scraper.py для проверки всех источников...")
os.system("python3 phase1_scraper.py")

print("\nГотово! Проверьте результаты в scraped_data/")
print("\nДля детального анализа запустите:")
print("python3 temp/validate_and_improve_mappings.py")