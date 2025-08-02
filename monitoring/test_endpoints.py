#!/usr/bin/env python3
"""Test script to check if API endpoints are working"""

import requests
import sys
import time
import subprocess
import os

def test_endpoints():
    # Start the monitoring server in background
    proc = subprocess.Popen([sys.executable, 'app.py'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    time.sleep(8)  # Give it time to start

    try:
        # Test the problematic endpoints
        base_url = 'http://127.0.0.1:8001'
        
        # Test /api/articles endpoint
        print('Testing /api/articles...')
        try:
            response = requests.get(f'{base_url}/api/articles', timeout=10)
            print(f'Status: {response.status_code}')
            if response.status_code != 200:
                print(f'Error: {response.text}')
            else:
                data = response.json()
                print(f'SUCCESS: /api/articles is working - found {len(data.get("articles", []))} articles')
        except Exception as e:
            print(f'ERROR: /api/articles failed: {e}')
        
        # Test /api/monitoring/sources/last-parsed endpoint
        print('\nTesting /api/monitoring/sources/last-parsed...')
        try:
            response = requests.get(f'{base_url}/api/monitoring/sources/last-parsed', timeout=10)
            print(f'Status: {response.status_code}')
            if response.status_code != 200:
                print(f'Error: {response.text}')
            else:
                data = response.json()
                print(f'SUCCESS: /api/monitoring/sources/last-parsed is working - found {len(data.get("sources", []))} sources')
        except Exception as e:
            print(f'ERROR: /api/monitoring/sources/last-parsed failed: {e}')

        # Test health endpoint
        print('\nTesting /health...')
        try:
            response = requests.get(f'{base_url}/health', timeout=10)
            print(f'Status: {response.status_code}')
            if response.status_code != 200:
                print(f'Error: {response.text}')
            else:
                print('SUCCESS: /health is working')
        except Exception as e:
            print(f'ERROR: /health failed: {e}')

    finally:
        # Clean up - kill the server
        proc.terminate()
        proc.wait()

if __name__ == "__main__":
    test_endpoints()