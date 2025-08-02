-- Migration: Fix media_files table schema
-- Adds missing columns that the code expects

-- Add media_id column (unique identifier)
ALTER TABLE media_files ADD COLUMN media_id TEXT;

-- Add source_id column (reference to source)
ALTER TABLE media_files ADD COLUMN source_id TEXT;

-- Add file_size column (file size in bytes)
ALTER TABLE media_files ADD COLUMN file_size INTEGER;

-- Add mime_type column (MIME type of the media)
ALTER TABLE media_files ADD COLUMN mime_type TEXT;

-- Add width column (image/video width in pixels)
ALTER TABLE media_files ADD COLUMN width INTEGER;

-- Add height column (image/video height in pixels)
ALTER TABLE media_files ADD COLUMN height INTEGER;

-- Add alt_text column (alternative text for accessibility)
ALTER TABLE media_files ADD COLUMN alt_text TEXT;

-- Add status column (pending/downloading/completed/failed)
ALTER TABLE media_files ADD COLUMN status TEXT DEFAULT 'pending';

-- Add error column (error message if download failed)
ALTER TABLE media_files ADD COLUMN error TEXT;

-- Create unique index on media_id
CREATE UNIQUE INDEX IF NOT EXISTS idx_media_id ON media_files(media_id);

-- Create index for status queries
CREATE INDEX IF NOT EXISTS idx_media_status ON media_files(status);

-- Create index for article_id queries
CREATE INDEX IF NOT EXISTS idx_media_article_id ON media_files(article_id);

-- Update existing records to have media_id (if any exist)
-- This generates media_id based on article_id and url
UPDATE media_files 
SET media_id = substr(hex(randomblob(8)), 1, 16)
WHERE media_id IS NULL;