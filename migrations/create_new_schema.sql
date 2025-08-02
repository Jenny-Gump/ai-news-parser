-- Minimal schema for AI News Parser
-- Created: 2025-07-31

-- Sources table
CREATE TABLE IF NOT EXISTS sources (
    source_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    type TEXT,
    has_rss INTEGER DEFAULT 0,
    last_status TEXT,
    last_error TEXT,
    success_rate REAL DEFAULT 0.0,
    last_parsed DATETIME,
    total_articles INTEGER DEFAULT 0,
    selectors TEXT,
    category TEXT,
    validation_status TEXT,
    circuit_breaker_failures INTEGER DEFAULT 0,
    circuit_breaker_reset_time TIMESTAMP
);

-- Articles table
CREATE TABLE IF NOT EXISTS articles (
    article_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    description TEXT,
    published_date DATETIME,
    content TEXT,
    content_status TEXT DEFAULT 'pending',
    content_error TEXT,
    parsed_at DATETIME,
    media_count INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (source_id) REFERENCES sources(source_id)
);

-- Media files table
CREATE TABLE IF NOT EXISTS media_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id TEXT NOT NULL,
    url TEXT NOT NULL,
    type TEXT,
    file_path TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (article_id) REFERENCES articles(article_id)
);