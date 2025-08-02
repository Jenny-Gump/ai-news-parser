#!/usr/bin/env python3
"""
Simple test server for API endpoints
"""
import sys
from pathlib import Path
import uvicorn
from fastapi import FastAPI

# Add project root to path
sys.path.append(str(Path(__file__).parent))

from monitoring.api import router as monitoring_router, articles_router, set_monitoring_db
from monitoring.database import MonitoringDatabase

def create_app():
    """Create test app with all routers"""
    app = FastAPI(title="AI News API Test")
    
    # Initialize monitoring database
    db_path = str(Path(__file__).parent / "data" / "monitoring.db")
    db = MonitoringDatabase(db_path)
    set_monitoring_db(db)
    
    # Include routers
    app.include_router(monitoring_router)
    app.include_router(articles_router)
    
    @app.get("/health")
    async def health():
        return {"status": "ok", "message": "Test server running"}
    
    @app.get("/")
    async def root():
        return {"message": "AI News API Test Server", "endpoints": [
            "/api/articles - Get articles with pagination",
            "/api/articles/search - Search articles", 
            "/api/articles/sources - Get sources for filtering",
            "/api/monitoring/dashboard - Dashboard data",
            "/api/monitoring/sources/last-parsed - Sources status",
            "/api/monitoring/control/status - Parser status"
        ]}
    
    return app

if __name__ == "__main__":
    print("🚀 Starting simple test server on http://127.0.0.1:8008")
    app = create_app()
    uvicorn.run(app, host="127.0.0.1", port=8008, log_level="info")