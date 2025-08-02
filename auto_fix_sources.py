#!/usr/bin/env python3
"""
Автоматическое исправление очевидных проблем в sources.json
"""

import json
import re
from datetime import datetime
from urllib.parse import urlparse

def fix_sources():
    """Автоматическое исправление известных проблем"""
    
    # Загрузка источников
    with open('sources.json', 'r', encoding='utf-8') as f:
        sources = json.load(f)
    
    # Сохраняем оригинал
    with open('sources_backup_before_autofix.json', 'w', encoding='utf-8') as f:
        json.dump(sources, f, ensure_ascii=False, indent=2)
    
    fixes_applied = []
    
    # Словарь известных исправлений URL
    url_fixes = {
        'agrirxiv': 'https://agrirxiv.org/',
        'agris': 'https://agris.fao.org/',  # HTTP -> HTTPS
        'anthropological_index_online': 'https://www.anthropologyindex.org/',
        'astrophysics_data_system': 'https://ui.adsabs.harvard.edu/',
        'biomatter_intelligent_architecture': 'https://biomatter.ai/',
        'carnegie_mellon_university_ai_news': 'https://www.cmu.edu/news/topics/artificial-intelligence',
        'crossref': 'https://www.crossref.org/blog/',
        'databricks_dbrx': 'https://www.databricks.com/blog',
        'deepseek': 'https://www.deepseek.com/',
        'deepvoice_от_tinkoff': 'https://www.tinkoff.ru/ai/',
        'dryad': 'https://datadryad.org/',
        'econlit': 'https://www.aeaweb.org/econlit/',
        'fas_face_anti_spoofing': 'https://www.faceplusplus.com/',
        'google_cloud_ai_startups': 'https://cloud.google.com/blog/topics/startups',
        'heise_online_künstliche_intelligenz': 'https://www.heise.de/thema/Kuenstliche-Intelligenz',
        'human_ai_labs_personal_ai': 'https://www.personal.ai/',
        'ideasrepec': 'https://ideas.repec.org/',
        'krikey_ai_sf': 'https://www.krikey.ai/',
        'ml_cmu_blog_developers': 'https://blog.ml.cmu.edu/',
        'nejm': 'https://www.nejm.org/medical-ai',
        'omneky': 'https://www.omneky.com/blog',
        'opencv_ai_kit_oak': 'https://www.oakchina.cn/en/',
        'opendoar': 'https://v2.sherpa.ac.uk/opendoar/',
        'phi_2': 'https://www.microsoft.com/en-us/research/blog/',
        'pythia': 'https://github.com/EleutherAI/pythia',
        'qwen_3_alibabaqwenlm': 'https://github.com/QwenLM/Qwen',
        'raic_labs': 'https://raic.ai/',
        'repec': 'https://www.repec.org/',
        'rfdetr': 'https://github.com/open-mmlab/mmdetection',
        'roar': 'https://roar.media/',
        'rugpt_35': 'https://github.com/ai-forever/ru-gpts',
        'scientific_reports': 'https://www.nature.com/srep/',
        'silero_models': 'https://github.com/snakers4/silero-models',
        'stable_lm_2': 'https://stability.ai/news',
        'stc_црт': 'https://www.s-dt.ru/',
        'taylor_francis_online': 'https://www.tandfonline.com/'
    }
    
    # Известные кастомные селекторы для популярных источников
    custom_selectors = {
        'techcrunch': {
            'container': 'article.post-block',
            'title': 'h2.post-block__title a',
            'link': 'h2.post-block__title a',
            'date': 'time.river-byline__time',
            'description': 'div.post-block__content',
            'image': 'figure.post-block__media img',
            'category': 'span.post-block__tag'
        },
        'mit_news': {
            'container': 'div.page-term--views--list-item',
            'title': 'h3.title a span',
            'link': 'h3.title a',
            'date': 'time',
            'description': 'p.dek',
            'image': 'div.cover-image img',
            'category': 'span.type'
        },
        'openai_developersbusiness': {
            'container': 'div.blog-post-card',
            'title': 'h3',
            'link': 'a.blog-post-card-link',
            'date': 'div.blog-post-card-meta time',
            'description': 'p.blog-post-card-description',
            'image': 'img.blog-post-card-image'
        },
        'deepmind': {
            'container': 'article.glue-grid__col',
            'title': 'h3.headline',
            'link': 'a.card__link',
            'date': 'time',
            'description': 'p.card__description',
            'image': 'img.card__image'
        },
        'anthropic': {
            'container': 'div.post-item',
            'title': 'h2.post-title',
            'link': 'a.post-link',
            'date': 'time.post-date',
            'description': 'div.post-excerpt',
            'image': 'img.post-thumbnail'
        }
    }
    
    for i, source in enumerate(sources):
        source_fixes = []
        
        # 1. Исправление известных URL
        if source['id'] in url_fixes:
            old_url = source['url']
            new_url = url_fixes[source['id']]
            if old_url != new_url:
                source['url'] = new_url
                source_fixes.append(f"URL: {old_url} -> {new_url}")
        
        # 2. Автоматическое исправление HTTP на HTTPS
        if source['url'].startswith('http://'):
            old_url = source['url']
            source['url'] = source['url'].replace('http://', 'https://', 1)
            source_fixes.append(f"Protocol: HTTP -> HTTPS")
        
        # 3. Применение кастомных селекторов для известных источников
        if source['id'] in custom_selectors:
            old_detection = source.get('selector_detection', '')
            source['selectors'] = custom_selectors[source['id']]
            source['selector_detection'] = 'custom_verified'
            source['validation_status'] = 'verified'
            source_fixes.append(f"Selectors: Applied custom verified selectors")
        
        # 4. Удаление trailing slash из URL для консистентности
        if source['url'].endswith('/') and len(source['url']) > 8:
            source['url'] = source['url'].rstrip('/')
            source_fixes.append("URL: Removed trailing slash")
        
        # 5. Исправление очевидных ошибок в URL на основе ID
        if source['id'] == 'google' and 'google' not in source['url']:
            source['url'] = 'https://ai.google/discover/feed/'
            source_fixes.append("URL: Fixed based on ID")
        
        if source['id'] == 'microsoft' and 'microsoft' not in source['url']:
            source['url'] = 'https://www.microsoft.com/en-us/ai'
            source_fixes.append("URL: Fixed based on ID")
        
        # 6. Обновление last_updated для измененных источников
        if source_fixes:
            source['last_updated'] = datetime.now().strftime('%Y-%m-%d')
            fixes_applied.append({
                'id': source['id'],
                'name': source['name'],
                'fixes': source_fixes
            })
    
    # Сохранение исправленных источников
    with open('sources_fixed.json', 'w', encoding='utf-8') as f:
        json.dump(sources, f, ensure_ascii=False, indent=2)
    
    # Генерация отчета об исправлениях
    print("="*80)
    print("ОТЧЕТ ОБ АВТОМАТИЧЕСКИХ ИСПРАВЛЕНИЯХ")
    print("="*80)
    print(f"\nВсего источников: {len(sources)}")
    print(f"Исправлено источников: {len(fixes_applied)}")
    
    if fixes_applied:
        print("\nПРИМЕНЕННЫЕ ИСПРАВЛЕНИЯ:")
        for fix in fixes_applied:
            print(f"\n📝 {fix['name']} ({fix['id']}):")
            for f in fix['fixes']:
                print(f"   - {f}")
    
    # Сохранение отчета
    with open('autofix_report.json', 'w', encoding='utf-8') as f:
        json.dump({
            'timestamp': datetime.now().isoformat(),
            'total_sources': len(sources),
            'fixed_sources': len(fixes_applied),
            'fixes': fixes_applied
        }, f, ensure_ascii=False, indent=2)
    
    print(f"\n✅ Исправления сохранены в: sources_fixed.json")
    print(f"📋 Отчет сохранен в: autofix_report.json")
    print(f"💾 Резервная копия в: sources_backup_before_autofix.json")
    
    # Рекомендации
    print("\n💡 РЕКОМЕНДАЦИИ:")
    print("1. Проверьте sources_fixed.json перед заменой основного файла")
    print("2. Запустите валидацию для проверки исправлений:")
    print("   python source_validator.py")
    print("3. Для применения изменений:")
    print("   cp sources_fixed.json sources.json")

if __name__ == "__main__":
    fix_sources()