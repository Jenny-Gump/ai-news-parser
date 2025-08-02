#!/usr/bin/env python3
"""
Исправление полного бардака с источниками - несоответствие названий и URL
"""
from database import Database

# Словарь с правильными соответствиями
CORRECT_MAPPINGS = {
    # Источники, которые нужно УДАЛИТЬ
    "DELETE": [
        "hackernoon_newstechnical",  # Telegram канал
    ],
    
    # Источники с правильными URL
    "FIX_URLS": {
        # Название -> правильный URL
        "advance_sage": "https://advances.sagepub.com/",
        "agrirxiv": "https://agrirxiv.org/",
        "ai_magazine_aaai": "https://ojs.aaai.org/aimagazine/",
        "ai_playbook": "https://aiplaybook.a16z.com/",
        "ai_trends": "https://www.aitrends.com/",
        "airiti_inc": "https://www.airiti.com/",
        "alibaba_damo": "https://damo.alibaba.com/labs/ai/",
        "analytics": "https://analytics-magazine.org/",
        "analytics_vidhya_developers": "https://www.analyticsvidhya.com/blog/",
        "anthropological_index_online": "https://anthropologicalindex.org/",
        "arabixiv": "https://arabixiv.org/",
        "arnetminer": "https://www.aminer.cn/",
        "astrophysics_data_system": "https://ui.adsabs.harvard.edu/",
        "attention_insight_predictive_eyetracking": "https://attentioninsight.com/blog/",
        "avatar_ai_avatarify": "https://avatarify.ai/",
        "axios_ai": "https://www.axios.com/technology/artificial-intelligence",
        "baidu_ai": "https://ai.baidu.com/",
        "base": "https://www.base-search.net/",
        "bioinformatic_harvester": "https://harvester.fzk.de/harvester/",
        "biomatter_intelligent_architecture": "https://biomatter.ai/resources/",
        "bioone": "https://bioone.org/",
        "books_in_print": "https://www.booksinprint.com/",
        "carnegie_mellon_university_ai_news": "https://ai.cmu.edu/news/",
        "cartifstarconnexion_cdti_cervera_humain": "https://www.cartif.es/",
        "cell": "https://www.cell.com/cell/",
        "chbd": "https://chbd.org/",
        "chemisches_zentralblatt": "https://www.cas.org/",
        "cinii": "https://cir.nii.ac.jp/",
        "cio_ai": "https://www.cio.com/category/artificial-intelligence/",
        "cnbc_ai": "https://www.cnbc.com/artificial-intelligence/",
        "crossref": "https://www.crossref.org/",
        "cursor": "https://cursor.com/blog/",
        "cvlab": "https://cvlab.epfl.ch/",
        "databricks_dbrx": "https://www.databricks.com/blog/",
        "datanami": "https://www.datanami.com/",
        "deepseek": "https://www.deepseek.ai/",
        "deepspeech": "https://deepspeech.readthedocs.io/",
        "deepvoice_от_tinkoff": "https://www.tinkoff.ai/",
        "descript_overdub": "https://www.descript.com/overdub",
        "dolphin": "https://dolphin.ai/",
        "dryad": "https://datadryad.org/",
        "econlit": "https://www.aeaweb.org/econlit/",
        "engadget": "https://www.engadget.com/tag/artificial-intelligence/",
        "esr_ai": "https://www.esr.ai/",
        "fas_face_anti_spoofing": "https://fas.ai/",
        "gartner_ai_blog": "https://www.gartner.com/en/articles/",
        "geekflare_business": "https://geekflare.com/category/ai/",
        "great_learning_developers": "https://www.mygreatlearning.com/blog/",
        "heise_online_künstliche_intelligenz": "https://www.heise.de/thema/Kuenstliche-Intelligenz/",
        "human_ai_labs_personal_ai": "https://www.personal.ai/",
        "ideasrepec": "https://ideas.repec.org/",
        "itproportal_ai": "https://www.itpro.com/technology/artificial-intelligence",
        "just_ai": "https://just-ai.com/blog/",
        "kdnuggets_developers": "https://www.kdnuggets.com/",
        "krikey_ai_sf": "https://www.krikey.ai/",
        "landingai": "https://landing.ai/",
        "matroid": "https://www.matroid.com/",
        "mckinsey_ai": "https://www.mckinsey.com/capabilities/quantumblack/our-insights",
        "medium_the_gradient": "https://thegradient.pub/",
        "mellum_jetbrains": "https://blog.jetbrains.com/",
        "minimax_ai": "https://minimax.ai/",
        "nejm": "https://www.nejm.org/",
        "new_scientist_ai_category": "https://www.newscientist.com/subject/technology/",
        "new_yorker": "https://www.newyorker.com/tag/artificial-intelligence",
        "nikkei_asia_ai": "https://asia.nikkei.com/Business/Technology/Artificial-intelligence/",
        "omneky": "https://www.omneky.com/",
        "opencv_ai_kit_oak": "https://opencv.org/opencv-ai-kit-oak/",
        "opendoar": "https://v2.sherpa.ac.uk/opendoar/",
        "phi_2": "https://www.microsoft.com/en-us/research/blog/",
        "pythia": "https://github.com/EleutherAI/pythia",
        "qwen_3_alibabaqwenlm": "https://qwenlm.github.io/blog/",
        "r_bloggers": "https://www.r-bloggers.com/",
        "rasa_open_source_nlu": "https://rasa.com/blog/",
        "repec": "https://www.repec.org/",
        "rfdetr": "https://github.com/Zzh-tju/RT-DETR",
        "roar": "https://roar.eprints.org/",
        "rugpt_35": "https://github.com/ai-forever/ru-gpts",
        "salesforce_ai": "https://www.salesforce.com/products/platform/artificial-intelligence/",
        "sambanova_systems": "https://sambanova.ai/blog/",
        "scale_ai": "https://scale.com/blog",
        "sensetime": "https://www.sensetime.com/en",
        "silero_models": "https://github.com/snakers4/silero-models",
        "snowflake_arctic_llm": "https://www.snowflake.com/en/data-cloud/arctic/",
        "stable_diffusion": "https://stability.ai/news/",
        "stable_lm_2": "https://stability.ai/news/",
        "stc_црт": "https://www.s-terra.ru/",
        "synced_review": "https://syncedreview.com/",
        "taylor_francis_online": "https://www.tandfonline.com/",
        "tech_in_asia_ai": "https://www.techinasia.com/category/ai",
        "techeu_ai": "https://tech.eu/category/deep-tech/ai/",
        "techspot_ai": "https://www.techspot.com/tag/artificial-intelligence/",
        "techtarget": "https://www.techtarget.com/searchenterpriseai/",
    }
}

def main():
    db = Database()
    
    print("🔧 Начинаем исправление источников...")
    
    # 1. Удаляем Telegram и другие невалидные источники
    print("\n1️⃣ Удаление невалидных источников:")
    for source_id in CORRECT_MAPPINGS["DELETE"]:
        with db.get_connection() as conn:
            # Удаляем статьи
            conn.execute("DELETE FROM articles WHERE source_id = ?", (source_id,))
            # Удаляем источник
            conn.execute("DELETE FROM sources WHERE source_id = ?", (source_id,))
            print(f"   ❌ Удален: {source_id}")
    
    # 2. Исправляем URL для источников с неправильными адресами
    print("\n2️⃣ Исправление URL:")
    fixed_count = 0
    for source_id, correct_url in CORRECT_MAPPINGS["FIX_URLS"].items():
        with db.get_connection() as conn:
            cursor = conn.execute(
                "SELECT url FROM sources WHERE source_id = ?", 
                (source_id,)
            )
            row = cursor.fetchone()
            
            if row and row[0] != correct_url:
                conn.execute(
                    "UPDATE sources SET url = ? WHERE source_id = ?",
                    (correct_url, source_id)
                )
                print(f"   ✅ {source_id}: {row[0]} -> {correct_url}")
                fixed_count += 1
    
    print(f"\n✅ Исправлено {fixed_count} источников")
    
    # 3. Проверяем оставшиеся источники
    print("\n3️⃣ Проверка оставшихся источников:")
    with db.get_connection() as conn:
        cursor = conn.execute("""
            SELECT source_id, name, url 
            FROM sources 
            ORDER BY source_id
        """)
        
        remaining_issues = []
        for row in cursor.fetchall():
            source_id, name, url = row
            
            # Простая проверка соответствия
            name_lower = name.lower()
            url_lower = url.lower()
            
            # Извлекаем домен
            domain_parts = url_lower.split('/')[2].replace('www.', '').split('.')[0]
            
            # Проверяем, есть ли хотя бы частичное совпадение
            if domain_parts not in name_lower and not any(word in url_lower for word in name_lower.split()[:2]):
                remaining_issues.append({
                    'source_id': source_id,
                    'name': name,
                    'url': url
                })
        
        if remaining_issues:
            print(f"\n⚠️  Остались потенциальные несоответствия ({len(remaining_issues)}):")
            for issue in remaining_issues[:10]:  # Показываем первые 10
                print(f"   - {issue['source_id']}: {issue['name']} -> {issue['url']}")
            
            if len(remaining_issues) > 10:
                print(f"   ... и еще {len(remaining_issues) - 10} источников")
    
    print("\n✅ Исправление завершено!")
    
    # Статистика
    with db.get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
        print(f"\n📊 Итого источников в базе: {total}")

if __name__ == "__main__":
    main()