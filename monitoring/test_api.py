#!/usr/bin/env python3
"""
Simple test script for Memory & Errors API - Day 4
Test all new endpoints to ensure they work correctly
"""

import requests
import json
import sys
from pprint import pprint

BASE_URL = "http://localhost:8001"

def test_endpoint(method, endpoint, expected_status=200, data=None):
    """Test a single API endpoint"""
    url = f"{BASE_URL}{endpoint}"
    
    try:
        if method.upper() == "GET":
            response = requests.get(url, timeout=10)
        elif method.upper() == "POST":
            response = requests.post(url, json=data, timeout=10)
        else:
            print(f"❌ Unsupported method: {method}")
            return False
        
        if response.status_code == expected_status:
            print(f"✅ {method} {endpoint} - Status: {response.status_code}")
            
            # Show response preview for successful requests
            if response.status_code == 200:
                try:
                    response_data = response.json()
                    if isinstance(response_data, dict):
                        # Show only key fields for readability
                        preview = {}
                        for key in ['success', 'message', 'memory_status', 'total_errors', 'total_returned']:
                            if key in response_data:
                                preview[key] = response_data[key]
                        if preview:
                            print(f"   📋 {preview}")
                        else:
                            # Show first few keys
                            keys = list(response_data.keys())[:3]
                            preview = {k: response_data[k] for k in keys}
                            print(f"   📋 {preview}")
                except:
                    print(f"   📋 Response length: {len(response.text)} chars")
            
            return True
        else:
            print(f"❌ {method} {endpoint} - Expected: {expected_status}, Got: {response.status_code}")
            print(f"   Error: {response.text[:200]}")
            return False
            
    except requests.exceptions.ConnectionError:
        print(f"❌ {method} {endpoint} - Connection refused (is monitoring server running?)")
        return False
    except Exception as e:
        print(f"❌ {method} {endpoint} - Error: {str(e)}")
        return False

def main():
    """Test all Memory & Errors API endpoints"""
    print("🧪 Testing Memory & Errors API - Day 4")
    print("=" * 50)
    
    # Test results tracker
    passed = 0
    total = 0
    
    # Memory API Tests
    print("\n🧠 MEMORY API TESTS")
    print("-" * 30)
    
    # GET /api/memory/status
    total += 1
    if test_endpoint("GET", "/api/memory/status"):
        passed += 1
    
    # POST /api/memory/cleanup
    total += 1
    if test_endpoint("POST", "/api/memory/cleanup"):
        passed += 1
    
    # Errors API Tests
    print("\n🚨 ERRORS API TESTS")
    print("-" * 30)
    
    # GET /api/errors/recent
    total += 1
    if test_endpoint("GET", "/api/errors/recent"):
        passed += 1
    
    # GET /api/errors/recent with limit
    total += 1
    if test_endpoint("GET", "/api/errors/recent?limit=10"):
        passed += 1
    
    # GET /api/errors/export-all
    total += 1
    if test_endpoint("GET", "/api/errors/export-all"):
        passed += 1
    
    # POST /api/errors/test_source/retry (placeholder)
    total += 1
    if test_endpoint("POST", "/api/errors/test_source/retry"):
        passed += 1
    
    # Articles API Tests (should still work)
    print("\n📰 ARTICLES API TESTS (Regression)")
    print("-" * 30)
    
    # GET /api/articles
    total += 1
    if test_endpoint("GET", "/api/articles?limit=5"):
        passed += 1
    
    # GET /api/articles/sources
    total += 1
    if test_endpoint("GET", "/api/articles/sources"):
        passed += 1
    
    # GET /api/articles/stats
    total += 1
    if test_endpoint("GET", "/api/articles/stats"):
        passed += 1
    
    # Summary
    print("\n" + "=" * 50)
    print(f"🧪 TEST RESULTS: {passed}/{total} passed ({passed/total*100:.1f}%)")
    
    if passed == total:
        print("🎉 All tests passed! Memory & Errors API is working correctly.")
        return 0
    else:
        print(f"⚠️  {total-passed} tests failed. Check the output above for details.")
        return 1

if __name__ == "__main__":
    sys.exit(main())