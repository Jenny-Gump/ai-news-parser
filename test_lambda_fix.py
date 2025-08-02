#!/usr/bin/env python3
"""
Тест исправления lambda функции в centralized logger
"""

import sys
import os

# Добавляем путь к модулям
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_lambda():
    """Тестируем lambda с правильным захватом переменной"""
    methods = {}
    
    # Старый способ (неправильный) - все lambda будут использовать последнее значение log_type
    print("Тест старого способа (неправильного):")
    for log_type in ['api', 'metrics', 'validation']:
        methods[f"log_{log_type}"] = lambda msg: f"Logging to {log_type}: {msg}"
    
    for name, method in methods.items():
        print(f"{name}: {method('test message')}")
    
    print("\n" + "="*50)
    
    # Новый способ (правильный) - каждая lambda захватывает свое значение
    print("Тест нового способа (правильного):")
    methods = {}
    for log_type in ['api', 'metrics', 'validation']:
        methods[f"log_{log_type}"] = lambda msg, log_type=log_type: f"Logging to {log_type}: {msg}"
    
    for name, method in methods.items():
        print(f"{name}: {method('test message')}")

if __name__ == "__main__":
    test_lambda()
    print("\n✅ Lambda fix тест завершен!")