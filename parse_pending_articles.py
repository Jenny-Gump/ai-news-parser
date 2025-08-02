#!/usr/bin/env python3
"""
Parse pending articles using Firecrawl Scrape API
"""
import os
import asyncio
import aiohttp
from typing import List, Dict, Any
from datetime import datetime
from dotenv import load_dotenv
from centralized_logging import get_logger
from database import Database

load_dotenv()

class PendingArticleParser:
    """Parse pending articles with Firecrawl Scrape API"""
    
    def __init__(self):
        self.logger = get_logger('ai_news_parser.pending_parser')
        self.api_key = os.getenv('FIRECRAWL_API_KEY')
        if not self.api_key:
            raise ValueError("FIRECRAWL_API_KEY is required")
            
        self.base_url = "https://api.firecrawl.dev/v1"
        self.session = None
        self.db = Database()
        
    async def _ensure_session(self):
        """Ensure aiohttp session exists"""
        if self.session is None:
            headers = {
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json'
            }
            timeout = aiohttp.ClientTimeout(total=60)
            self.session = aiohttp.ClientSession(headers=headers, timeout=timeout)
    
    async def scrape_article(self, url: str) -> Dict[str, Any]:
        """
        Scrape single article with Firecrawl Scrape API
        
        Args:
            url: Article URL to scrape
            
        Returns:
            Dict with scrape result
        """
        await self._ensure_session()
        
        scrape_config = {
            "url": url,
            "formats": ["markdown", "html"],
            "includeTags": ["title", "meta", "article", "main", "content", "p", "h1", "h2", "h3"],
            "excludeTags": ["nav", "footer", "header", "sidebar", "ads", "script", "style"],
            "onlyMainContent": True,
            "waitFor": 2000
        }
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                async with self.session.post(
                    f"{self.base_url}/scrape",
                    json=scrape_config
                ) as response:
                    # Handle retryable errors
                    if response.status in [502, 503, 504, 429]:
                        if attempt < max_retries - 1:
                            wait_time = (attempt + 1) * 3
                            self.logger.warning(
                                f"Retryable error {response.status} for {url}, retry {attempt + 1}/{max_retries} in {wait_time}s"
                            )
                            await asyncio.sleep(wait_time)
                            continue
                        else:
                            return {
                                'success': False,
                                'error': f'Server error {response.status} after {max_retries} retries'
                            }
                    
                    result = await response.json()
                    
                    if response.status == 200 and result.get('success'):
                        return {
                            'success': True,
                            'data': result.get('data', {}),
                            'content': result.get('data', {}).get('markdown', ''),
                            'title': result.get('data', {}).get('title', ''),
                            'description': result.get('data', {}).get('description', '')
                        }
                    else:
                        return {
                            'success': False,
                            'error': result.get('error', 'Unknown error'),
                            'status_code': response.status
                        }
                        
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 3
                    self.logger.warning(
                        f"Connection error for {url}, retry {attempt + 1}/{max_retries} in {wait_time}s: {str(e)}"
                    )
                    await asyncio.sleep(wait_time)
                    continue
                else:
                    return {
                        'success': False,
                        'error': f'Connection error after {max_retries} retries: {str(e)}'
                    }
            except Exception as e:
                return {
                    'success': False,
                    'error': f'Unexpected error: {str(e)}'
                }
        
        return {'success': False, 'error': 'Max retries exceeded'}
    
    def get_pending_articles(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get pending articles from database"""
        query = """
        SELECT article_id, url, title, source_id
        FROM articles 
        WHERE content_status = 'pending' 
        AND (content IS NULL OR content = '')
        ORDER BY created_at DESC
        LIMIT ?
        """
        
        with self.db.get_connection() as conn:
            cursor = conn.execute(query, (limit,))
            results = cursor.fetchall()
            return [dict(row) for row in results] if results else []
    
    def update_article_content(self, article_id: str, content: str, title: str = None, description: str = None):
        """Update article with parsed content"""
        update_query = """
        UPDATE articles 
        SET content = ?, content_status = 'completed', parsed_at = ?
        """
        params = [content, datetime.now().isoformat()]
        
        if title:
            update_query += ", title = ?"
            params.append(title)
        if description:
            update_query += ", description = ?"
            params.append(description)
            
        update_query += " WHERE article_id = ?"
        params.append(article_id)
        
        with self.db.get_connection() as conn:
            conn.execute(update_query, params)
    
    def mark_article_failed(self, article_id: str, error: str):
        """Mark article as failed to parse"""
        update_query = """
        UPDATE articles 
        SET content_status = 'failed', content_error = ?, parsed_at = ?
        WHERE article_id = ?
        """
        
        with self.db.get_connection() as conn:
            conn.execute(update_query, (error, datetime.now().isoformat(), article_id))
    
    async def process_pending_articles(self, limit: int = 50) -> Dict[str, int]:
        """
        Process pending articles
        
        Args:
            limit: Maximum number of articles to process
            
        Returns:
            Dict with processing stats
        """
        stats = {
            'total_pending': 0,
            'processed': 0,
            'successful': 0,
            'failed': 0,
            'skipped': 0
        }
        
        # Get pending articles
        pending_articles = self.get_pending_articles(limit)
        stats['total_pending'] = len(pending_articles)
        
        if not pending_articles:
            self.logger.info("No pending articles found")
            return stats
        
        self.logger.info(f"Processing {len(pending_articles)} pending articles")
        
        for article in pending_articles:
            article_id = article['article_id']
            url = article['url']
            
            self.logger.info(f"Processing article: {article_id} - {url}")
            
            try:
                # Scrape article content
                result = await self.scrape_article(url)
                stats['processed'] += 1
                
                if result['success']:
                    content = result.get('content', '')
                    title = result.get('title', '')
                    description = result.get('description', '')
                    
                    # Basic validation
                    if len(content) < 100:
                        self.logger.warning(f"Article {article_id} has very short content: {len(content)} chars")
                        self.mark_article_failed(article_id, f"Content too short: {len(content)} chars")
                        stats['failed'] += 1
                        continue
                    
                    # Update article with content
                    self.update_article_content(article_id, content, title, description)
                    stats['successful'] += 1
                    
                    self.logger.info(
                        f"Successfully parsed article {article_id}",
                        content_length=len(content),
                        title_updated=bool(title),
                        description_updated=bool(description)
                    )
                    
                else:
                    error = result.get('error', 'Unknown error')
                    self.logger.error(f"Failed to scrape article {article_id}: {error}")
                    self.mark_article_failed(article_id, error)
                    stats['failed'] += 1
                    
            except Exception as e:
                self.logger.error(f"Exception processing article {article_id}: {str(e)}")
                self.mark_article_failed(article_id, f"Exception: {str(e)}")
                stats['failed'] += 1
            
            # Small delay between requests
            await asyncio.sleep(1)
        
        return stats
    
    async def cleanup(self):
        """Clean up resources"""
        if self.session:
            await self.session.close()
            self.session = None

async def main():
    """Main function to process pending articles"""
    parser = PendingArticleParser()
    
    try:
        stats = await parser.process_pending_articles(limit=20)  # Process up to 20 articles
        
        print("\n=== PENDING ARTICLES PROCESSING COMPLETE ===")
        print(f"Total pending: {stats['total_pending']}")
        print(f"Processed: {stats['processed']}")
        print(f"Successful: {stats['successful']}")
        print(f"Failed: {stats['failed']}")
        print(f"Success rate: {(stats['successful'] / max(stats['processed'], 1)) * 100:.1f}%")
        
    except Exception as e:
        print(f"Error processing pending articles: {e}")
    finally:
        await parser.cleanup()

if __name__ == "__main__":
    asyncio.run(main())