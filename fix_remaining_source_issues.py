#!/usr/bin/env python3
"""
Исправление оставшихся проблем с источниками
"""
from database import Database

# Правильные URL для источников с неправильными адресами
URL_FIXES = {
    # Analytics Vidhya указывает на AMiner (китайский сайт)
    "analytics_vidhya_developers": "https://www.analyticsvidhya.com/blog/",
    
    # FAS указывает на какой-то блог на WordPress
    "fas_face_anti_spoofing": "https://github.com/topics/face-anti-spoofing",
    
    # Geekflare указывает на Huawei Cloud
    "geekflare_business": "https://geekflare.com/category/ai/",
    
    # Great Learning указывает на iFlytek (китайский сайт)
    "great_learning_developers": "https://www.mygreatlearning.com/blog/artificial-intelligence/",
    
    # RAIC Labs указывает на Synced Review
    "raic_labs": "https://raiclabs.com/blog/",
    
    # Taylor & Francis указывает на Wired
    "taylor_francis_online": "https://www.tandfonline.com/topics/artificial-intelligence",
    
    # TechTarget указывает на Zhipu (китайский сайт)
    "techtarget": "https://www.techtarget.com/searchenterpriseai/",
    
    # Другие потенциально проблемные
    "aminer": "https://www.aminer.cn/",  # Это правильный URL для AMiner
    "zhipu_ai": "https://www.zhipu.ai/",  # Это правильный URL для Zhipu
    "iflytek": "https://www.iflytek.com/en/",  # Это правильный URL для iFlytek
}

def main():
    db = Database()
    
    print("🔧 Исправление оставшихся проблем с источниками...")
    
    # 1. Исправляем URL
    print("\n1️⃣ Исправление URL:")
    for source_id, correct_url in URL_FIXES.items():
        with db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT url FROM sources WHERE source_id = ?", 
                (source_id,)
            )
            row = cursor.fetchone()
            
            if row:
                old_url = row[0]
                if old_url != correct_url:
                    conn.execute(
                        "UPDATE sources SET url = ?, last_error = NULL WHERE source_id = ?",
                        (correct_url, source_id)
                    )
                    print(f"   ✅ {source_id}: {old_url} -> {correct_url}")
                else:
                    print(f"   ℹ️  {source_id}: URL уже правильный")
    
    # 2. Проверяем источники с китайскими URL
    print("\n2️⃣ Проверка китайских источников:")
    chinese_domains = ['.cn/', 'baidu', 'alibaba', 'tencent', 'huawei', 'zhipu', 'iflytek', 'aminer']
    
    with db.get_connection() as conn:
        cursor = conn.execute("SELECT source_id, name, url FROM sources")
        chinese_sources = []
        
        for row in cursor.fetchall():
            source_id, name, url = row
            if any(domain in url.lower() for domain in chinese_domains):
                chinese_sources.append({
                    'source_id': source_id,
                    'name': name,
                    'url': url
                })
        
        print(f"Найдено {len(chinese_sources)} китайских источников:")
        for source in chinese_sources[:10]:
            print(f"   - {source['source_id']}: {source['name']} -> {source['url']}")
    
    # 3. Удаляем hackernoon_newstechnical (Telegram)
    print("\n3️⃣ Удаление оставшихся невалидных источников:")
    invalid_sources = ["hackernoon_newstechnical"]  # Telegram канал
    
    for source_id in invalid_sources:
        with db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT name, url FROM sources WHERE source_id = ?",
                (source_id,)
            )
            row = cursor.fetchone()
            
            if row:
                name, url = row
                print(f"   ❌ Удаляем: {source_id} ({name}) -> {url}")
                conn.execute("DELETE FROM articles WHERE source_id = ?", (source_id,))
                conn.execute("DELETE FROM sources WHERE source_id = ?", (source_id,))
    
    # 4. Создаем специальную конфигурацию для китайских и проблемных сайтов
    print("\n4️⃣ Создание конфигурации для проблемных источников:")
    
    problematic_configs = """# Дополнительные конфигурации для проблемных источников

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
"""
    
    with open("additional_problematic_configs.py", "w", encoding="utf-8") as f:
        f.write(problematic_configs)
    
    print("✅ Создан файл additional_problematic_configs.py")
    
    # 5. Статистика
    print("\n📊 Итоговая статистика:")
    with db.get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
        with_errors = conn.execute("SELECT COUNT(*) FROM sources WHERE last_error IS NOT NULL").fetchone()[0]
        chinese = conn.execute("""
            SELECT COUNT(*) FROM sources 
            WHERE url LIKE '%.cn/%' 
               OR url LIKE '%baidu%' 
               OR url LIKE '%alibaba%' 
               OR url LIKE '%tencent%'
               OR url LIKE '%huawei%'
               OR url LIKE '%zhipu%'
               OR url LIKE '%iflytek%'
        """).fetchone()[0]
        
        print(f"- Всего источников: {total}")
        print(f"- Источников с ошибками: {with_errors}")
        print(f"- Китайских источников: {chinese}")
    
    print("\n✅ Исправление завершено!")

if __name__ == "__main__":
    main()