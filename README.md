# 🤖 AI News Parser

Comprehensive AI news collection and processing system using RSS feeds from **25 high-quality AI-focused sources**. Features RSS+Scrape architecture with Firecrawl API, real-time monitoring dashboard, and streamlined processing pipeline.

## 🌟 Key Features

- **RSS+Scrape Architecture**: RSS feed monitoring with Firecrawl Scrape API for content extraction
- **25 Quality Sources**: Curated selection of AI companies, tech giants, and specialized media - all with RSS
- **100% RSS Coverage**: All sources provide RSS feeds for efficient real-time updates
- **Smart Content Extraction**: Firecrawl Scrape API for high-quality article content
- **Real-time Monitoring**: Web dashboard for system health and performance tracking
- **Unified Database**: Single SQLite database with streamlined schema
- **Auto-Migration**: Database automatically initializes on first run

## 🏗️ Architecture

### Processing Architecture

1. **RSS Discovery**: Monitor RSS feeds from 25 quality AI sources for new articles
2. **Content Extraction**: Use Firecrawl Scrape API to extract full article content and metadata
3. **Unified Storage**: All articles stored directly with 'completed' status after validation

### Database Schema

The system uses a unified SQLite database (`data/ainews.db`) with the following structure:

#### Sources Table
```sql
CREATE TABLE sources (
    source_id TEXT PRIMARY KEY,        -- snake_case ID: bbc_tech, mit_review
    name TEXT NOT NULL,                -- Display name: BBC Technology
    url TEXT NOT NULL,                 -- Source URL/RSS
    type TEXT,                         -- Media/Blogs/Academic/Social
    has_rss INTEGER DEFAULT 0,         -- Has RSS feed (0/1)
    -- Auto-updated statistics:
    last_status TEXT,                  -- active/error/blocked/not_found/empty
    last_error TEXT,                   -- Last error message
    success_rate REAL DEFAULT 0.0,     -- Success rate percentage
    last_parsed DATETIME,              -- Last parsing timestamp
    total_articles INTEGER DEFAULT 0   -- Total articles processed
);
```

#### Articles Table
```sql
CREATE TABLE articles (
    article_id TEXT PRIMARY KEY,       -- SHA256(url)
    source_id TEXT NOT NULL,           -- Link to sources.source_id
    url TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    published_date DATETIME,
    -- Content:
    content TEXT,                      -- Full article text
    content_status TEXT NOT NULL DEFAULT 'pending',
    content_error TEXT,
    parsed_at DATETIME,
    -- Metadata:
    media_count INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (source_id) REFERENCES sources(source_id),
    CHECK (content_status IN ('pending', 'parsing', 'completed', 'failed', 'skipped', 'rate_limited'))
);
```

#### Media Files Table
```sql
CREATE TABLE media_files (
    media_id TEXT PRIMARY KEY,         -- SHA256(article_id + url)
    article_id TEXT NOT NULL,
    source_id TEXT NOT NULL,           -- For fast queries
    url TEXT NOT NULL,
    file_path TEXT,
    file_size INTEGER,
    type TEXT,                         -- image/video/audio
    mime_type TEXT,
    -- Metadata:
    width INTEGER,
    height INTEGER,
    alt_text TEXT,
    -- Status:
    status TEXT DEFAULT 'pending',
    error TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (article_id) REFERENCES articles(article_id) ON DELETE CASCADE,
    FOREIGN KEY (source_id) REFERENCES sources(source_id),
    CHECK (file_size <= 2097152),      -- 2MB limit
    CHECK (status IN ('pending', 'downloading', 'downloaded', 'failed', 'skipped'))
);
```

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- Playwright with Chromium
- OpenAI API key (for deduplication)
- Firecrawl API key (for web scraping)

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd ai-news-parser

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium

# Set up environment variables
cp .env.example .env
# Edit .env with your API keys
```

### Configuration

1. **API Keys**: Set your OpenAI and Firecrawl API keys in `.env`
2. **Database**: Automatically created on first run via migrations
3. **Sources**: 325 sources pre-configured in `sources.json`

### Usage

#### Crawl Parser (for non-RSS sources)

```bash
# Crawl all sources for last 7 days
python main.py --crawl --days-back 7

# Crawl specific source
python main.py --crawl --source-id anthropic --days-back 3
```

#### RSS+Scrape Parser (recommended for RSS sources)

```bash
# Process all RSS sources for last 7 days
python main.py --rss-scrape --days-back 7

# Process specific RSS source
python main.py --rss-scrape --rss-source openai --days-back 7
```

#### Individual Components

```bash
# Test specific source
python test_source.py --source-id techcrunch

# Parse pending articles
python unified_parser.py --parse-pending --limit 10

# Validate all sources
python source_validator.py

# Auto-fix source issues
python auto_fix_sources.py
```

#### Monitoring & Visualization

```bash
# Start monitoring dashboard
cd monitoring && python app.py
# Access at http://localhost:8001

# Database statistics
python main.py --stats
```

## 📁 Project Structure

```
ai-news-parser/
├── main.py                    # Main pipeline controller
├── firecrawl_service.py       # Firecrawl API integration
├── unified_parser.py          # Content parsing engine
├── database.py                # Database operations
├── sources.json               # 48 source configurations with RSS support
├── url_depths_config.json     # Crawl depth settings per source
├── rss_scrape_parser.py       # RSS + Scrape API parser
├── unified_crawl_parser.py    # Firecrawl Crawl API parser
├── data/
│   ├── ainews.db             # Main database
│   ├── monitoring.db         # Monitoring data
│   └── media/                # Downloaded media files
├── migrations/               # Database migrations
│   ├── create_new_schema.sql
│   ├── 001_add_full_content_support.sql
│   └── 002_add_source_type.sql
├── monitoring/               # Web monitoring interface
└── logs/                     # Application logs
```

## 🔧 Configuration

### Environment Variables

Key variables in `.env`:

```bash
# Required API Keys
OPENAI_API_KEY=your-openai-key
FIRECRAWL_API_KEY=your-firecrawl-key

# LLM Configuration
LLM_MODEL=gpt-3.5-turbo
LLM_TEMPERATURE=0.1
LLM_MAX_TOKENS=4000

# Scraping Limits
MAX_ARTICLES_PER_SOURCE=50
REQUEST_DELAY=1.0
FIRECRAWL_REQUESTS_PER_MINUTE=100
```

See `.env.example` for full configuration options.

### Media Filtering System

The system implements intelligent media filtering to ensure only relevant, high-quality images are preserved:

#### Configuration Structure
```
configs/
└── media_filters/
    ├── global_filters.json      # Base filtering rules for all sources
    └── sources/                 # Source-specific configurations
        ├── openai.json
        ├── microsoft_ai.json
        └── ... (25 source configs)
```

#### Filtering Rules
- **Pattern-based filtering**: Blocks social media icons, logos, and branding elements
- **Dimension filtering**: Removes small author avatars and UI elements  
- **Alt-text filtering**: Identifies and blocks navigation/decorative images
- **File size limits**: Minimum thresholds to prevent tiny tracking pixels
- **Smart deduplication**: Handles image variants and duplicates across articles

#### Source-Specific Examples
- **MIT Technology Review**: Blocks algorithm icons and newsletter banners
- **Apple ML**: Filters "bottom banner" promotional images
- **Salesforce**: Removes corporate logos and social media icons
- **The Verge**: Enhanced deduplication for image crop variants

This ensures media collections contain only content-relevant images while filtering out UI elements, branding, and promotional content.

### Source Management

- **Base Configuration**: `sources.json` contains 48 sources with RSS support info (id, name, url, rss_url)
- **URL Depth Config**: `url_depths_config.json` for Crawl API depth settings
- **RSS Sources**: 45 sources with RSS feeds, 3 crawl-only sources
- **Categories**: AI companies, tech giants, AI-focused media, and research institutions

## 📊 Performance & Statistics

### Processing Capabilities

- **48 high-quality sources** carefully selected for AI-focused content
- **Sequential processing** to prevent memory overload and API rate limits
- **RSS feed support** for 94% of sources enabling efficient updates
- **Dual parsing modes** optimized for different source types
- **Real-time monitoring** via web dashboard

### Database Performance

- **Proper indexing** on frequently queried columns
- **Foreign key constraints** for data integrity
- **2MB media file limit** to prevent storage bloat
- **Automatic migration** system for database updates

## 🛠️ Development

### Adding New Sources

1. Add source info to `sources.json`
2. Create mapping file in `mappings/[source_id].json`
3. Test with `python test_source.py --source-id [source_id]`
4. Validate with `python source_validator.py`

### Database Operations

```bash
# View recent articles
./db view --limit 20

# Check statistics
python main.py --stats

# Manual migration
python -c "from database import Database; Database().vacuum()"
```

### Testing

```bash
# Test individual source
python test_source.py --source-id openai

# Validate all sources
python source_validator.py

# Quick validation of working sources
python fast_validator.py
```

## 🌐 Monitoring

The system includes a comprehensive monitoring dashboard:

- **Real-time metrics**: Article processing rates, success rates, error tracking
- **Source health**: Individual source status and performance
- **System resources**: Database size, media storage, processing times
- **Error analysis**: Detailed error logs and troubleshooting information

Access the dashboard at `http://localhost:8001` when monitoring is running.

## 📈 Recent Improvements

- **Auto-migration system**: Database initializes automatically on first run
- **Enhanced error handling**: Comprehensive exception tracking and recovery
- **Modular architecture**: Separate mapping files for better maintainability
- **Performance optimization**: Efficient memory usage and database operations
- **Monitoring integration**: Real-time system health tracking

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all sources validate successfully
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

---

**Ready for production use** - The system has been optimized to 48 high-quality AI-focused sources with RSS support, comprehensive error handling, and efficient dual-parser architecture.