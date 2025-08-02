#!/usr/bin/env python3
"""
Test the articles API endpoint directly
"""
import sys
from pathlib import Path
import sqlite3
import requests
import time

# Add project root to path
sys.path.append(str(Path(__file__).parent))

def test_direct_database():
    """Test direct database access"""
    print("=== Testing direct database access ===")
    try:
        ainews_db_path = str(Path(__file__).parent / "data" / "ainews.db")
        print(f"Database path: {ainews_db_path}")
        print(f"Database exists: {Path(ainews_db_path).exists()}")
        
        with sqlite3.connect(ainews_db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Test the exact query from the API
            query = """
                SELECT 
                    a.article_id,
                    a.source_id,
                    a.title,
                    a.url,
                    a.description,
                    a.published_date,
                    a.content_status,
                    a.created_at,
                    LENGTH(COALESCE(a.content, '')) as content_length,
                    s.name as source_name
                FROM articles a
                JOIN sources s ON a.source_id = s.source_id
                ORDER BY a.created_at DESC
                LIMIT 5
            """
            
            cursor.execute(query)
            rows = cursor.fetchall()
            
            print(f"Found {len(rows)} articles")
            if rows:
                print("Sample article:")
                row = rows[0]
                print(f"  ID: {row['article_id']}")
                print(f"  Title: {row['title'][:100]}...")
                print(f"  Source: {row['source_name']}")
                print(f"  Date: {row['created_at']}")
            
            # Test count query
            cursor.execute("SELECT COUNT(*) as total FROM articles a JOIN sources s ON a.source_id = s.source_id")
            total = cursor.fetchone()["total"]
            print(f"Total articles: {total}")
            
            return True
            
    except Exception as e:
        print(f"ERROR: {e}")
        return False

def start_test_server():
    """Start a simple test server for the articles API"""
    print("\n=== Starting test server ===")
    try:
        from fastapi import FastAPI
        from monitoring.api import articles_router, set_monitoring_db
        from monitoring.database import MonitoringDatabase
        import uvicorn
        
        app = FastAPI(title="Articles API Test")
        
        # Initialize monitoring database
        db = MonitoringDatabase(str(Path(__file__).parent / "data" / "monitoring.db"))
        set_monitoring_db(db)
        
        # Include the articles router
        app.include_router(articles_router)
        
        @app.get("/")
        async def root():
            return {"message": "Articles API Test Server"}
        
        print("Starting server on http://127.0.0.1:8007")
        return app
        
    except Exception as e:
        print(f"ERROR starting server: {e}")
        return None

def test_api_endpoint():
    """Test the API endpoint"""
    print("\n=== Testing API endpoint ===")
    base_url = "http://127.0.0.1:8007"
    
    # Wait for server to start
    print("Waiting for server to start...")
    time.sleep(2)
    
    try:
        # Test basic articles endpoint
        print(f"Testing {base_url}/api/articles...")
        response = requests.get(f"{base_url}/api/articles", timeout=10)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"SUCCESS: Got {data.get('total', 0)} total articles")
            print(f"Current page has {len(data.get('articles', []))} articles")
            
            if data.get('articles'):
                sample = data['articles'][0]
                print(f"Sample article: {sample.get('title', 'No title')[:50]}...")
            
        else:
            print(f"ERROR: {response.text}")
            
    except Exception as e:
        print(f"ERROR testing API: {e}")

if __name__ == "__main__":
    # Test database access first
    db_success = test_direct_database()
    
    if db_success:
        # Start server and test API
        app = start_test_server()
        if app:
            # Test the endpoint
            import threading
            import uvicorn
            
            def run_server():
                uvicorn.run(app, host="127.0.0.1", port=8007, log_level="error")
            
            server_thread = threading.Thread(target=run_server, daemon=True)
            server_thread.start()
            
            test_api_endpoint()
            
            print("\nTest complete. Press Ctrl+C to exit.")
            try:
                time.sleep(60)  # Keep running for testing
            except KeyboardInterrupt:
                print("Exiting...")
    else:
        print("Database test failed - skipping API test")