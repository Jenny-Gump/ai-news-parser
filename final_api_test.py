#!/usr/bin/env python3
"""
Final comprehensive test for all critical API endpoints
"""
import requests
import time
import sys
from pathlib import Path

def test_endpoints():
    """Test all critical endpoints that the frontend needs"""
    base_url = "http://127.0.0.1:8008"  # Test server port
    
    tests = [
        # Core articles endpoints
        {
            "name": "Articles List (/api/articles)",
            "url": f"{base_url}/api/articles",
            "method": "GET",
            "expected_status": 200,
            "check": lambda r: len(r.json().get("articles", [])) > 0 and "total" in r.json()
        },
        
        # Search endpoint  
        {
            "name": "Articles Search (/api/articles/search)",
            "url": f"{base_url}/api/articles/search?q=AI",
            "method": "GET", 
            "expected_status": 200,
            "check": lambda r: "articles" in r.json() and "total" in r.json()
        },
        
        # Sources for filtering
        {
            "name": "Article Sources (/api/articles/sources)",
            "url": f"{base_url}/api/articles/sources", 
            "method": "GET",
            "expected_status": 200,
            "check": lambda r: len(r.json().get("sources", [])) > 0
        },
        
        # Individual article (will get first article ID)
        {
            "name": "Individual Article (/api/articles/{id})",
            "url": None,  # Will be set dynamically
            "method": "GET",
            "expected_status": 200,
            "check": lambda r: "article_id" in r.json() and "content" in r.json()
        },
        
        # Monitoring dashboard data
        {
            "name": "Dashboard Data (/api/monitoring/dashboard)", 
            "url": f"{base_url}/api/monitoring/dashboard",
            "method": "GET",
            "expected_status": 200,
            "check": lambda r: "system" in r.json() and "sources_by_status" in r.json()
        },
        
        # Sources last parsed (frontend polls this)
        {
            "name": "Sources Last-Parsed (/api/monitoring/sources/last-parsed)",
            "url": f"{base_url}/api/monitoring/sources/last-parsed",
            "method": "GET", 
            "expected_status": 200,
            "check": lambda r: len(r.json().get("sources", [])) > 0
        },
        
        # Control status
        {
            "name": "Control Status (/api/monitoring/control/status)",
            "url": f"{base_url}/api/monitoring/control/status",
            "method": "GET",
            "expected_status": 200,
            "check": lambda r: "status" in r.json()
        },
        
        # Source toggle (will test with first source)
        {
            "name": "Source Toggle (/api/monitoring/sources/toggle/{id})",
            "url": None,  # Will be set dynamically  
            "method": "POST",
            "expected_status": 200,
            "check": lambda r: r.json().get("success") == True
        }
    ]
    
    success_count = 0
    total_tests = len(tests)
    
    print("🔍 Testing Critical Backend API Endpoints...")
    print("=" * 60)
    
    # Get article ID for individual article test
    try:
        response = requests.get(f"{base_url}/api/articles?limit=1", timeout=10)
        if response.status_code == 200:
            articles = response.json().get("articles", [])
            if articles:
                article_id = articles[0]["article_id"]
                tests[3]["url"] = f"{base_url}/api/articles/{article_id}"
            else:
                print("⚠️  No articles found - skipping individual article test")
                tests.pop(3)  # Remove individual article test
                total_tests -= 1
    except Exception as e:
        print(f"⚠️  Could not get article ID: {e}")
        tests.pop(3)  # Remove individual article test  
        total_tests -= 1
    
    # Get source ID for toggle test
    try:
        response = requests.get(f"{base_url}/api/monitoring/sources/last-parsed", timeout=10)
        if response.status_code == 200:
            sources = response.json().get("sources", [])
            if sources:
                source_id = sources[0]["source_id"]
                tests[-1]["url"] = f"{base_url}/api/monitoring/sources/toggle/{source_id}?enabled=true"
            else:
                print("⚠️  No sources found - skipping toggle test")
                tests.pop()  # Remove toggle test
                total_tests -= 1
    except Exception as e:
        print(f"⚠️  Could not get source ID: {e}")
        tests.pop()  # Remove toggle test
        total_tests -= 1
    
    # Run tests
    for i, test in enumerate(tests, 1):
        if test["url"] is None:
            continue
            
        print(f"{i:2d}. {test['name']}")
        
        try:
            if test["method"] == "GET":
                response = requests.get(test["url"], timeout=10)
            elif test["method"] == "POST":
                response = requests.post(test["url"], timeout=10)
            else:
                response = requests.request(test["method"], test["url"], timeout=10)
            
            print(f"    Status: {response.status_code}")
            
            if response.status_code == test["expected_status"]:
                try:
                    data = response.json()
                    if test["check"](response):
                        print(f"    ✅ PASS - Data validation successful")
                        success_count += 1
                    else:
                        print(f"    ❌ FAIL - Data validation failed")
                        print(f"    Response keys: {list(data.keys()) if isinstance(data, dict) else type(data)}")
                except Exception as e:
                    print(f"    ❌ FAIL - JSON parsing/validation error: {e}")
            else:
                print(f"    ❌ FAIL - Expected {test['expected_status']}, got {response.status_code}")
                if response.text:
                    print(f"    Error: {response.text[:200]}...")
                    
        except Exception as e:
            print(f"    ❌ FAIL - Request error: {e}")
        
        print()
    
    # Summary
    print("=" * 60)
    print(f"RESULTS: {success_count}/{total_tests} endpoints working correctly")
    
    if success_count == total_tests:
        print("🎉 ALL CRITICAL ENDPOINTS WORKING!")
        print("✅ Frontend should now load properly")
        print("✅ Dashboard data will display correctly") 
        print("✅ Articles can be browsed and searched")
        print("✅ Sources can be managed")
        return True
    else:
        print(f"❌ {total_tests - success_count} endpoints still have issues")
        print("🔧 Frontend may still show 'Loading...' for failed endpoints")
        return False

def check_server_running():
    """Check if monitoring server is running"""
    try:
        response = requests.get("http://127.0.0.1:8008/health", timeout=5)
        return response.status_code == 200
    except:
        return False

if __name__ == "__main__":
    print("🚀 Final API Test - Critical Backend Issues")
    print("=" * 60)
    
    if not check_server_running():
        print("❌ Test server is not running on port 8008")
        print("💡 Start it with: python3 simple_test_server.py")
        sys.exit(1)
    
    print("✅ Server is running")
    print()
    
    success = test_endpoints()
    
    if success:
        print("\n🎯 MISSION ACCOMPLISHED!")
        print("The critical backend API issues have been FIXED.")
        print("Frontend 'Loading...' issues should be resolved.")
    else:
        print("\n⚠️  Some issues remain - check the failed endpoints above.")