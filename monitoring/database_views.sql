-- SQL Views for Monitoring System
-- These views provide optimized queries for monitoring dashboards

-- Source health overview
CREATE VIEW IF NOT EXISTS v_source_health AS
SELECT 
    s.source_id,
    s.name,
    s.url,
    s.type,
    s.has_rss,
    s.last_status,
    s.last_error,
    s.success_rate,
    s.last_parsed,
    s.total_articles,
    -- 24-hour metrics
    COUNT(DISTINCT a24.article_id) as articles_24h,
    COUNT(DISTINCT CASE WHEN a24.content_status = 'failed' THEN a24.article_id END) as errors_24h,
    COUNT(DISTINCT CASE WHEN a24.content_status = 'completed' THEN a24.article_id END) as successful_24h,
    -- 7-day metrics
    COUNT(DISTINCT a7d.article_id) as articles_7d,
    COUNT(DISTINCT CASE WHEN a7d.content_status = 'failed' THEN a7d.article_id END) as errors_7d,
    -- Performance metrics
    AVG(CASE 
        WHEN a24.parsed_at IS NOT NULL AND a24.created_at IS NOT NULL 
        AND (julianday(a24.parsed_at) - julianday(a24.created_at)) * 86400000 BETWEEN 0 AND 300000
        THEN (julianday(a24.parsed_at) - julianday(a24.created_at)) * 86400000 
        ELSE NULL 
    END) as avg_parse_time_ms,
    -- Health score calculation
    CASE 
        WHEN s.last_status = 'blocked' THEN 0
        WHEN s.last_status = 'not_found' THEN 10
        WHEN s.last_status = 'error' THEN 30
        WHEN s.last_status = 'empty' THEN 50
        WHEN s.last_status = 'unchecked' THEN 60
        ELSE COALESCE(s.success_rate, 70)
    END as health_score
FROM sources s
LEFT JOIN articles a24 ON s.source_id = a24.source_id 
    AND a24.created_at >= datetime('now', '-24 hours')
LEFT JOIN articles a7d ON s.source_id = a7d.source_id 
    AND a7d.created_at >= datetime('now', '-7 days')
GROUP BY s.source_id;

-- System metrics summary
CREATE VIEW IF NOT EXISTS v_system_metrics AS
SELECT 
    (SELECT COUNT(*) FROM sources) as total_sources,
    (SELECT COUNT(*) FROM sources WHERE last_status = 'active') as active_sources,
    (SELECT COUNT(*) FROM sources WHERE last_status = 'error') as error_sources,
    (SELECT COUNT(*) FROM sources WHERE last_status = 'blocked') as blocked_sources,
    (SELECT COUNT(*) FROM articles) as total_articles,
    (SELECT COUNT(*) FROM articles WHERE created_at >= datetime('now', '-24 hours')) as articles_24h,
    (SELECT COUNT(*) FROM articles WHERE created_at >= datetime('now', '-7 days')) as articles_7d,
    (SELECT COUNT(*) FROM media_files) as total_media,
    (SELECT COUNT(*) FROM media_files WHERE status = 'downloaded') as media_downloaded,
    (SELECT COUNT(*) FROM media_files WHERE status = 'failed') as media_failed,
    (SELECT AVG(CASE 
        WHEN parsed_at IS NOT NULL AND created_at IS NOT NULL 
        AND (julianday(parsed_at) - julianday(created_at)) * 86400000 BETWEEN 0 AND 300000
        THEN (julianday(parsed_at) - julianday(created_at)) * 86400000 
        ELSE NULL 
    END) FROM articles WHERE parsed_at >= datetime('now', '-24 hours')) as avg_parse_time_ms;

-- Error summary view
CREATE VIEW IF NOT EXISTS v_error_summary AS
SELECT 
    'source' as error_type,
    last_status as error_category,
    last_error as error_message,
    COUNT(*) as error_count,
    MAX(last_parsed) as last_occurrence
FROM sources
WHERE last_status IN ('error', 'blocked', 'not_found')
GROUP BY last_status, last_error

UNION ALL

SELECT 
    'article' as error_type,
    content_status as error_category,
    content_error as error_message,
    COUNT(*) as error_count,
    MAX(created_at) as last_occurrence
FROM articles
WHERE content_status = 'failed' AND content_error IS NOT NULL
GROUP BY content_error

UNION ALL

SELECT 
    'media' as error_type,
    status as error_category,
    error as error_message,
    COUNT(*) as error_count,
    MAX(created_at) as last_occurrence
FROM media_files
WHERE status = 'failed' AND error IS NOT NULL
GROUP BY error;

-- Source activity timeline view
CREATE VIEW IF NOT EXISTS v_source_activity AS
SELECT 
    source_id,
    DATE(created_at) as activity_date,
    COUNT(*) as article_count,
    COUNT(CASE WHEN content_status = 'completed' THEN 1 END) as successful_count,
    COUNT(CASE WHEN content_status = 'failed' THEN 1 END) as failed_count,
    AVG(CASE 
        WHEN parsed_at IS NOT NULL AND created_at IS NOT NULL 
        AND (julianday(parsed_at) - julianday(created_at)) * 86400000 BETWEEN 0 AND 300000
        THEN (julianday(parsed_at) - julianday(created_at)) * 86400000 
        ELSE NULL 
    END) as avg_parse_time_ms
FROM articles
WHERE created_at >= datetime('now', '-30 days')
GROUP BY source_id, DATE(created_at);

-- Media statistics by source
CREATE VIEW IF NOT EXISTS v_media_stats AS
SELECT 
    m.source_id,
    s.name as source_name,
    COUNT(*) as total_media,
    COUNT(CASE WHEN m.status = 'downloaded' THEN 1 END) as downloaded,
    COUNT(CASE WHEN m.status = 'failed' THEN 1 END) as failed,
    COUNT(CASE WHEN m.status = 'pending' THEN 1 END) as pending,
    SUM(CASE WHEN m.status = 'downloaded' THEN m.file_size ELSE 0 END) / 1024.0 / 1024.0 as total_size_mb,
    AVG(CASE WHEN m.status = 'downloaded' THEN m.file_size END) / 1024.0 as avg_size_kb
FROM media_files m
JOIN sources s ON m.source_id = s.source_id
GROUP BY m.source_id, s.name;

-- Views for new monitoring tables

-- Source metrics trends view
CREATE VIEW IF NOT EXISTS v_source_metrics_trends AS
SELECT 
    sm.source_id,
    s.name as source_name,
    sm.timestamp,
    sm.articles_parsed,
    sm.articles_failed,
    sm.avg_parse_time_ms,
    sm.error_count_24h,
    sm.success_rate_24h,
    sm.health_score,
    sm.last_success_at,
    sm.last_error_at
FROM source_metrics sm
JOIN sources s ON sm.source_id = s.source_id
WHERE sm.timestamp >= datetime('now', '-7 days')
ORDER BY sm.source_id, sm.timestamp DESC;

-- Article stats aggregated view
CREATE VIEW IF NOT EXISTS v_article_stats_summary AS
SELECT 
    ast.source_id,
    s.name as source_name,
    MAX(ast.total_articles) as latest_total_articles,
    SUM(ast.new_articles_24h) as total_new_articles_7d,
    AVG(ast.avg_content_length) as avg_content_length,
    MAX(ast.has_full_content) as has_full_content,
    GROUP_CONCAT(DISTINCT ast.parse_method) as parse_methods_used,
    SUM(ast.api_cost) as total_api_cost_7d,
    COUNT(*) as stat_records_count
FROM article_stats ast
JOIN sources s ON ast.source_id = s.source_id
WHERE ast.timestamp >= datetime('now', '-7 days')
GROUP BY ast.source_id, s.name;

-- Error logs summary view
CREATE VIEW IF NOT EXISTS v_error_logs_summary AS
SELECT 
    el.source_id,
    s.name as source_name,
    el.error_type,
    COUNT(*) as error_count,
    COUNT(DISTINCT DATE(el.timestamp)) as days_with_errors,
    MAX(el.timestamp) as last_error_at,
    SUM(CASE WHEN el.resolved = 1 THEN 1 ELSE 0 END) as resolved_count,
    SUM(CASE WHEN el.resolved = 0 THEN 1 ELSE 0 END) as unresolved_count
FROM error_logs el
LEFT JOIN sources s ON el.source_id = s.source_id
WHERE el.timestamp >= datetime('now', '-7 days')
GROUP BY el.source_id, s.name, el.error_type
ORDER BY error_count DESC;

-- Combined source health view with new metrics
CREATE VIEW IF NOT EXISTS v_source_health_complete AS
SELECT 
    s.source_id,
    s.name,
    s.url,
    s.type,
    s.last_status,
    s.last_parsed,
    -- Latest metrics from source_metrics table
    sm.articles_parsed as recent_articles_parsed,
    sm.articles_failed as recent_articles_failed,
    sm.avg_parse_time_ms as recent_avg_parse_time,
    sm.error_count_24h,
    sm.success_rate_24h,
    sm.health_score as calculated_health_score,
    -- Article stats
    ast.total_articles,
    ast.new_articles_24h,
    ast.avg_content_length,
    ast.api_cost as recent_api_cost,
    -- Error summary
    el.unresolved_errors,
    el.error_types
FROM sources s
LEFT JOIN (
    SELECT source_id, 
           articles_parsed, articles_failed, avg_parse_time_ms,
           error_count_24h, success_rate_24h, health_score
    FROM source_metrics
    WHERE (source_id, timestamp) IN (
        SELECT source_id, MAX(timestamp)
        FROM source_metrics
        GROUP BY source_id
    )
) sm ON s.source_id = sm.source_id
LEFT JOIN (
    SELECT source_id,
           total_articles, new_articles_24h, avg_content_length, api_cost
    FROM article_stats
    WHERE (source_id, timestamp) IN (
        SELECT source_id, MAX(timestamp)
        FROM article_stats
        GROUP BY source_id
    )
) ast ON s.source_id = ast.source_id
LEFT JOIN (
    SELECT source_id,
           COUNT(CASE WHEN resolved = 0 THEN 1 END) as unresolved_errors,
           GROUP_CONCAT(DISTINCT error_type) as error_types
    FROM error_logs
    WHERE timestamp >= datetime('now', '-24 hours')
    GROUP BY source_id
) el ON s.source_id = el.source_id;