#!/usr/bin/env python3
"""Test server with just the sources endpoints"""

import sys
sys.path.append('..')

from fastapi import FastAPI
from monitoring.database import MonitoringDatabase
from monitoring.api import set_monitoring_db
import uvicorn

# Create simple FastAPI app
app = FastAPI(title="Sources Test Server")

# Initialize database
db = MonitoringDatabase('data/monitoring.db')
set_monitoring_db(db)

# Import and register just the sources endpoint
from monitoring.api import get_all_last_parsed, get_source_last_parsed

app.get("/api/monitoring/sources/last-parsed")(get_all_last_parsed)
app.get("/api/monitoring/sources/{source_id}/last-parsed")(get_source_last_parsed)

@app.get("/")
async def root():
    return {"message": "Sources Test Server"}

@app.get("/health") 
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    print("Starting sources test server on port 8003...")
    uvicorn.run(app, host="127.0.0.1", port=8003, log_level="info")