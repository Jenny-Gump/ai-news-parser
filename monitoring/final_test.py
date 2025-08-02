#!/usr/bin/env python3
"""Final comprehensive test of fixed monitoring API endpoints"""

import sys
sys.path.append('..')

from fastapi import FastAPI
from monitoring.api import router as monitoring_router, articles_router, set_monitoring_db
from monitoring.database import MonitoringDatabase
import uvicorn
import asyncio
import requests
import time
import threading

# Create test app with all routers
app = FastAPI(title="Final Test Server")

# Initialize database
db = MonitoringDatabase('data/monitoring.db')
set_monitoring_db(db)

# Include all routers (like in the real app)
app.include_router(monitoring_router)
app.include_router(articles_router)

@app.get("/")
async def root():
    return {"message": "Final Test Server", "status": "running"}

@app.get("/health")
async def health():
    return {"status": "ok", "endpoints": "all_routers_included"}

def run_tests():
    time.sleep(5)  # Wait for server startup
    
    print("=== FINAL COMPREHENSIVE TEST ===")
    print("Testing all critical endpoints that frontend needs...")
    
    base_url = 'http://127.0.0.1:8004'
    success_count = 0
    total_tests = 0
    
    tests = [
        # Test basic health
        {
            "name": "Health Check",
            "url": f"{base_url}/health",
            "expected_status": 200,
            "check": lambda r: r.json().get("status") == "ok"
        },
        
        # Test articles endpoint (frontend calls this directly)
        {
            "name": "Articles API (/api/articles)",
            "url": f"{base_url}/api/articles?limit=3",
            "expected_status": 200,
            "check": lambda r: len(r.json().get("articles", [])) > 0
        },
        
        # Test sources last-parsed (frontend calls this via makeAPICall)
        {
            "name": "Sources Last-Parsed (/api/monitoring/sources/last-parsed)",
            "url": f"{base_url}/api/monitoring/sources/last-parsed",
            "expected_status": 200,
            "check": lambda r: len(r.json().get("sources", [])) > 0
        },
        
        # Test specific source endpoint
        {
            "name": "Specific Source (/api/monitoring/sources/amazon_ai)",
            "url": f"{base_url}/api/monitoring/sources/amazon_ai",
            "expected_status": 200,
            "check": lambda r: r.json().get("source", {}).get("source_id") == "amazon_ai"
        },
        
        # Test specific source last-parsed
        {
            "name": "Specific Source Last-Parsed (/api/monitoring/sources/amazon_ai/last-parsed)",
            "url": f"{base_url}/api/monitoring/sources/amazon_ai/last-parsed",
            "expected_status": 200,
            "check": lambda r: r.json().get("source_id") == "amazon_ai"
        }
    ]
    
    for test in tests:
        total_tests += 1
        print(f"\n{total_tests}. Testing: {test['name']}")
        
        try:
            response = requests.get(test['url'], timeout=8)
            
            if response.status_code == test['expected_status']:
                if test['check'](response):
                    print(f"   ✅ SUCCESS: {test['name']}")
                    success_count += 1
                else:
                    print(f"   ❌ FAILED: {test['name']} - Response check failed")
                    print(f"      Response: {response.text[:200]}...")
            else:
                print(f"   ❌ FAILED: {test['name']} - Expected {test['expected_status']}, got {response.status_code}")
                print(f"      Response: {response.text[:200]}...")
                
        except Exception as e:
            print(f"   ❌ FAILED: {test['name']} - Exception: {e}")
    
    print(f"\n=== TEST RESULTS ===")
    print(f"Passed: {success_count}/{total_tests} ({success_count/total_tests*100:.1f}%)")
    
    if success_count == total_tests:
        print("🎉 ALL TESTS PASSED! Backend API issues are FIXED!")
        print("\n✅ The monitoring system should now work correctly with the frontend.")
        print("✅ Frontend calls to /api/articles will work")
        print("✅ Frontend calls to /api/monitoring/sources/last-parsed will work")
    else:
        print(f"❌ {total_tests - success_count} tests failed. Some issues remain.")

if __name__ == "__main__":
    print("Starting final test server on port 8004...")
    
    # Start test thread
    test_thread = threading.Thread(target=run_tests)
    test_thread.start()
    
    # Run server
    uvicorn.run(app, host="127.0.0.1", port=8004, log_level="warning")