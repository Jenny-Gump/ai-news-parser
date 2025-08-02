#!/usr/bin/env python3
"""
Анализ всех CSS селекторов в AI News Parser
Создает детальный отчет по каждому источнику
"""

import json
import os
from pathlib import Path
from collections import defaultdict, Counter
import re
from typing import Dict, List, Set, Any

class SelectorAnalyzer:
    def __init__(self, mappings_dir: str = "mappings"):
        self.mappings_dir = Path(mappings_dir)
        self.sources_file = Path("sources.json")
        self.results = {
            'total_sources': 0,
            'analyzed_sources': 0,
            'problematic_sources': [],
            'selector_analysis': {},
            'selector_patterns': {},
            'recommendations': {},
            'firecrawl_compliance': {}
        }
        
    def analyze_all_sources(self):
        """Анализирует все источники и их селекторы"""
        print("🔥 Начинаю анализ всех CSS селекторов...")
        
        # Загружаем основной файл источников
        sources_data = self.load_sources()
        self.results['total_sources'] = len(sources_data.get('sources', []))
        
        # Анализируем каждый mapping файл
        for mapping_file in sorted(self.mappings_dir.glob('*.json')):
            source_id = mapping_file.stem
            try:
                self.analyze_source(source_id, mapping_file)
                self.results['analyzed_sources'] += 1
            except Exception as e:
                print(f"❌ Ошибка анализа {source_id}: {e}")
                self.results['problematic_sources'].append({
                    'source_id': source_id,
                    'error': str(e),
                    'error_type': 'analysis_error'
                })
        
        # Создаем сводную статистику
        self.create_summary_statistics()
        
        # Создаем отчет
        self.generate_report()
        
    def load_sources(self) -> Dict:
        """Загружает основной файл источников"""
        try:
            with open(self.sources_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Не удалось загрузить sources.json: {e}")
            return {'sources': []}
    
    def analyze_source(self, source_id: str, mapping_file: Path):
        """Анализирует конкретный источник"""
        print(f"📊 Анализ {source_id}...")
        
        # Загружаем mapping
        with open(mapping_file, 'r', encoding='utf-8') as f:
            mapping = json.load(f)
        
        # Инициализируем результат для источника
        source_analysis = {
            'source_id': source_id,
            'name': mapping.get('name', 'Unknown'),
            'url': mapping.get('url', 'Unknown'),
            'selectors': {},
            'selector_types': set(),
            'problems': [],
            'recommendations': [],
            'firecrawl_compatibility': 'unknown',
            'complexity_score': 0,
            'status': mapping.get('metadata', {}).get('status', 'unknown')
        }
        
        # Анализируем селекторы
        selectors = mapping.get('selectors', {})
        if not selectors:
            source_analysis['problems'].append({
                'type': 'missing_selectors',
                'severity': 'critical',
                'description': 'Отсутствуют селекторы'
            })
            source_analysis['firecrawl_compatibility'] = 'incompatible'
        else:
            source_analysis = self.analyze_selectors(source_analysis, selectors)
        
        # Анализируем дополнительные настройки
        source_analysis = self.analyze_settings(source_analysis, mapping)
        
        # Сохраняем результат
        self.results['selector_analysis'][source_id] = source_analysis
        
        # Добавляем в проблемные, если есть критические проблемы
        if any(p.get('severity') == 'critical' for p in source_analysis['problems']):
            self.results['problematic_sources'].append({
                'source_id': source_id,
                'problems': source_analysis['problems'],
                'error_type': 'selector_problems'
            })
    
    def analyze_selectors(self, source_analysis: Dict, selectors: Dict) -> Dict:
        """Анализирует CSS селекторы источника"""
        
        selector_types = ['container', 'title', 'link', 'date', 'text', 'content', 'author', 'description']
        complexity_score = 0
        
        for selector_type, selector_value in selectors.items():
            if not selector_value:
                continue
                
            source_analysis['selectors'][selector_type] = selector_value
            source_analysis['selector_types'].add(selector_type)
            
            # Анализируем каждый селектор
            selector_info = self.analyze_single_selector(selector_type, selector_value)
            
            # Добавляем к общему счету сложности
            complexity_score += selector_info['complexity']
            
            # Проверяем на проблемы
            problems = self.check_selector_problems(selector_type, selector_value, selector_info)
            source_analysis['problems'].extend(problems)
            
            # Генерируем рекомендации
            recommendations = self.generate_selector_recommendations(selector_type, selector_value, selector_info)
            source_analysis['recommendations'].extend(recommendations)
        
        source_analysis['complexity_score'] = complexity_score
        source_analysis['selector_types'] = list(source_analysis['selector_types'])
        
        # Определяем совместимость с Firecrawl
        source_analysis['firecrawl_compatibility'] = self.assess_firecrawl_compatibility(source_analysis)
        
        return source_analysis
    
    def analyze_single_selector(self, selector_type: str, selector_value: str) -> Dict:
        """Анализирует один CSS селектор"""
        
        if not isinstance(selector_value, str):
            return {
                'type': 'invalid',
                'complexity': 10,
                'parts': [],
                'attributes': [],
                'pseudo_classes': [],
                'combinators': [],
                'issues': ['not_string']
            }
        
        # Разбираем селектор на части
        parts = [s.strip() for s in selector_value.split(',')]
        
        analysis = {
            'type': selector_type,
            'raw_value': selector_value,
            'parts_count': len(parts),
            'parts': parts,
            'complexity': 0,
            'attributes': [],
            'pseudo_classes': [],
            'combinators': [],
            'class_selectors': [],
            'id_selectors': [],
            'tag_selectors': [],
            'issues': []
        }
        
        for part in parts:
            part_analysis = self.analyze_selector_part(part.strip())
            analysis['complexity'] += part_analysis['complexity']
            analysis['attributes'].extend(part_analysis['attributes'])
            analysis['pseudo_classes'].extend(part_analysis['pseudo_classes'])
            analysis['combinators'].extend(part_analysis['combinators'])
            analysis['class_selectors'].extend(part_analysis['class_selectors'])
            analysis['id_selectors'].extend(part_analysis['id_selectors'])
            analysis['tag_selectors'].extend(part_analysis['tag_selectors'])
            analysis['issues'].extend(part_analysis['issues'])
        
        # Удаляем дубликаты
        for key in ['attributes', 'pseudo_classes', 'combinators', 'class_selectors', 'id_selectors', 'tag_selectors', 'issues']:
            analysis[key] = list(set(analysis[key]))
        
        return analysis
    
    def analyze_selector_part(self, part: str) -> Dict:
        """Анализирует одну часть селектора"""
        
        analysis = {
            'complexity': 1,
            'attributes': [],
            'pseudo_classes': [],
            'combinators': [],
            'class_selectors': [],
            'id_selectors': [],
            'tag_selectors': [],
            'issues': []
        }
        
        if not part:
            analysis['issues'].append('empty_part')
            return analysis
        
        # Проверяем на комбинаторы
        combinators = [' ', '>', '+', '~']
        for combinator in combinators:
            if combinator in part and combinator != ' ' or part.count(' ') > 0:
                analysis['combinators'].append(combinator)
                analysis['complexity'] += 1
        
        # Проверяем атрибуты [attr]
        attr_matches = re.findall(r'\[([^\]]+)\]', part)
        for attr in attr_matches:
            analysis['attributes'].append(attr)
            analysis['complexity'] += 2
        
        # Проверяем псевдоклассы :pseudo
        pseudo_matches = re.findall(r':([a-zA-Z-]+)(?:\([^)]*\))?', part)
        for pseudo in pseudo_matches:
            analysis['pseudo_classes'].append(pseudo)
            analysis['complexity'] += 1
        
        # Проверяем классы .class
        class_matches = re.findall(r'\.([a-zA-Z0-9_-]+)', part)
        for cls in class_matches:
            analysis['class_selectors'].append(cls)
            analysis['complexity'] += 1
        
        # Проверяем ID #id
        id_matches = re.findall(r'#([a-zA-Z0-9_-]+)', part)
        for id_sel in id_matches:
            analysis['id_selectors'].append(id_sel)
            analysis['complexity'] += 1
        
        # Проверяем теги
        # Убираем все атрибуты, классы, ID и псевдоклассы, чтобы найти тег
        clean_part = re.sub(r'\[[^\]]*\]', '', part)
        clean_part = re.sub(r'\.[a-zA-Z0-9_-]+', '', clean_part)
        clean_part = re.sub(r'#[a-zA-Z0-9_-]+', '', clean_part)
        clean_part = re.sub(r':[a-zA-Z-]+(?:\([^)]*\))?', '', clean_part)
        clean_part = re.sub(r'[>\+~]', '', clean_part).strip()
        
        if clean_part and clean_part not in ['', '*']:
            # Разбиваем по пробелам и берем только валидные теги
            potential_tags = clean_part.split()
            for tag in potential_tags:
                if re.match(r'^[a-zA-Z][a-zA-Z0-9]*$', tag):
                    analysis['tag_selectors'].append(tag)
        
        # Проверяем на известные проблемы
        if '*' in part:
            analysis['issues'].append('universal_selector')
            analysis['complexity'] += 3
        
        if part.count('[') != part.count(']'):
            analysis['issues'].append('unmatched_brackets')
        
        if part.count('(') != part.count(')'):
            analysis['issues'].append('unmatched_parentheses')
        
        return analysis
    
    def check_selector_problems(self, selector_type: str, selector_value: str, selector_info: Dict) -> List[Dict]:
        """Проверяет селектор на проблемы"""
        problems = []
        
        # Критические проблемы
        if 'not_string' in selector_info['issues']:
            problems.append({
                'type': 'invalid_type',
                'severity': 'critical',
                'description': f"Селектор {selector_type} не является строкой",
                'selector': selector_value
            })
        
        if 'empty_part' in selector_info['issues']:
            problems.append({
                'type': 'empty_selector',
                'severity': 'critical', 
                'description': f"Пустой селектор в {selector_type}",
                'selector': selector_value
            })
        
        if 'unmatched_brackets' in selector_info['issues']:
            problems.append({
                'type': 'syntax_error',
                'severity': 'critical',
                'description': f"Несбалансированные скобки в селекторе {selector_type}",
                'selector': selector_value
            })
        
        # Предупреждения
        if selector_info['complexity'] > 10:
            problems.append({
                'type': 'high_complexity',
                'severity': 'warning',
                'description': f"Очень сложный селектор {selector_type} (сложность: {selector_info['complexity']})",
                'selector': selector_value
            })
        
        if 'universal_selector' in selector_info['issues']:
            problems.append({
                'type': 'performance_concern',
                'severity': 'warning',
                'description': f"Универсальный селектор (*) в {selector_type} может быть медленным",
                'selector': selector_value
            })
        
        # Проблемы совместимости
        if len(selector_info['parts']) > 20:
            problems.append({
                'type': 'too_many_alternatives',
                'severity': 'warning',
                'description': f"Слишком много альтернатив в селекторе {selector_type} ({len(selector_info['parts'])})",
                'selector': selector_value
            })
        
        return problems
    
    def generate_selector_recommendations(self, selector_type: str, selector_value: str, selector_info: Dict) -> List[Dict]:
        """Генерирует рекомендации для селектора"""
        recommendations = []
        
        if selector_info['complexity'] > 8:
            recommendations.append({
                'type': 'simplify',
                'priority': 'medium',
                'description': f"Упростите селектор {selector_type} для повышения производительности",
                'current': selector_value,
                'suggestion': "Используйте более простые селекторы или разбейте на несколько"
            })
        
        if len(selector_info['parts']) > 15:
            recommendations.append({
                'type': 'reduce_alternatives',
                'priority': 'low',
                'description': f"Сократите количество альтернатив в селекторе {selector_type}",
                'current': f"{len(selector_info['parts'])} альтернатив",
                'suggestion': "Оставьте только наиболее точные селекторы"
            })
        
        # Специальные рекомендации по типу селектора
        if selector_type == 'container' and not any(tag in selector_info['tag_selectors'] for tag in ['article', 'main']):
            recommendations.append({
                'type': 'semantic_improvement',
                'priority': 'low',
                'description': "Добавьте семантические теги в селектор контейнера",
                'current': selector_value,
                'suggestion': "Добавьте 'article' или 'main' в начало селектора"
            })
        
        return recommendations
    
    def analyze_settings(self, source_analysis: Dict, mapping: Dict) -> Dict:
        """Анализирует дополнительные настройки"""
        
        # Проверяем наличие метаданных
        metadata = mapping.get('metadata', {})
        if metadata:
            source_analysis['has_metadata'] = True
            source_analysis['created_at'] = metadata.get('created_at')
            source_analysis['version'] = metadata.get('version')
        else:
            source_analysis['has_metadata'] = False
            source_analysis['problems'].append({
                'type': 'missing_metadata',
                'severity': 'warning',
                'description': 'Отсутствуют метаданные'
            })
        
        # Проверяем настройки
        settings = mapping.get('settings', {})
        if settings:
            source_analysis['has_settings'] = True
            if settings.get('timeout', 0) > 120:
                source_analysis['problems'].append({
                    'type': 'high_timeout',
                    'severity': 'warning',
                    'description': f"Высокий таймаут: {settings.get('timeout')}s"
                })
        else:
            source_analysis['has_settings'] = False
        
        # Проверяем заголовки
        headers = mapping.get('headers', {})
        source_analysis['has_headers'] = bool(headers)
        
        return source_analysis
    
    def assess_firecrawl_compatibility(self, source_analysis: Dict) -> str:
        """Оценивает совместимость с Firecrawl API"""
        
        # Если есть критические проблемы - несовместим
        critical_problems = [p for p in source_analysis['problems'] if p.get('severity') == 'critical']
        if critical_problems:
            return 'incompatible'
        
        # Если есть основные селекторы - совместим
        required_selectors = {'container', 'title', 'link'}
        available_selectors = set(source_analysis['selectors'].keys())
        
        if required_selectors.issubset(available_selectors):
            # Проверяем сложность
            if source_analysis['complexity_score'] > 50:
                return 'compatible_with_issues'
            else:
                return 'compatible'
        else:
            return 'partially_compatible'
    
    def create_summary_statistics(self):
        """Создает сводную статистику"""
        
        # Статистика по типам селекторов
        selector_stats = Counter()
        complexity_stats = []
        compatibility_stats = Counter()
        
        for source_id, analysis in self.results['selector_analysis'].items():
            # Подсчет типов селекторов
            for selector_type in analysis['selector_types']:
                selector_stats[selector_type] += 1
            
            # Статистика сложности
            complexity_stats.append(analysis['complexity_score'])
            
            # Статистика совместимости
            compatibility_stats[analysis['firecrawl_compatibility']] += 1
        
        self.results['selector_patterns'] = {
            'most_common_selectors': dict(selector_stats.most_common(10)),
            'avg_complexity': sum(complexity_stats) / len(complexity_stats) if complexity_stats else 0,
            'max_complexity': max(complexity_stats) if complexity_stats else 0,
            'min_complexity': min(complexity_stats) if complexity_stats else 0,
            'compatibility_distribution': dict(compatibility_stats)
        }
    
    def generate_report(self):
        """Генерирует детальный отчет"""
        
        report_lines = []
        report_lines.append("# Детальный анализ CSS селекторов AI News Parser")
        report_lines.append("")
        report_lines.append(f"**Дата анализа:** {self.get_current_timestamp()}")
        report_lines.append("")
        
        # Общая статистика
        report_lines.append("## 📊 Общая статистика")
        report_lines.append("")
        report_lines.append(f"- **Всего источников:** {self.results['total_sources']}")
        report_lines.append(f"- **Проанализировано:** {self.results['analyzed_sources']}")
        report_lines.append(f"- **Проблемных источников:** {len(self.results['problematic_sources'])}")
        report_lines.append("")
        
        # Статистика совместимости
        compatibility_dist = self.results['selector_patterns']['compatibility_distribution']
        report_lines.append("### 🔥 Совместимость с Firecrawl")
        report_lines.append("")
        for status, count in compatibility_dist.items():
            percentage = (count / self.results['analyzed_sources']) * 100 if self.results['analyzed_sources'] > 0 else 0
            report_lines.append(f"- **{status}:** {count} ({percentage:.1f}%)")
        report_lines.append("")
        
        # Статистика селекторов
        report_lines.append("### 🎯 Наиболее используемые типы селекторов")
        report_lines.append("")
        most_common = self.results['selector_patterns']['most_common_selectors']
        for selector_type, count in most_common.items():
            percentage = (count / self.results['analyzed_sources']) * 100 if self.results['analyzed_sources'] > 0 else 0
            report_lines.append(f"- **{selector_type}:** {count} ({percentage:.1f}%)")
        report_lines.append("")
        
        # Статистика сложности
        patterns = self.results['selector_patterns']
        report_lines.append("### 📈 Статистика сложности")
        report_lines.append("")
        report_lines.append(f"- **Средняя сложность:** {patterns['avg_complexity']:.1f}")
        report_lines.append(f"- **Максимальная сложность:** {patterns['max_complexity']}")
        report_lines.append(f"- **Минимальная сложность:** {patterns['min_complexity']}")
        report_lines.append("")
        
        # Проблемные источники
        if self.results['problematic_sources']:
            report_lines.append("## ⚠️ Проблемные источники")
            report_lines.append("")
            
            # Группируем по типу проблем
            problem_groups = defaultdict(list)
            for source in self.results['problematic_sources']:
                problem_type = source.get('error_type', 'unknown')
                problem_groups[problem_type].append(source)
            
            for problem_type, sources in problem_groups.items():
                report_lines.append(f"### {problem_type}")
                report_lines.append("")
                for source in sources[:10]:  # Показываем только первые 10
                    source_id = source['source_id']
                    if 'problems' in source:
                        critical_problems = [p for p in source['problems'] if p.get('severity') == 'critical']
                        if critical_problems:
                            problem_desc = critical_problems[0]['description']
                            report_lines.append(f"- **{source_id}:** {problem_desc}")
                    else:
                        report_lines.append(f"- **{source_id}:** {source.get('error', 'Unknown error')}")
                
                if len(sources) > 10:
                    report_lines.append(f"- ... и еще {len(sources) - 10} источников")
                report_lines.append("")
        
        # Детальный анализ каждого источника
        report_lines.append("## 📋 Детальный анализ источников")
        report_lines.append("")
        
        # Сортируем источники по сложности (сначала самые проблемные)
        sorted_sources = sorted(
            self.results['selector_analysis'].items(),
            key=lambda x: (len([p for p in x[1]['problems'] if p.get('severity') == 'critical']), x[1]['complexity_score']),
            reverse=True
        )
        
        for source_id, analysis in sorted_sources:
            self.add_source_to_report(report_lines, source_id, analysis)
        
        # Сохраняем отчет
        report_content = "\n".join(report_lines)
        report_file = Path("SELECTOR_ANALYSIS_REPORT.md")
        
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        print(f"✅ Отчет сохранен в {report_file}")
        
        # Сохраняем JSON с детальными данными
        json_file = Path("selector_analysis_data.json")
        with open(json_file, 'w', encoding='utf-8') as f:
            # Конвертируем sets в lists для JSON
            json_data = self.prepare_for_json(self.results)
            json.dump(json_data, f, indent=2, ensure_ascii=False)
        
        print(f"✅ Детальные данные сохранены в {json_file}")
    
    def add_source_to_report(self, report_lines: List[str], source_id: str, analysis: Dict):
        """Добавляет анализ источника в отчет"""
        
        report_lines.append(f"### {analysis['name']} ({source_id})")
        report_lines.append("")
        report_lines.append(f"**URL:** {analysis['url']}")
        report_lines.append(f"**Статус:** {analysis['status']}")
        report_lines.append(f"**Совместимость с Firecrawl:** {analysis['firecrawl_compatibility']}")
        report_lines.append(f"**Сложность:** {analysis['complexity_score']}")
        report_lines.append("")
        
        # Селекторы
        if analysis['selectors']:
            report_lines.append("**Текущие селекторы:**")
            for selector_type, selector_value in analysis['selectors'].items():
                # Обрезаем длинные селекторы
                display_value = selector_value[:100] + "..." if len(selector_value) > 100 else selector_value
                report_lines.append(f"- `{selector_type}`: {display_value}")
            report_lines.append("")
        
        # Проблемы
        if analysis['problems']:
            report_lines.append("**Проблемы:**")
            for problem in analysis['problems']:
                severity_emoji = "🔴" if problem['severity'] == 'critical' else "🟡"
                report_lines.append(f"- {severity_emoji} {problem['description']}")
            report_lines.append("")
        
        # Рекомендации
        if analysis['recommendations']:
            report_lines.append("**Рекомендации:**")
            for rec in analysis['recommendations'][:3]:  # Показываем только первые 3
                priority_emoji = "🔥" if rec['priority'] == 'high' else "⚠️" if rec['priority'] == 'medium' else "💡"
                report_lines.append(f"- {priority_emoji} {rec['description']}")
            report_lines.append("")
        
        report_lines.append("---")
        report_lines.append("")
    
    def prepare_for_json(self, data):
        """Подготавливает данные для JSON (конвертирует sets в lists)"""
        if isinstance(data, dict):
            return {k: self.prepare_for_json(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self.prepare_for_json(item) for item in data]
        elif isinstance(data, set):
            return list(data)
        else:
            return data
    
    def get_current_timestamp(self) -> str:
        """Возвращает текущую временную метку"""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def main():
    """Основная функция"""
    analyzer = SelectorAnalyzer()
    analyzer.analyze_all_sources()
    
    print("\n🎉 Анализ завершен!")
    print(f"📊 Проанализировано: {analyzer.results['analyzed_sources']} источников")
    print(f"⚠️ Проблемных: {len(analyzer.results['problematic_sources'])}")
    
    # Выводим краткую статистику совместимости
    compatibility_dist = analyzer.results['selector_patterns']['compatibility_distribution']
    print("\n🔥 Совместимость с Firecrawl:")
    for status, count in compatibility_dist.items():
        percentage = (count / analyzer.results['analyzed_sources']) * 100
        print(f"  {status}: {count} ({percentage:.1f}%)")


if __name__ == "__main__":
    main()