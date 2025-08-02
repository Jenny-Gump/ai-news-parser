#!/usr/bin/env python3
"""Direct test of the sources endpoint"""

import sys
sys.path.append('..')

import asyncio
from monitoring.api import get_all_last_parsed, set_monitoring_db
from monitoring.database import MonitoringDatabase

async def test_endpoint():
    # Set up database
    db = MonitoringDatabase('data/monitoring.db')
    set_monitoring_db(db)
    
    print("Testing get_all_last_parsed() directly...")
    try:
        result = await get_all_last_parsed()
        print(f"SUCCESS: {result}")
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_endpoint())