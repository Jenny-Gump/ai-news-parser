#!/usr/bin/env python3
"""
AI News Sources Validator
Детальный валидатор для проверки корректности маппинга источников

Этот скрипт:
1. Проверяет доступность источников
2. Анализирует корректность CSS селекторов
3. Проверяет извлечение необходимых данных
4. Генерирует подробный отчет о проблемах
5. Предлагает исправления для найденных проблем

Author: AI News Automation Architect
Date: 2025-07-30
"""

import json
import asyncio
import aiohttp
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import sys
from urllib.parse import urlparse
import re
from collections import defaultdict
import time

# Import centralized logging system
from centralized_logging import get_logger

logger = get_logger(__name__)

class SourceValidator:
    """Валидатор источников новостей AI"""
    
    def __init__(self, sources_file: str = 'sources.json'):
        self.sources_file = sources_file
        self.sources = self._load_sources()
        self.validation_results = {}
        self.browser = None
        self.playwright = None
        
    def _load_sources(self) -> Dict:
        """Загрузка источников из JSON файла"""
        try:
            with open(self.sources_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Ошибка при загрузке sources.json: {e}")
            return []
            
    async def init_browser(self):
        """Инициализация браузера Playwright"""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=True,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox'
            ]
        )
        
    async def close_browser(self):
        """Закрытие браузера"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
            
    async def check_url_accessibility(self, url: str) -> Tuple[bool, str]:
        """Проверка доступности URL"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status == 200:
                        return True, "OK"
                    else:
                        return False, f"HTTP {response.status}"
        except asyncio.TimeoutError:
            return False, "Timeout"
        except Exception as e:
            return False, str(e)
            
    async def validate_selectors(self, source: Dict) -> Dict:
        """Валидация CSS селекторов для источника"""
        result = {
            'id': source['id'],
            'name': source['name'],
            'url': source['url'],
            'accessible': False,
            'status': None,
            'selectors_found': {},
            'selectors_count': {},
            'issues': [],
            'recommendations': [],
            'sample_data': {}
        }
        
        # Проверка доступности URL
        logger.info(f"Проверка источника: {source['name']} ({source['url']})")
        accessible, status = await self.check_url_accessibility(source['url'])
        result['accessible'] = accessible
        result['status'] = status
        
        if not accessible:
            result['issues'].append(f"URL недоступен: {status}")
            result['recommendations'].append(self._get_url_recommendation(source['url'], status))
            return result
            
        # Загрузка страницы через Playwright
        try:
            context = await self.browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            )
            page = await context.new_page()
            
            # Загрузка страницы
            await page.goto(source['url'], wait_until='domcontentloaded', timeout=30000)
            await page.wait_for_timeout(3000)  # Ждем загрузку динамического контента
            
            # Получение HTML
            html_content = await page.content()
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Проверка каждого селектора
            selectors = source.get('selectors', {})
            
            for selector_type, selector_value in selectors.items():
                if not selector_value:
                    result['issues'].append(f"Пустой селектор для '{selector_type}'")
                    continue
                    
                try:
                    # Проверка через Playwright (более точно для динамического контента)
                    elements = await page.query_selector_all(selector_value)
                    count = len(elements)
                    result['selectors_found'][selector_type] = count > 0
                    result['selectors_count'][selector_type] = count
                    
                    # Получение примера данных
                    if count > 0 and selector_type in ['title', 'link', 'date', 'description']:
                        sample = await self._get_sample_data(page, selector_value, selector_type)
                        if sample:
                            result['sample_data'][selector_type] = sample[:3]  # Первые 3 примера
                    
                    if count == 0:
                        result['issues'].append(f"Селектор '{selector_type}' не найден: {selector_value}")
                        # Попытка найти альтернативный селектор
                        alt_selector = await self._find_alternative_selector(soup, selector_type)
                        if alt_selector:
                            result['recommendations'].append(f"Для '{selector_type}' попробуйте: {alt_selector}")
                            
                except Exception as e:
                    result['issues'].append(f"Ошибка при проверке селектора '{selector_type}': {str(e)}")
                    
            # Дополнительная проверка - есть ли статьи вообще
            if result['selectors_count'].get('container', 0) == 0:
                # Попытка найти контейнеры статей автоматически
                article_containers = await self._find_article_containers(soup)
                if article_containers:
                    result['recommendations'].append(f"Найдены возможные контейнеры статей: {', '.join(article_containers[:3])}")
                    
            await context.close()
            
        except Exception as e:
            result['issues'].append(f"Ошибка при загрузке страницы: {str(e)}")
            result['recommendations'].append("Возможно, сайт требует специальные заголовки или обход защиты от ботов")
            
        return result
        
    async def _get_sample_data(self, page, selector: str, selector_type: str) -> List[str]:
        """Получение примеров данных по селектору"""
        samples = []
        try:
            elements = await page.query_selector_all(selector)
            for i, element in enumerate(elements[:3]):
                if selector_type == 'link':
                    href = await element.get_attribute('href')
                    if href:
                        samples.append(href)
                else:
                    text = await element.inner_text()
                    if text and text.strip():
                        samples.append(text.strip())
        except:
            pass
        return samples
        
    def _find_alternative_selector(self, soup: BeautifulSoup, selector_type: str) -> Optional[str]:
        """Поиск альтернативного селектора"""
        alternatives = {
            'container': [
                'article', '.article', '.post', '.news-item', '.entry', 
                'div[class*="article"]', 'div[class*="post"]', 'div[class*="news"]',
                '.card', '.item', 'li[class*="article"]', 'li[class*="post"]'
            ],
            'title': [
                'h1', 'h2', 'h3', '.title', '.headline', '.post-title',
                'a[class*="title"]', 'a[class*="headline"]', '[class*="title"] a',
                '.entry-title', '.article-title', '.news-title'
            ],
            'link': [
                'h1 a', 'h2 a', 'h3 a', '.title a', '.headline a',
                'a[href*="/article/"]', 'a[href*="/post/"]', 'a[href*="/news/"]',
                '.read-more', '.more-link'
            ],
            'date': [
                'time', '.date', '.published', '.post-date', '.article-date',
                '[datetime]', '.timestamp', '.meta-date', '.entry-date',
                'span[class*="date"]', 'div[class*="date"]'
            ],
            'description': [
                '.excerpt', '.summary', '.preview', '.description', '.teaser',
                '.post-excerpt', '.article-excerpt', 'p.lead', '.intro',
                '.content-preview'
            ],
            'image': [
                'img', '.featured-image img', '.post-image img', '.thumbnail img',
                'figure img', '.media img', '.article-image img', '[class*="image"] img'
            ],
            'category': [
                '.category', '.tag', '.label', '.badge', '.topic',
                'a[href*="/category/"]', 'a[href*="/tag/"]', '.post-category'
            ]
        }
        
        for alt_selector in alternatives.get(selector_type, []):
            elements = soup.select(alt_selector)
            if elements:
                return alt_selector
                
        return None
        
    async def _find_article_containers(self, soup: BeautifulSoup) -> List[str]:
        """Автоматический поиск контейнеров статей"""
        potential_containers = []
        
        # Эвристики для поиска контейнеров
        patterns = [
            ('article', 'article'),
            ('class', re.compile(r'article|post|entry|news|item|card', re.I)),
            ('id', re.compile(r'articles|posts|news|content', re.I))
        ]
        
        for attr, pattern in patterns:
            if attr == 'article':
                elements = soup.find_all('article')
            else:
                elements = soup.find_all(attrs={attr: pattern})
                
            for element in elements:
                # Проверяем, есть ли внутри ссылки и текст
                if element.find('a') and element.get_text(strip=True):
                    selector = element.name
                    if element.get('class'):
                        selector += '.' + '.'.join(element['class'])
                    elif element.get('id'):
                        selector += '#' + element['id']
                        
                    if selector not in potential_containers:
                        potential_containers.append(selector)
                        
        return potential_containers[:5]  # Возвращаем топ-5 вариантов
        
    def _get_url_recommendation(self, url: str, status: str) -> str:
        """Рекомендации по исправлению недоступных URL"""
        parsed = urlparse(url)
        
        if 'SSL' in status or 'certificate' in status.lower():
            return "Проблема с SSL сертификатом. Проверьте актуальность URL или используйте HTTP версию"
        elif 'Timeout' in status:
            return "Сайт не отвечает. Возможно, требуется VPN или сайт временно недоступен"
        elif '404' in status:
            return f"Страница не найдена. Проверьте правильность URL. Попробуйте базовый домен: {parsed.scheme}://{parsed.netloc}"
        elif '403' in status or '401' in status:
            return "Доступ запрещен. Возможно, требуется авторизация или специальные заголовки"
        else:
            return "Проверьте корректность URL и доступность сайта"
            
    async def validate_all_sources(self):
        """Валидация всех источников"""
        logger.info(f"Начинаем валидацию {len(self.sources)} источников...")
        
        await self.init_browser()
        
        for i, source in enumerate(self.sources):
            logger.info(f"Валидация {i+1}/{len(self.sources)}: {source['name']}")
            
            try:
                result = await self.validate_selectors(source)
                self.validation_results[source['id']] = result
                
                # Небольшая задержка между запросами
                await asyncio.sleep(2)
                
            except Exception as e:
                logger.error(f"Ошибка при валидации {source['name']}: {e}")
                self.validation_results[source['id']] = {
                    'id': source['id'],
                    'name': source['name'],
                    'url': source['url'],
                    'accessible': False,
                    'status': f'Error: {str(e)}',
                    'issues': [f'Критическая ошибка: {str(e)}'],
                    'recommendations': ['Требуется ручная проверка источника']
                }
                
        await self.close_browser()
        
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
                'broken': 0
            },
            'issues_by_type': defaultdict(int),
            'sources_by_status': {
                'working': [],
                'partial': [],
                'broken': [],
                'inaccessible': []
            },
            'detailed_results': []
        }
        
        for source_id, result in self.validation_results.items():
            # Подсчет статистики
            if result['accessible']:
                report['summary']['accessible'] += 1
                
                # Определение статуса работоспособности
                selectors_working = sum(1 for v in result['selectors_found'].values() if v)
                total_selectors = len(result['selectors_found'])
                
                if selectors_working == total_selectors and total_selectors > 0:
                    report['summary']['fully_working'] += 1
                    report['sources_by_status']['working'].append(source_id)
                elif selectors_working > 0:
                    report['summary']['partially_working'] += 1
                    report['sources_by_status']['partial'].append(source_id)
                else:
                    report['summary']['broken'] += 1
                    report['sources_by_status']['broken'].append(source_id)
            else:
                report['summary']['inaccessible'] += 1
                report['sources_by_status']['inaccessible'].append(source_id)
                
            # Подсчет типов проблем
            for issue in result['issues']:
                issue_type = self._categorize_issue(issue)
                report['issues_by_type'][issue_type] += 1
                
            # Добавление в детальные результаты
            report['detailed_results'].append(result)
            
        return report
        
    def _categorize_issue(self, issue: str) -> str:
        """Категоризация проблемы"""
        if 'URL недоступен' in issue:
            return 'URL недоступен'
        elif 'не найден' in issue:
            return 'Селектор не найден'
        elif 'Пустой селектор' in issue:
            return 'Пустой селектор'
        elif 'Ошибка при загрузке' in issue:
            return 'Ошибка загрузки'
        else:
            return 'Другое'
            
    def save_report(self, report: Dict, filename: str = 'validation_report.json'):
        """Сохранение отчета в файл"""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
            
    def print_summary(self, report: Dict):
        """Вывод краткой сводки"""
        print("\n" + "="*80)
        print("ОТЧЕТ О ВАЛИДАЦИИ ИСТОЧНИКОВ AI НОВОСТЕЙ")
        print("="*80)
        print(f"Дата проверки: {report['timestamp']}")
        print(f"Всего источников: {report['total_sources']}")
        print(f"Проверено: {report['validated']}")
        print("\nСТАТИСТИКА:")
        print(f"  - Доступных: {report['summary']['accessible']}")
        print(f"  - Недоступных: {report['summary']['inaccessible']}")
        print(f"  - Полностью рабочих: {report['summary']['fully_working']}")
        print(f"  - Частично рабочих: {report['summary']['partially_working']}")
        print(f"  - Сломанных: {report['summary']['broken']}")
        print("\nТИПЫ ПРОБЛЕМ:")
        for issue_type, count in report['issues_by_type'].items():
            print(f"  - {issue_type}: {count}")
        print("\nПОДРОБНЫЙ ОТЧЕТ СОХРАНЕН В: validation_report.json")
        print("="*80)


async def main():
    """Основная функция"""
    validator = SourceValidator()
    
    # Запуск валидации
    await validator.validate_all_sources()
    
    # Генерация отчета
    report = validator.generate_report()
    
    # Сохранение отчета
    validator.save_report(report)
    
    # Сохранение детального отчета в читаемом формате
    with open('validation_report_detailed.md', 'w', encoding='utf-8') as f:
        f.write("# Детальный отчет валидации источников AI новостей\n\n")
        f.write(f"Дата: {report['timestamp']}\n\n")
        
        # Сводка
        f.write("## Сводка\n\n")
        f.write(f"- Всего источников: {report['total_sources']}\n")
        f.write(f"- Доступных: {report['summary']['accessible']}\n")
        f.write(f"- Полностью рабочих: {report['summary']['fully_working']}\n")
        f.write(f"- Частично рабочих: {report['summary']['partially_working']}\n")
        f.write(f"- Сломанных: {report['summary']['broken']}\n\n")
        
        # Детали по каждому источнику
        f.write("## Детальные результаты\n\n")
        
        for result in report['detailed_results']:
            f.write(f"### {result['name']} ({result['id']})\n\n")
            f.write(f"- **URL:** {result['url']}\n")
            f.write(f"- **Доступен:** {'✅ Да' if result['accessible'] else '❌ Нет'}\n")
            f.write(f"- **Статус:** {result['status']}\n\n")
            
            if result['selectors_found']:
                f.write("**Найденные селекторы:**\n")
                for sel_type, found in result['selectors_found'].items():
                    count = result['selectors_count'].get(sel_type, 0)
                    f.write(f"- {sel_type}: {'✅' if found else '❌'} ({count} элементов)\n")
                f.write("\n")
                
            if result['sample_data']:
                f.write("**Примеры данных:**\n")
                for data_type, samples in result['sample_data'].items():
                    f.write(f"- {data_type}:\n")
                    for sample in samples:
                        f.write(f"  - `{sample[:100]}{'...' if len(sample) > 100 else ''}`\n")
                f.write("\n")
                
            if result['issues']:
                f.write("**Проблемы:**\n")
                for issue in result['issues']:
                    f.write(f"- ⚠️ {issue}\n")
                f.write("\n")
                
            if result['recommendations']:
                f.write("**Рекомендации:**\n")
                for rec in result['recommendations']:
                    f.write(f"- 💡 {rec}\n")
                f.write("\n")
                
            f.write("---\n\n")
    
    # Вывод сводки
    validator.print_summary(report)
    
    print("\n✅ Валидация завершена!")
    print("📄 Детальный отчет сохранен в: validation_report_detailed.md")


if __name__ == "__main__":
    asyncio.run(main())