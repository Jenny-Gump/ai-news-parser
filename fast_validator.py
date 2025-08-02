#!/usr/bin/env python3
"""
Fast Parallel Source Validator
Быстрая параллельная валидация всех источников
"""

import json
import asyncio
import aiohttp
from bs4 import BeautifulSoup
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import sys
from urllib.parse import urlparse
from collections import defaultdict
import time
from concurrent.futures import ThreadPoolExecutor
import requests

# Import centralized logging system
from centralized_logging import get_logger

logger = get_logger(__name__)

class FastValidator:
    """Быстрый валидатор источников новостей AI"""
    
    def __init__(self, sources_file: str = 'sources.json', max_concurrent: int = 10):
        self.sources_file = sources_file
        self.sources = self._load_sources()
        self.validation_results = {}
        self.max_concurrent = max_concurrent
        self.semaphore = asyncio.Semaphore(max_concurrent)
        
    def _load_sources(self) -> List[Dict]:
        """Загрузка источников из JSON файла"""
        try:
            with open(self.sources_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Ошибка при загрузке sources.json: {e}")
            return []
            
    async def check_url_accessibility(self, url: str) -> Tuple[bool, str, Optional[str]]:
        """Быстрая проверка доступности URL"""
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, 
                                     timeout=aiohttp.ClientTimeout(total=10),
                                     allow_redirects=True,
                                     ssl=False) as response:
                    if response.status == 200:
                        # Получаем первые 10KB HTML для быстрой проверки
                        html = await response.text()
                        return True, "OK", html[:10000]
                    else:
                        return False, f"HTTP {response.status}", None
        except asyncio.TimeoutError:
            return False, "Timeout", None
        except Exception as e:
            return False, str(e)[:100], None
            
    def quick_validate_selectors(self, html: str, selectors: Dict) -> Dict:
        """Быстрая проверка селекторов без Playwright"""
        soup = BeautifulSoup(html, 'html.parser')
        results = {
            'found': {},
            'count': {},
            'samples': {}
        }
        
        for selector_type, selector_value in selectors.items():
            if not selector_value:
                continue
                
            try:
                # Разбиваем составные селекторы
                selector_parts = [s.strip() for s in selector_value.split(',')]
                total_count = 0
                samples = []
                
                for selector in selector_parts:
                    elements = soup.select(selector)
                    total_count += len(elements)
                    
                    # Собираем примеры
                    for elem in elements[:2]:
                        if selector_type == 'link':
                            href = elem.get('href', '')
                            if href:
                                samples.append(href)
                        else:
                            text = elem.get_text(strip=True)
                            if text:
                                samples.append(text[:100])
                
                results['found'][selector_type] = total_count > 0
                results['count'][selector_type] = total_count
                if samples:
                    results['samples'][selector_type] = samples[:3]
                    
            except Exception as e:
                results['found'][selector_type] = False
                results['count'][selector_type] = 0
                
        return results
            
    async def validate_source(self, source: Dict) -> Dict:
        """Валидация одного источника"""
        async with self.semaphore:
            result = {
                'id': source['id'],
                'name': source['name'],
                'url': source['url'],
                'accessible': False,
                'status': None,
                'selectors_found': {},
                'selectors_count': {},
                'issues': [],
                'sample_data': {},
                'validation_time': None
            }
            
            start_time = time.time()
            
            # Проверка доступности URL
            logger.info(f"Проверка: {source['name']} ({source['url']})")
            accessible, status, html = await self.check_url_accessibility(source['url'])
            result['accessible'] = accessible
            result['status'] = status
            
            if not accessible:
                result['issues'].append(f"URL недоступен: {status}")
            elif html:
                # Быстрая проверка селекторов
                selector_results = self.quick_validate_selectors(html, source.get('selectors', {}))
                result['selectors_found'] = selector_results['found']
                result['selectors_count'] = selector_results['count']
                result['sample_data'] = selector_results['samples']
                
                # Анализ проблем
                for sel_type, found in selector_results['found'].items():
                    if not found:
                        result['issues'].append(f"Селектор '{sel_type}' не найден")
                        
                # Проверка наличия контента
                if selector_results['count'].get('container', 0) == 0:
                    result['issues'].append("Контейнер статей не найден")
                    
            result['validation_time'] = round(time.time() - start_time, 2)
            
            return result
            
    async def validate_all_sources(self):
        """Параллельная валидация всех источников"""
        logger.info(f"Начинаем быструю валидацию {len(self.sources)} источников...")
        logger.info(f"Макс. параллельных запросов: {self.max_concurrent}")
        
        # Создаем задачи для всех источников
        tasks = []
        for source in self.sources:
            task = self.validate_source(source)
            tasks.append(task)
            
        # Выполняем все задачи параллельно с прогрессом
        results = []
        for i, task in enumerate(asyncio.as_completed(tasks)):
            result = await task
            results.append(result)
            self.validation_results[result['id']] = result
            
            # Прогресс каждые 10 источников
            if (i + 1) % 10 == 0:
                logger.info(f"Проверено {i + 1}/{len(self.sources)} источников...")
                
        logger.info(f"Валидация завершена! Проверено {len(results)} источников")
        
    def generate_report(self) -> Dict:
        """Генерация детального отчета"""
        report = {
            'timestamp': datetime.now().isoformat(),
            'total_sources': len(self.sources),
            'validated': len(self.validation_results),
            'summary': {
                'accessible': 0,
                'inaccessible': 0,
                'fully_working': 0,
                'partially_working': 0,
                'broken': 0,
                'avg_validation_time': 0
            },
            'issues_by_type': defaultdict(int),
            'sources_by_status': {
                'working': [],
                'partial': [],
                'broken': [],
                'inaccessible': []
            },
            'problematic_sources': []
        }
        
        total_time = 0
        
        for source_id, result in self.validation_results.items():
            # Подсчет времени
            if result.get('validation_time'):
                total_time += result['validation_time']
                
            # Подсчет статистики
            if result['accessible']:
                report['summary']['accessible'] += 1
                
                # Определение статуса работоспособности
                selectors_working = sum(1 for v in result['selectors_found'].values() if v)
                total_selectors = len(result['selectors_found'])
                
                if selectors_working == total_selectors and total_selectors > 0:
                    report['summary']['fully_working'] += 1
                    report['sources_by_status']['working'].append({
                        'id': source_id,
                        'name': result['name'],
                        'url': result['url']
                    })
                elif selectors_working > 0:
                    report['summary']['partially_working'] += 1
                    report['sources_by_status']['partial'].append({
                        'id': source_id,
                        'name': result['name'],
                        'url': result['url'],
                        'working_selectors': [k for k, v in result['selectors_found'].items() if v],
                        'broken_selectors': [k for k, v in result['selectors_found'].items() if not v]
                    })
                else:
                    report['summary']['broken'] += 1
                    report['sources_by_status']['broken'].append({
                        'id': source_id,
                        'name': result['name'],
                        'url': result['url']
                    })
            else:
                report['summary']['inaccessible'] += 1
                report['sources_by_status']['inaccessible'].append({
                    'id': source_id,
                    'name': result['name'],
                    'url': result['url'],
                    'status': result['status']
                })
                
            # Подсчет типов проблем
            for issue in result['issues']:
                if 'URL недоступен' in issue:
                    report['issues_by_type']['URL недоступен'] += 1
                elif 'не найден' in issue:
                    report['issues_by_type']['Селектор не найден'] += 1
                else:
                    report['issues_by_type']['Другое'] += 1
                    
            # Добавление в проблемные источники
            if result['issues']:
                report['problematic_sources'].append({
                    'id': source_id,
                    'name': result['name'],
                    'url': result['url'],
                    'issues': result['issues'],
                    'status': result['status']
                })
                
        # Средняя скорость валидации
        if report['validated'] > 0:
            report['summary']['avg_validation_time'] = round(total_time / report['validated'], 2)
            
        return report
        
    def save_report(self, report: Dict, filename: str = 'fast_validation_report.json'):
        """Сохранение отчета в файл"""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
            
    def save_markdown_report(self, report: Dict, filename: str = 'fast_validation_report.md'):
        """Сохранение отчета в Markdown формате"""
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("# Отчет быстрой валидации источников AI новостей\n\n")
            f.write(f"**Дата:** {report['timestamp']}\n")
            f.write(f"**Всего источников:** {report['total_sources']}\n")
            f.write(f"**Проверено:** {report['validated']}\n\n")
            
            f.write("## Сводка\n\n")
            f.write(f"- **Доступных:** {report['summary']['accessible']} ")
            f.write(f"({report['summary']['accessible']/report['validated']*100:.1f}%)\n")
            f.write(f"- **Недоступных:** {report['summary']['inaccessible']} ")
            f.write(f"({report['summary']['inaccessible']/report['validated']*100:.1f}%)\n")
            f.write(f"- **Полностью рабочих:** {report['summary']['fully_working']}\n")
            f.write(f"- **Частично рабочих:** {report['summary']['partially_working']}\n")
            f.write(f"- **Сломанных:** {report['summary']['broken']}\n")
            f.write(f"- **Средняя скорость проверки:** {report['summary']['avg_validation_time']} сек\n\n")
            
            f.write("## Типы проблем\n\n")
            for issue_type, count in report['issues_by_type'].items():
                f.write(f"- {issue_type}: {count}\n")
            f.write("\n")
            
            # Недоступные источники
            if report['sources_by_status']['inaccessible']:
                f.write("## Недоступные источники\n\n")
                f.write("| ID | Название | URL | Статус |\n")
                f.write("|-----|----------|-----|--------|\n")
                for src in report['sources_by_status']['inaccessible']:
                    f.write(f"| {src['id']} | {src['name']} | {src['url']} | {src['status']} |\n")
                f.write("\n")
                
            # Сломанные источники
            if report['sources_by_status']['broken']:
                f.write("## Источники с нерабочими селекторами\n\n")
                f.write("| ID | Название | URL |\n")
                f.write("|-----|----------|-----|\n")
                for src in report['sources_by_status']['broken']:
                    f.write(f"| {src['id']} | {src['name']} | {src['url']} |\n")
                f.write("\n")
                
            # Частично рабочие
            if report['sources_by_status']['partial']:
                f.write("## Частично рабочие источники\n\n")
                for src in report['sources_by_status']['partial']:
                    f.write(f"### {src['name']} ({src['id']})\n")
                    f.write(f"- **URL:** {src['url']}\n")
                    f.write(f"- **Рабочие селекторы:** {', '.join(src['working_selectors'])}\n")
                    f.write(f"- **Сломанные селекторы:** {', '.join(src['broken_selectors'])}\n\n")
                    
            # Полностью рабочие
            f.write(f"\n## Полностью рабочие источники: {len(report['sources_by_status']['working'])}\n\n")
            if report['sources_by_status']['working']:
                f.write("| ID | Название | URL |\n")
                f.write("|-----|----------|-----|\n")
                for src in report['sources_by_status']['working'][:20]:  # Первые 20
                    f.write(f"| {src['id']} | {src['name']} | {src['url']} |\n")
                if len(report['sources_by_status']['working']) > 20:
                    f.write(f"\n_И еще {len(report['sources_by_status']['working']) - 20} источников..._\n")
                    
    def print_summary(self, report: Dict):
        """Вывод краткой сводки"""
        print("\n" + "="*80)
        print("ОТЧЕТ БЫСТРОЙ ВАЛИДАЦИИ ИСТОЧНИКОВ AI НОВОСТЕЙ")
        print("="*80)
        print(f"Дата проверки: {report['timestamp']}")
        print(f"Всего источников: {report['total_sources']}")
        print(f"Проверено: {report['validated']}")
        print("\nСТАТИСТИКА:")
        print(f"  - Доступных: {report['summary']['accessible']} ({report['summary']['accessible']/report['validated']*100:.1f}%)")
        print(f"  - Недоступных: {report['summary']['inaccessible']} ({report['summary']['inaccessible']/report['validated']*100:.1f}%)")
        print(f"  - Полностью рабочих: {report['summary']['fully_working']} ({report['summary']['fully_working']/report['validated']*100:.1f}%)")
        print(f"  - Частично рабочих: {report['summary']['partially_working']} ({report['summary']['partially_working']/report['validated']*100:.1f}%)")
        print(f"  - Сломанных: {report['summary']['broken']} ({report['summary']['broken']/report['validated']*100:.1f}%)")
        print(f"\nСредняя скорость проверки: {report['summary']['avg_validation_time']} сек/источник")
        print("\nТИПЫ ПРОБЛЕМ:")
        for issue_type, count in report['issues_by_type'].items():
            print(f"  - {issue_type}: {count}")
        print("\nПОДРОБНЫЕ ОТЧЕТЫ СОХРАНЕНЫ В:")
        print("  - fast_validation_report.json")
        print("  - fast_validation_report.md")
        print("="*80)


async def main():
    """Основная функция"""
    validator = FastValidator(max_concurrent=20)  # 20 параллельных запросов
    
    start_time = time.time()
    
    # Запуск валидации
    await validator.validate_all_sources()
    
    # Генерация отчета
    report = validator.generate_report()
    
    # Сохранение отчетов
    validator.save_report(report)
    validator.save_markdown_report(report)
    
    # Вывод сводки
    validator.print_summary(report)
    
    total_time = time.time() - start_time
    print(f"\n✅ Валидация завершена за {total_time:.1f} секунд!")


if __name__ == "__main__":
    asyncio.run(main())