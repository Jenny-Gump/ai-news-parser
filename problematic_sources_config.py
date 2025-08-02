# Конфигурация для проблемных источников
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
    """Возвращает специальную конфигурацию для проблемного источника"""
    for category, config in PROBLEMATIC_SOURCES.items():
        for pattern in config["pattern"]:
            if pattern in source_id.lower():
                return config
    return {}
