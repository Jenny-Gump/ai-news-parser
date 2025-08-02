#!/usr/bin/env python3
"""
Обновление настроек Firecrawl для плана 100k кредитов
"""
import fileinput
import sys

def update_firecrawl_settings():
    """Обновляет настройки в firecrawl_service.py"""
    
    print("🔧 Обновление настроек Firecrawl для плана 100k кредитов/месяц...")
    
    # Файл для обновления
    file_path = "firecrawl_service.py"
    
    # Изменения
    replacements = {
        # Обновляем дневной лимит: 100k / 30 дней = 3333 в день
        "self.daily_limit = 16_666  # Growth plan: 500k/30 days": 
        "self.daily_limit = 3_333  # Plan: 100k/30 days",
        
        # Увеличиваем rate limit с учетом 50 concurrent browsers
        "self.requests_per_minute = 100  # Conservative rate limit": 
        "self.requests_per_minute = 500  # 50 concurrent browsers",
        
        # Увеличиваем общий таймаут для проблемных сайтов
        "timeout=aiohttp.ClientTimeout(total=60)":
        "timeout=aiohttp.ClientTimeout(total=120, connect=30, sock_read=90)",
        
        # Увеличиваем retry delay для 502 ошибок
        "self.retry_delay = 1.0  # seconds":
        "self.retry_delay = 2.0  # seconds - increased for server errors",
        
        # Добавляем больше попыток для проблемных сайтов
        "self.max_retries = 3":
        "self.max_retries = 5  # increased for problematic sites"
    }
    
    # Применяем изменения
    changes_made = 0
    with fileinput.FileInput(file_path, inplace=True, backup='.bak') as file:
        for line in file:
            modified = False
            for old_text, new_text in replacements.items():
                if old_text in line:
                    line = line.replace(old_text, new_text)
                    changes_made += 1
                    modified = True
                    break
            print(line, end='')
    
    print(f"✅ Обновлено {changes_made} настроек")
    
    # Создаем файл с конфигурацией для проблемных источников
    problematic_sources_config = """# Конфигурация для проблемных источников
PROBLEMATIC_SOURCES = {
    # Китайские сайты - требуют больше времени
    "chinese_sites": {
        "pattern": ["zhipu", "iflytek", "aminer", "baidu", "alibaba", "tencent"],
        "timeout": 180,  # 3 минуты
        "retry_delay": 5.0
    },
    
    # JavaScript-heavy сайты
    "js_heavy": {
        "pattern": ["wired", "verge", "bloomberg", "forbes"],
        "timeout": 120,
        "wait_for": 10000  # 10 секунд ожидания JS
    },
    
    # Сайты с частыми 403/блокировками
    "blocked_sites": {
        "pattern": ["reuters", "wsj", "ft", "economist"],
        "use_proxy": True,
        "user_agent_rotation": True
    },
    
    # Сайты с SSL проблемами
    "ssl_issues": {
        "pattern": ["techtarget"],
        "verify_ssl": False
    }
}

def get_source_config(source_id: str) -> dict:
    \"\"\"Возвращает специальную конфигурацию для проблемного источника\"\"\"
    for category, config in PROBLEMATIC_SOURCES.items():
        for pattern in config["pattern"]:
            if pattern in source_id.lower():
                return config
    return {}
"""
    
    with open("problematic_sources_config.py", "w", encoding="utf-8") as f:
        f.write(problematic_sources_config)
    
    print("✅ Создан файл problematic_sources_config.py")
    
    # Обновляем firecrawl_adapter.py для использования новых настроек
    print("\n📝 Создаем патч для firecrawl_adapter.py...")
    
    adapter_patch = '''
# Добавить в начало файла:
from problematic_sources_config import get_source_config

# Обновить метод convert_mapping_to_firecrawl:
def convert_mapping_to_firecrawl(self, source_id: str) -> dict:
    """Конвертирует маппинг в формат Firecrawl с учетом проблемных источников"""
    
    # Получаем базовую конфигурацию
    config = self._get_base_config(source_id)
    
    # Применяем специальные настройки для проблемных источников
    special_config = get_source_config(source_id)
    if special_config:
        if 'timeout' in special_config:
            config['timeout'] = special_config['timeout'] * 1000  # в миллисекунды
        if 'wait_for' in special_config:
            config['waitFor'] = special_config['wait_for']
        if 'user_agent_rotation' in special_config:
            config['headers'] = {
                'User-Agent': self._get_random_user_agent()
            }
    
    return config

def _get_random_user_agent(self) -> str:
    """Возвращает случайный User-Agent"""
    agents = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36'
    ]
    import random
    return random.choice(agents)
'''
    
    with open("firecrawl_adapter_patch.txt", "w", encoding="utf-8") as f:
        f.write(adapter_patch)
    
    print("✅ Создан патч firecrawl_adapter_patch.txt")
    
    print("\n🎯 Итоговые изменения:")
    print("1. Rate limit увеличен до 500 запросов/минуту (50 concurrent)")
    print("2. Таймауты увеличены до 120 секунд (180 для китайских сайтов)")
    print("3. Retry увеличены до 5 попыток с задержкой 2 секунды")
    print("4. Создана конфигурация для проблемных источников")
    print("\n⚠️  Не забудьте применить патч к firecrawl_adapter.py!")

if __name__ == "__main__":
    update_firecrawl_settings()