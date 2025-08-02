"""
Конфигурация неподдерживаемых Firecrawl сайтов
"""

# Список сайтов, которые больше не поддерживаются Firecrawl API
UNSUPPORTED_FIRECRAWL_SITES = {
    'meta_ai': {
        'url': 'https://ai.meta.com',
        'reason': 'This website is no longer supported, please reach out to help@firecrawl.com',
        'fallback': 'disabled',  # disabled | playwright | requests
        'last_error': '2025-07-31'
    },
    'facebook_ai': {
        'url': 'https://ai.facebook.com', 
        'reason': 'Same as Meta AI - not supported',
        'fallback': 'disabled',
        'last_error': '2025-07-31'
    }
}

# Сайты с частыми ошибками 400 - нужна проверка
PROBLEMATIC_SITES = {
    '500_startups': {
        'url': 'https://500.co/content/',
        'reason': 'Frequent 400 Bad Request errors with Extract API',
        'fallback': 'scrape_only',  # Use scrape instead of extract
        'last_error': '2025-07-31'
    }
}

def is_site_unsupported(source_id: str, url: str = None) -> dict:
    """
    Проверяет, является ли сайт неподдерживаемым
    
    Args:
        source_id: ID источника
        url: URL для проверки (опционально)
        
    Returns:
        dict: {"unsupported": bool, "config": dict}
    """
    if source_id in UNSUPPORTED_FIRECRAWL_SITES:
        return {
            "unsupported": True,
            "config": UNSUPPORTED_FIRECRAWL_SITES[source_id]
        }
    
    if source_id in PROBLEMATIC_SITES:
        return {
            "problematic": True,
            "config": PROBLEMATIC_SITES[source_id]
        }
    
    # Проверка по URL если source_id не найден
    if url:
        for site_id, config in UNSUPPORTED_FIRECRAWL_SITES.items():
            if config['url'] in url:
                return {
                    "unsupported": True,
                    "config": config
                }
                
        for site_id, config in PROBLEMATIC_SITES.items():
            if config['url'] in url:
                return {
                    "problematic": True, 
                    "config": config
                }
    
    return {"unsupported": False, "problematic": False}

def get_fallback_method(source_id: str) -> str:
    """
    Получает рекомендуемый fallback метод для источника
    
    Returns:
        str: 'disabled' | 'playwright' | 'requests' | 'scrape_only'
    """
    check_result = is_site_unsupported(source_id)
    
    if check_result.get("unsupported"):
        return check_result["config"]["fallback"]
    elif check_result.get("problematic"):
        return check_result["config"]["fallback"]
    else:
        return "firecrawl"  # Используем Firecrawl как обычно