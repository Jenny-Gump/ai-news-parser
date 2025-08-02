#!/usr/bin/env python3
"""Simple test server to test API endpoints without the full monitoring system"""

import sys
sys.path.append('..')

from fastapi import FastAPI
from monitoring.api import router as monitoring_router, articles_router, set_monitoring_db
from monitoring.database import MonitoringDatabase
import uvicorn

# Create simple FastAPI app
app = FastAPI(title="Test API Server")

# Initialize database
db = MonitoringDatabase('data/monitoring.db')
set_monitoring_db(db)

# Include routers
app.include_router(monitoring_router)
app.include_router(articles_router)

@app.get("/")
async def root():
    return {"message": "Test API Server Running"}

@app.get("/health")
async def health():
    return {"status": "ok", "test": True}

if __name__ == "__main__":
    print("Starting simple test server on port 8002...")
    uvicorn.run(app, host="127.0.0.1", port=8002, log_level="info")