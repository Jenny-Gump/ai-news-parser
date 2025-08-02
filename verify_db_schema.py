#!/usr/bin/env python3
"""
Скрипт для проверки схемы базы данных
"""
from database import Database
import json


def main():
    """Проверяет схему БД и выводит результаты"""
    print("=== Database Schema Verification ===\n")
    
    db = Database()
    results = db.verify_schema()
    
    print(f"Total columns checked: {len(results['ok']) + len(results['missing'])}")
    print(f"Columns OK: {len(results['ok'])}")
    print(f"Columns missing: {len(results['missing'])}\n")
    
    if results['missing']:
        print("⚠️  MISSING COLUMNS:")
        for col in sorted(results['missing']):
            print(f"  - {col}")
        print("\nThese columns need to be added via migrations.")
    else:
        print("✅ All required columns are present!")
    
    # Сохранить результаты в файл
    with open('schema_verification_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\nDetailed results saved to: schema_verification_results.json")
    
    return len(results['missing']) == 0


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)