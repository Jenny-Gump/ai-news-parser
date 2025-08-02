# Дополнительные конфигурации для проблемных источников

ADDITIONAL_PROBLEMATIC_SOURCES = {
    # URL были исправлены
    "fixed_urls": [
        "analytics_vidhya_developers",
        "fas_face_anti_spoofing", 
        "geekflare_business",
        "great_learning_developers",
        "raic_labs",
        "taylor_francis_online",
        "techtarget"
    ],
    
    # Источники требующие особого внимания
    "special_handling": {
        # Wired - очень медленный сайт
        "wired": {
            "timeout": 180,
            "wait_for": 15000,
            "retry_delay": 5.0
        },
        
        # Forbes - часто блокирует
        "forbes": {
            "timeout": 120,
            "user_agent_rotation": True,
            "headers": {
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
                "Cache-Control": "no-cache"
            }
        },
        
        # Bloomberg - требует cookies
        "bloomberg": {
            "timeout": 120,
            "cookies": [
                {"name": "consent", "value": "accepted"}
            ]
        }
    }
}
