#!/usr/bin/env python3
"""
AI News Parser - Главный модуль приложения
Система для парсинга новостей об искусственном интеллекте
Двухфазный RSS подход: Discovery + Content Parsing
"""
import argparse
import sys
import time
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from centralized_logging import get_logger, LogContext, configure_logging
from database import Database
from config import Config

# Optional monitoring (graceful fallback if not available)
try:
    from monitoring.integration import MonitoringIntegration
    MONITORING_AVAILABLE = True
except ImportError as e:
    # Logger not available yet, use fallback
    MonitoringIntegration = None
    MONITORING_AVAILABLE = False


def parse_arguments():
    """Парсит аргументы командной строки"""
    parser = argparse.ArgumentParser(
        description='AI News Parser - двухфазная система парсинга новостей об ИИ',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:

🔄 ДВУХФАЗНЫЙ RSS ПАРСИНГ (рекомендуемый способ):
  python main.py --rss-full                        # Полный цикл (Discovery + Parsing)
  python main.py --rss-discover                    # Phase 1: поиск новых статей
  python main.py --parse-pending                   # Phase 2: парсинг pending статей
  python main.py --parse-pending --content-limit 20 # Парсинг 20 pending статей
  python main.py --rss-discover --rss-discover-limit 10 # Discovery для 10 источников

📰 УСТАРЕВШИЕ КОМАНДЫ (перенаправляются на двухфазный подход):
  python main.py --parse                           # → --rss-full
  python main.py --crawl                           # → --rss-full
  python main.py --rss-scrape                      # → --rss-full
  python main.py --unified                         # → --rss-full
  python main.py --source techcrunch               # → --rss-full для одного источника
  
📊 УПРАВЛЕНИЕ:
  python main.py --list-sources                    # Список источников
  python main.py --stats                           # Статистика
  python main.py --cleanup                         # Очистка старых статей

📸 МЕДИА-ОБРАБОТКА (v5.1.0):
  python main.py --rss-full --content-limit 10     # Полный цикл с медиа
  python main.py --media-only --content-limit 20   # Только медиа для существующих статей
  python main.py --media-stats                     # Статистика медиа
  python main.py --media-cleanup --days 30         # Очистка медиа старше 30 дней

🚀 Рекомендуемый способ: python main.py --rss-full
        """
    )
    
    # Режимы работы
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        '--run-once',
        action='store_true',
        help='Выполнить однократный полный цикл парсинга'
    )
    mode_group.add_argument(
        '--scheduler',
        action='store_true',
        help='Запустить планировщик (парсинг в 8:00 и 20:00)'
    )
    mode_group.add_argument(
        '--continuous',
        action='store_true',
        help='Непрерывный парсинг с интервалом (по умолчанию 30 минут)'
    )
    
    # Дополнительные опции
    parser.add_argument(
        '--interval',
        type=int,
        default=30,
        help='Интервал в минутах для непрерывного режима (по умолчанию: 30)'
    )
    parser.add_argument(
        '--source',
        type=str,
        help='Парсить только указанный источник (по ID) - перенаправляется на --rss-full'
    )
    parser.add_argument(
        '--list-sources',
        action='store_true',
        help='Показать список всех источников'
    )
    parser.add_argument(
        '--stats',
        action='store_true',
        help='Показать статистику по статьям и источникам'
    )
    parser.add_argument(
        '--cleanup',
        action='store_true',
        help='Очистить старые статьи (старше 30 дней)'
    )
    parser.add_argument(
        '--days',
        type=int,
        default=30,
        help='Количество дней для очистки (по умолчанию: 30)'
    )
    
    # Двухфазный RSS парсинг
    parser.add_argument(
        '--rss-discover',
        action='store_true',
        help='Phase 1: Discover new articles from RSS feeds (saves as pending)'
    )
    parser.add_argument(
        '--rss-discover-limit',
        type=int,
        help='Limit number of RSS sources to process'
    )
    parser.add_argument(
        '--parse-pending',
        action='store_true',
        help='Phase 2: Parse content for pending articles using Firecrawl Scrape API'
    )
    parser.add_argument(
        '--content-limit',
        type=int,
        default=50,
        help='Max number of pending articles to parse (default: 50)'
    )
    parser.add_argument(
        '--rss-full',
        action='store_true',
        help='Run full RSS cycle: discovery + content parsing'
    )
    parser.add_argument(
        '--days-back',
        type=int, 
        default=7,
        help='Filter articles newer than N days (default: 7)'
    )
    
    # Медиа-обработка (v5.1.0)
    parser.add_argument(
        '--media-only',
        action='store_true',
        help='Parse media for articles that already have content but no media processed'
    )
    parser.add_argument(
        '--media-cleanup',
        action='store_true',
        help='Clean up old media files (use with --days for custom age limit)'
    )
    parser.add_argument(
        '--media-stats',
        action='store_true',
        help='Show media processing statistics'
    )
    
    # Устаревшие команды (для совместимости)
    parser.add_argument(
        '--parse',
        action='store_true',
        help='УСТАРЕЛО: Перенаправляется на --rss-full'
    )
    parser.add_argument(
        '--parse-limit',
        type=int,
        help='УСТАРЕЛО: Игнорируется'
    )
    parser.add_argument(
        '--crawl',
        action='store_true',
        help='УСТАРЕЛО: Перенаправляется на --rss-full'
    )
    parser.add_argument(
        '--crawl-limit',
        type=int,
        help='УСТАРЕЛО: Игнорируется'
    )
    parser.add_argument(
        '--crawl-source',
        type=str,
        help='УСТАРЕЛО: Игнорируется'
    )
    parser.add_argument(
        '--rss-scrape',
        action='store_true',
        help='УСТАРЕЛО: Перенаправляется на --rss-full'
    )
    parser.add_argument(
        '--rss-source',
        type=str,
        help='УСТАРЕЛО: Игнорируется'
    )
    parser.add_argument(
        '--max-concurrent',
        type=int,
        help='УСТАРЕЛО: Игнорируется'
    )
    parser.add_argument(
        '--unified',
        action='store_true',
        help='УСТАРЕЛО: Перенаправляется на --rss-full'
    )
    parser.add_argument(
        '--scraping-limit',
        type=int,
        help='УСТАРЕЛО: Игнорируется'
    )
    parser.add_argument(
        '--complete-pipeline',
        action='store_true',
        help='УСТАРЕЛО: Перенаправляется на --rss-full'
    )
    parser.add_argument(
        '--disable-dedup',
        action='store_true',
        help='УСТАРЕЛО: Игнорируется'
    )
    parser.add_argument(
        '--disable-full-content',
        action='store_true',
        help='УСТАРЕЛО: Игнорируется'
    )
    parser.add_argument(
        '--disable-media',
        action='store_true',
        help='УСТАРЕЛО: Игнорируется'
    )
    parser.add_argument(
        '--dedup-batch-size',
        type=int,
        help='УСТАРЕЛО: Игнорируется'
    )
    parser.add_argument(
        '--firecrawl',
        action='store_true',
        help='УСТАРЕЛО: Игнорируется'
    )

    return parser.parse_args()


def run_rss_full_cycle(days_back=7, content_limit=50):
    """Запускает полный цикл RSS парсинга: Discovery + Content Parsing"""
    logger = get_logger('ai_news_parser.main')
    
    try:
        import asyncio
        
        # Phase 1: RSS Discovery
        logger.info("🔍 Запуск Phase 1: RSS Discovery")
        from rss_discovery_service import RssDiscoveryService
        
        discovery_service = RssDiscoveryService()
        discovery_stats = asyncio.run(discovery_service.discover_from_sources())
        
        logger.info(f"✅ Phase 1 завершена: найдено {discovery_stats.get('articles_discovered', 0)} статей")
        
        # Phase 2: Content Parsing
        logger.info("⚡ Запуск Phase 2: Content Parsing")
        from async_content_parser import AsyncContentParser
        
        async def run_content_parsing_batch():
            parser = AsyncContentParser()
            return await parser.parse_pending_articles(limit=content_limit)
        
        # Обрабатываем ВСЕ pending статьи порциями
        total_processed = 0
        total_completed = 0
        total_failed = 0
        batch_num = 0
        
        while True:
            batch_num += 1
            logger.info(f"📦 Обработка порции #{batch_num} (до {content_limit} статей)")
            
            content_stats = asyncio.run(run_content_parsing_batch())
            
            if content_stats['articles_processed'] == 0:
                logger.info("✅ Все pending статьи обработаны")
                break
            
            total_processed += content_stats['articles_processed']
            total_completed += content_stats['articles_completed']
            total_failed += content_stats['articles_failed']
            
            logger.info(f"  • Обработано в порции: {content_stats['articles_processed']}")
            logger.info(f"  • Успешно: {content_stats['articles_completed']}")
            logger.info(f"  • Неудачно: {content_stats['articles_failed']}")
            logger.info(f"  • Всего обработано: {total_processed}")
        
        logger.info(f"✅ Phase 2 завершена: обработано {total_completed} статей из {total_processed}")
        
        # Combined results
        total_stats = {
            'phase1_articles': discovery_stats.get('articles_discovered', 0),
            'phase2_processed': total_processed,
            'phase2_completed': total_completed,
            'phase2_failed': total_failed,
            'success_rate': (total_completed / total_processed * 100) if total_processed > 0 else 0
        }
        
        return total_stats
        
    except Exception as e:
        logger.error(f"Ошибка в полном цикле RSS парсинга: {e}", exc_info=True)
        return {
            'phase1_articles': 0,
            'phase2_processed': 0,
            'phase2_completed': 0,
            'phase2_failed': 0,
            'success_rate': 0
        }


def main():
    """Главная функция приложения"""
    configure_logging()
    logger = get_logger('ai_news_parser.main')
    
    # Initialize monitoring if available
    monitoring = None
    if MONITORING_AVAILABLE:
        try:
            monitoring = MonitoringIntegration()
            logger.info("Monitoring system initialized")
        except Exception as e:
            logger.warning(f"Failed to initialize monitoring: {e}")
            monitoring = None
    else:
        logger.info("Monitoring system not available (continuing without monitoring)")
    
    args = parse_arguments()
    
    # Log startup info
    logger.info(
        "AI News Parser started",
        command=f"main.py {' '.join(sys.argv[1:])}",
        parsed_args=vars(args)
    )
    
    try:
        # Управление базой данных
        if args.list_sources:
            from database import Database
            db = Database()
            sources = db.get_sources(active_only=False)
            
            print("\n📰 Список источников RSS:")
            print("-" * 60)
            for source in sources:
                status = "✅" if source.get('has_rss') else "❌"
                last_parsed = source.get('last_parsed', 'Никогда')
                print(f"{status} {source['source_id']:<20} | {source['name']:<30} | {last_parsed}")
            print(f"\nВсего источников: {len(sources)}")
            return
        
        if args.stats:
            from database import Database
            db = Database()
            stats = db.get_stats()
            
            print(f"\n📊 Статистика базы данных:")
            print(f"  📰 Всего статей: {stats['total_articles']}")
            print(f"  📡 RSS источников: {stats['total_sources']}")
            print(f"  ✅ Завершенных статей: {stats.get('completed_articles', 'N/A')}")
            print(f"  ⏳ Ожидающих статей: {stats.get('pending_articles', 'N/A')}")
            return
        
        if args.cleanup:
            from database import Database
            db = Database()
            deleted_count = db.cleanup_old_articles(days=args.days)
            
            logger.info(f"🧹 Очистка завершена: удалено {deleted_count} статей старше {args.days} дней")
            return
        
        # Медиа-обработка v5.1.0
        if args.media_stats:
            try:
                from async_media_processor import AsyncMediaProcessor
                processor = AsyncMediaProcessor()
                stats = processor.get_media_stats()
                
                print(f"\n📸 Статистика медиа-обработки:")
                print(f"  🖼️  Всего медиа: {stats.get('total_media', 0)}")
                print(f"  💾 Загружено файлов: {stats.get('downloaded_files', 0)}")
                print(f"  🖼️  Изображений: {stats.get('images', 0)}")
                print(f"  🎥 Видео: {stats.get('videos', 0)}")
                print(f"  📺 Video embeds: {stats.get('video_embeds', 0)}")
                print(f"  💽 Размер хранилища: {stats.get('total_size_mb', 0)} MB")
                print(f"  ❌ Проблемных доменов: {stats.get('failed_domains', 0)}")
                return
            except ImportError:
                logger.error("Медиа-процессор недоступен")
                return
        
        if args.media_cleanup:
            try:
                from async_media_processor import AsyncMediaProcessor
                import asyncio
                
                async def cleanup_media():
                    processor = AsyncMediaProcessor()
                    return await processor.cleanup_old_media(days=args.days)
                
                logger.info(f"🧹 Запуск очистки медиа старше {args.days} дней...")
                cleanup_stats = asyncio.run(cleanup_media())
                
                if cleanup_stats.get('success'):
                    freed_mb = cleanup_stats.get('freed_space_bytes', 0) / (1024 * 1024)
                    logger.info(f"✅ Очистка медиа завершена: удалено {cleanup_stats.get('deleted_files', 0)} файлов, освобождено {freed_mb:.2f} MB")
                else:
                    logger.error(f"❌ Ошибка очистки медиа: {cleanup_stats.get('error', 'Unknown error')}")
                return
            except ImportError:
                logger.error("Медиа-процессор недоступен")
                return
        
        if args.media_only:
            try:
                from async_media_processor import AsyncMediaProcessor
                import asyncio
                from database import Database
                
                async def process_media_only():
                    # Получаем статьи с контентом но без медиа
                    db = Database()
                    with db.get_connection() as conn:
                        cursor = conn.cursor()
                        cursor.execute("""
                            SELECT article_id, url, source_id, content 
                            FROM articles 
                            WHERE content_status = 'completed' 
                            AND (media_count = 0 OR media_count IS NULL)
                            AND content IS NOT NULL
                            LIMIT ?
                        """, (args.content_limit,))
                        
                        articles = cursor.fetchall()
                    
                    if not articles:
                        logger.info("📸 Нет статей для медиа-обработки")
                        return {'processed': 0}
                    
                    logger.info(f"📸 Найдено {len(articles)} статей для медиа-обработки")
                    
                    processor = AsyncMediaProcessor()
                    processed_count = 0
                    total_media = 0
                    
                    for article_id, url, source_id, content in articles:
                        try:
                            logger.info(f"📸 Обработка медиа для статьи {article_id}")
                            stats = await processor.process_article_media(
                                article_id=article_id,
                                content=content,
                                html="",  # HTML не сохраняется в БД
                                base_url=url,
                                source_id=source_id
                            )
                            
                            if stats.get('success'):
                                processed_count += 1
                                total_media += stats.get('media_downloaded', 0)
                                logger.info(f"✅ Медиа обработано: {stats.get('media_downloaded', 0)} файлов")
                            else:
                                logger.warning(f"⚠️  Ошибка обработки медиа для {article_id}")
                                
                        except Exception as e:
                            logger.error(f"❌ Ошибка медиа-обработки для {article_id}: {e}")
                    
                    return {'processed': processed_count, 'total_media': total_media}
                
                logger.info("📸 Запуск медиа-обработки для существующих статей...")
                media_stats = asyncio.run(process_media_only())
                
                logger.info(f"✅ Медиа-обработка завершена:")
                logger.info(f"  📰 Обработано статей: {media_stats.get('processed', 0)}")
                logger.info(f"  🖼️  Загружено медиа: {media_stats.get('total_media', 0)}")
                return
            except ImportError:
                logger.error("Медиа-процессор недоступен")
                return
        
        # Двухфазный RSS парсинг
        if args.rss_discover:
            logger.info("🔍 Запуск RSS Discovery (Phase 1)")
            from rss_discovery_service import RssDiscoveryService
            
            discovery_service = RssDiscoveryService()
            import asyncio
            stats = asyncio.run(discovery_service.discover_from_sources())
            
            logger.info(f"\n📊 Результаты RSS Discovery:")
            logger.info(f"  • Обработано источников: {stats['sources_processed']}")
            logger.info(f"  • Найдено статей: {stats['articles_discovered']}")
            logger.info(f"  • Сохранено в pending: {stats['articles_saved']}")
            logger.info(f"\n✅ RSS Discovery завершен!")
            return
        
        if args.parse_pending:
            logger.info("⚡ Запуск Async Content Parser (Phase 2)")
            from async_content_parser import AsyncContentParser
            import asyncio
            
            async def run_content_parser():
                parser = AsyncContentParser()
                return await parser.parse_pending_articles(limit=args.content_limit)
            
            stats = asyncio.run(run_content_parser())
            
            logger.info(f"\n📊 Результаты парсинга контента:")
            logger.info(f"  • Обработано статей: {stats['articles_processed']}")
            logger.info(f"  • Успешно распарсено: {stats['articles_completed']}")
            logger.info(f"  • Неудачно: {stats['articles_failed']}")
            logger.info(f"  • Повторных попыток: {stats['articles_retried']}")
            logger.info(f"  • Время выполнения: {stats['duration']:.2f} сек")
            logger.info(f"  • Успешность: {(stats['articles_completed']/stats['articles_processed']*100):.1f}%")
            logger.info(f"\n✅ Content Parsing завершен!")
            return
        
        if args.rss_full:
            logger.info("🚀 Запуск полного RSS цикла (Discovery + Content Parsing)")
            stats = run_rss_full_cycle(days_back=args.days_back, content_limit=args.content_limit)
            
            logger.info(f"\n📊 Результаты полного RSS цикла:")
            logger.info(f"  • Phase 1 - найдено статей: {stats['phase1_articles']}")
            logger.info(f"  • Phase 2 - обработано: {stats['phase2_processed']}")
            logger.info(f"  • Phase 2 - завершено: {stats['phase2_completed']}")
            logger.info(f"  • Phase 2 - неудачно: {stats['phase2_failed']}")
            logger.info(f"  • Общая успешность: {stats['success_rate']:.1f}%")
            logger.info(f"\n✅ Полный RSS цикл завершен!")
            return
        
        # Устаревшие команды (перенаправление)
        if args.parse or args.crawl or args.rss_scrape or args.unified or args.complete_pipeline:
            deprecated_cmd = []
            if args.parse: deprecated_cmd.append("--parse")
            if args.crawl: deprecated_cmd.append("--crawl")
            if args.rss_scrape: deprecated_cmd.append("--rss-scrape")
            if args.unified: deprecated_cmd.append("--unified")
            if args.complete_pipeline: deprecated_cmd.append("--complete-pipeline")
            
            logger.warning(f"⚠️  Команда {' '.join(deprecated_cmd)} устарела!")
            logger.info("🔄 Перенаправляется на --rss-full (двухфазный подход)")
            logger.info("ℹ️  Используйте --rss-full для будущих запусков")
            
            stats = run_rss_full_cycle(days_back=args.days_back)
            logger.info(f"\n✅ Завершено: {stats['phase2_completed']} статей обработано")
            return
        
        if args.source:
            logger.warning("⚠️  Опция --source устарела!")
            logger.info("🔄 Запускается полный RSS цикл для всех источников")
            logger.info("ℹ️  Фильтрация по источникам больше не поддерживается")
            
            stats = run_rss_full_cycle()
            logger.info(f"\n✅ Завершено: {stats['phase2_completed']} статей обработано")
            return
        
        # Основные режимы работы
        if args.run_once:
            logger.info("Запуск однократного полного RSS цикла...")
            try:
                stats = run_rss_full_cycle()
                logger.info(f"\n✅ Парсинг завершен: {stats['phase2_completed']} статей")
            except Exception as e:
                logger.error(
                    f"Run once execution failed: {e}",
                    exc_info=e,
                    operation='run_once'
                )
            
        elif args.continuous:
            logger.info(f"Запуск непрерывного парсинга с интервалом {args.interval} минут...")
            
            while True:
                try:
                    logger.info(f"\n{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - Запуск RSS цикла...")
                    
                    stats = run_rss_full_cycle()
                    logger.info(f"✅ Завершено: {stats['phase2_completed']} статей")
                    
                    logger.info(f"⏰ Ожидание {args.interval} минут до следующего запуска...")
                    time.sleep(args.interval * 60)
                    
                except KeyboardInterrupt:
                    logger.info("❌ Остановка по запросу пользователя")
                    break
                except Exception as e:
                    logger.error(f"Ошибка в непрерывном режиме: {e}", exc_info=True)
                    logger.info(f"⏰ Ожидание {args.interval} минут перед повтором...")
                    time.sleep(args.interval * 60)
                    
        elif args.scheduler:
            logger.info("Запуск планировщика задач (08:00 и 20:00)...")
            import schedule
            import time
            
            def scheduled_parse():
                try:
                    logger.info(f"\n{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - Запланированный RSS парсинг...")
                    
                    stats = run_rss_full_cycle()
                    logger.info(f"✅ Завершено: {stats['phase2_completed']} статей")
                except Exception as e:
                    logger.error(
                        f"Scheduled execution failed: {e}",
                        exc_info=e,
                        operation='scheduled_parse'
                    )
            
            schedule.every().day.at("08:00").do(scheduled_parse)
            schedule.every().day.at("20:00").do(scheduled_parse)
            
            while True:
                schedule.run_pending()
                time.sleep(60)
                
        else:
            # По умолчанию - полный RSS цикл
            logger.info("Запуск RSS цикла по умолчанию...")
            
            try:
                stats = run_rss_full_cycle()
                
                # Show results
                logger.info(f"\n📊 Результаты RSS парсинга:")
                logger.info(f"  • Phase 1 найдено: {stats['phase1_articles']} статей")
                logger.info(f"  • Phase 2 обработано: {stats['phase2_completed']} статей")
                logger.info(f"  • Успешность: {stats['success_rate']:.1f}%")
                logger.info(f"\n✅ RSS парсинг завершен!")
                
            except Exception as e:
                logger.error(
                    f"Default RSS execution failed: {e}",
                    exc_info=e,
                    operation='default_rss'
                )
    
    finally:
        # Record system metrics if monitoring is available
        if monitoring:
            try:
                monitoring.record_system_metrics()
            except Exception as e:
                logger.warning(f"Failed to record system metrics: {e}")
        
        logger.info("AI News Parser shutdown")


if __name__ == '__main__':
    main()