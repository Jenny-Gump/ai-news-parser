#!/usr/bin/env python3
"""
Быстрый тест исправленного парсера - проверяем что критическая точка пройдена
"""

import asyncio
import time
from centralized_logging import CentralizedLogger, LogConfig
from firecrawl_service import FirecrawlService

async def test_single_source():
    """Тест одного источника через новый парсер"""
    
    # Инициализация логгера
    log_config = LogConfig()
    logger = CentralizedLogger(log_config, 'quick_test')
    
    logger.info("🧪 Начинаем быстрый тест исправленного парсера")
    
    # Конфигурация для тестирования
    source_config = {
        'id': 'openai',
        'name': 'OpenAI Blog',
        'url': 'https://openai.com/news/',
        'article_patterns': ['/blog/', '/news/']
    }
    
    try:
        async with FirecrawlService() as service:
            logger.info(f"📡 Тестируем источник: {source_config['name']}")
            
            start_time = time.time()
            
            # Вызываем функцию, которая раньше зависала
            result = await service.scrape_metadata(
                source_config['url'],
                source_config
            )
            
            duration = time.time() - start_time
            
            if result['success']:
                logger.info(
                    f"✅ УСПЕХ! Парсер прошёл через критическую точку",
                    duration=duration,
                    articles_found=len(result['article_links']),
                    cost=result['cost']
                )
                
                # Показать найденные статьи
                for i, article in enumerate(result['article_links'][:3], 1):
                    logger.info(f"📰 Статья {i}: {article['title']} -> {article['url']}")
                
                return True
            else:
                logger.error(f"❌ Ошибка парсинга: {result['error']}")
                return False
                
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}", exc_info=e)
        return False

async def main():
    """Главная функция теста"""
    
    print("🚀 Тестирование исправленного парсера AI News")
    print("=" * 50)
    
    success = await test_single_source()
    
    print("=" * 50)
    if success:
        print("🎉 ТЕСТ ПРОЙДЕН! Критическая ошибка зависания исправлена!")
    else:
        print("💥 ТЕСТ НЕ ПРОЙДЕН! Требуется дополнительная отладка")
    
    print("📊 Проверьте логи в logs/ai_news_parser.log для деталей")

if __name__ == "__main__":
    asyncio.run(main())