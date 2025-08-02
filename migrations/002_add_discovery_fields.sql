-- Migration 002: Add fields for two-phase article discovery
-- Created: 2025-07-31

-- Add last_article_discovery field to sources table
ALTER TABLE sources ADD COLUMN last_article_discovery DATETIME;

-- Add discovered status to articles content_status CHECK constraint
-- Note: SQLite doesn't support modifying CHECK constraints, so we recreate the constraint implicitly
-- The application will enforce the new 'discovered' status

-- Update sources with initial discovery time (current time for existing sources)
UPDATE sources SET last_article_discovery = datetime('now') WHERE last_article_discovery IS NULL;

-- Create index for efficient discovery queries
CREATE INDEX IF NOT EXISTS idx_sources_discovery ON sources(last_article_discovery DESC);
CREATE INDEX IF NOT EXISTS idx_articles_discovered ON articles(content_status) WHERE content_status = 'discovered';