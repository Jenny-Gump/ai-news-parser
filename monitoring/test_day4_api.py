#!/usr/bin/env python3
"""
Test script for Day 4 Memory & Errors API endpoints
"""
import requests
import json
from datetime import datetime

BASE_URL = "http://localhost:8001"

def test_memory_status():
    """Test GET /api/memory/status"""
    print("\n=== Testing Memory Status ===")
    try:
        response = requests.get(f"{BASE_URL}/api/memory/status")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Memory Status:")
            print(f"   System Memory: {data['system_memory']['used']}GB / {data['system_memory']['total']}GB ({data['system_memory']['percent']}%)")
            print(f"   Memory Status: {data['memory_status']}")
            print(f"   AI News Processes: {len(data['ainews_processes'])}")
            print(f"   Total AI News Memory: {data['total_ainews_memory_mb']}MB")
            
            if data['ainews_processes']:
                print("\n   Top AI News Processes:")
                for proc in data['ainews_processes'][:3]:
                    print(f"   - PID {proc['pid']}: {proc['name']} ({proc['memory_mb']}MB)")
        else:
            print(f"❌ Failed: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"❌ Error: {e}")

def test_recent_errors():
    """Test GET /api/errors/recent"""
    print("\n=== Testing Recent Errors ===")
    try:
        response = requests.get(f"{BASE_URL}/api/errors/recent?limit=10")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Recent Errors:")
            print(f"   Total Returned: {data['total_returned']}")
            print(f"   Timestamp: {data['timestamp']}")
            
            if data['errors']:
                print("\n   Latest Errors:")
                for err in data['errors'][:3]:
                    print(f"   - [{err['level']}] {err['timestamp']}: {err['message'][:50]}...")
                    if err['source_id']:
                        print(f"     Source: {err['source_id']}")
            else:
                print("   No recent errors found")
        else:
            print(f"❌ Failed: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"❌ Error: {e}")

def test_export_errors():
    """Test GET /api/errors/export-all"""
    print("\n=== Testing Export All Errors ===")
    try:
        response = requests.get(f"{BASE_URL}/api/errors/export-all")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Export Errors:")
            print(f"   Total Errors: {data['total_errors']}")
            
            # Show first few lines of export
            if data['formatted_text']:
                lines = data['formatted_text'].split('\n')[:10]
                print("\n   Export Preview:")
                for line in lines:
                    print(f"   {line}")
                print("   ...")
        else:
            print(f"❌ Failed: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"❌ Error: {e}")

def test_retry_source():
    """Test POST /api/errors/{source_id}/retry"""
    print("\n=== Testing Retry Source ===")
    try:
        # Test with a dummy source ID
        response = requests.post(f"{BASE_URL}/api/errors/techcrunch/retry")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Retry Source:")
            print(f"   Success: {data['success']}")
            print(f"   Message: {data['message']}")
            print(f"   Source ID: {data['source_id']}")
            print(f"   Timestamp: {data['timestamp']}")
        else:
            print(f"❌ Failed: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"❌ Error: {e}")

def main():
    print("=" * 60)
    print("Day 4 API Test - Memory & Errors Endpoints")
    print("=" * 60)
    print(f"Testing against: {BASE_URL}")
    print(f"Time: {datetime.now().isoformat()}")
    
    # Test all endpoints
    test_memory_status()
    test_recent_errors()
    test_export_errors()
    test_retry_source()
    
    print("\n" + "=" * 60)
    print("Test Complete!")
    print("=" * 60)

if __name__ == "__main__":
    main()