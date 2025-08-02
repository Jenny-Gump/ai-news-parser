# RSS Parser Monitoring Integration Plan

## Цель
Интегрировать RSS+Scrape parser в систему мониторинга, заменив устаревшие Crawl метрики на RSS-специфичные метрики.

## Анализ текущего состояния

### Существующая система мониторинга
- 9 таблиц в monitoring.db
- Метрики производительности, источников, здоровья, ошибок
- Web dashboard с real-time обновлениями
- Система алертов с конфигурацией

### RSS Parser архитектура
- 26 RSS источников в sources.json
- Sequential processing с batch scraping
- Firecrawl Scrape API для парсинга статей
- Метрики: RSS feed health, parsing speed, error rates

## Детальный план реализации

### Phase 1: RSS Metrics Collection (Приоритет: Высокий)

#### 1.1 Расширение схемы БД для RSS метрик
```sql
-- Новые поля в source_metrics для RSS
ALTER TABLE source_metrics ADD COLUMN rss_status TEXT DEFAULT 'unknown';
ALTER TABLE source_metrics ADD COLUMN rss_last_check DATETIME;
ALTER TABLE source_metrics ADD COLUMN rss_articles_found INTEGER DEFAULT 0;
ALTER TABLE source_metrics ADD COLUMN rss_fetch_time_ms REAL DEFAULT 0;
ALTER TABLE source_metrics ADD COLUMN scrape_success_rate REAL DEFAULT 0;

-- Новая таблица для RSS-специфичных метрик
CREATE TABLE rss_feed_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    feed_url TEXT NOT NULL,
    feed_status TEXT NOT NULL, -- 'healthy', 'error', 'timeout'
    articles_in_feed INTEGER DEFAULT 0,
    new_articles_found INTEGER DEFAULT 0,
    fetch_time_ms REAL DEFAULT 0,
    last_updated DATETIME,
    parse_errors INTEGER DEFAULT 0,
    scrape_attempts INTEGER DEFAULT 0,
    scrape_successes INTEGER DEFAULT 0
);
```

#### 1.2 Модификация RSS Parser для сбора метрик
- Добавить timing для RSS fetch операций
- Отслеживать статус каждого RSS feed
- Записывать метрики в monitoring database
- Добавить error handling с детальными метриками

#### 1.3 Интеграция с SourceHealthCollector
- Расширить collect_source_metrics для RSS данных
- Добавить RSS-специфичные health checks
- Обновить health score calculation для RSS

### Phase 2: Dashboard Update (Приоритет: Высокий)

#### 2.1 Обновление API endpoints
- Добавить `/api/rss/status` - общий статус RSS системы
- Добавить `/api/rss/feeds` - статус каждого RSS feed
- Добавить `/api/rss/metrics` - RSS метрики за период
- Модифицировать существующие endpoints для RSS данных

#### 2.2 Frontend dashboard изменения
- Заменить Crawl метрики на RSS в main dashboard
- Добавить RSS Feed Status panel
- Показать RSS vs Scrape метрики
- Обновить charts для RSS-специфичных данных

#### 2.3 Real-time updates
- WebSocket updates для RSS feed статуса
- Live RSS parsing progress
- RSS error notifications

### Phase 3: Alerting System (Приоритет: Средний)

#### 3.1 RSS-специфичные алерты
```yaml
rss_alerts:
  feed_down:
    threshold: 3 consecutive failures
    severity: high
    action: notify_admin
  
  feed_stale:
    threshold: 24 hours no new articles
    severity: medium
    action: check_feed
  
  parse_rate_low:
    threshold: <50% success rate
    severity: medium
    action: investigate
  
  scrape_failures:
    threshold: >20% scrape failures
    severity: high
    action: check_firecrawl
```

#### 3.2 Alert configuration
- Обновить alerts.yaml для RSS метрик
- Настроить thresholds для 26 RSS источников
- Интегрировать с существующей системой уведомлений

### Phase 4: Cleanup (Приоритет: Низкий)

#### 4.1 Удаление Crawl метрик
- Удалить устаревшие Crawl-связанные поля
- Очистить старые данные из БД
- Обновить документацию

#### 4.2 Оптимизация
- Настроить RSS polling frequency
- Оптимизировать batch size для scraping
- Добавить caching для RSS feeds

## Технические детали

### RSS Metrics Collection Points
1. **RSS Feed Fetch**: время загрузки, статус, количество статей
2. **Article Discovery**: новые vs существующие статьи
3. **Scrape Operations**: success rate, timing, errors
4. **Database Operations**: insert time, validation failures

### Performance Considerations
- RSS feeds проверяются каждые 5-10 минут
- Batch scraping для минимизации API calls
- Caching RSS responses для rate limiting
- Async operations для non-blocking monitoring

### Error Handling
- RSS feed timeout handling
- Firecrawl API error recovery
- Database connection resilience
- Graceful degradation при проблемах

## Ожидаемые результаты

### Immediate Benefits
- Полная visibility в RSS parsing pipeline
- Real-time monitoring RSS feed health
- Автоматические алерты при проблемах RSS
- Performance optimization insights

### Long-term Benefits
- Predictive analysis RSS feed качества
- Automated RSS source management
- Performance trending и capacity planning
- Integration готовность для новых RSS источников

## Success Metrics
- 100% RSS feeds monitored
- <1 minute detection time для RSS проблем
- 95%+ uptime RSS monitoring system
- Zero false positive alerts

## Implementation Timeline
- Phase 1: 2-3 дня (DB schema + RSS integration)
- Phase 2: 2-3 дня (Dashboard updates)
- Phase 3: 1-2 дня (Alerting)
- Phase 4: 1 день (Cleanup)

**Total: 6-9 дней**

## Dependencies
- Существующая monitoring infrastructure
- RSS parser (rss_scrape_parser.py)
- Firecrawl API access
- SQLite database

## Risks & Mitigation
- **Risk**: RSS feeds могут быть нестабильными
  **Mitigation**: Robust error handling и retry logic
  
- **Risk**: Increased monitoring overhead
  **Mitigation**: Efficient polling и caching strategies
  
- **Risk**: Dashboard performance с real-time updates
  **Mitigation**: Optimized queries и selective updates