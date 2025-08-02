#!/usr/bin/env python3
"""Test script to generate logs for monitoring system"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from centralized_logging.logger import get_logger
import time
import random

# Get different loggers
main_logger = get_logger('test.main')
parser_logger = get_logger('test.parser')
db_logger = get_logger('test.database')
api_logger = get_logger('test.api')

def generate_test_logs():
    """Generate various test logs"""
    
    # Info logs
    main_logger.info("Starting test log generation")
    parser_logger.info("Parsing test article from example.com")
    db_logger.info("Connected to database successfully")
    api_logger.info("API request completed in 250ms")
    
    # Debug logs
    main_logger.debug("Debug: Processing item 1 of 10")
    parser_logger.debug("Debug: Extracted title: 'Test Article'")
    
    # Warning logs
    main_logger.warning("Warning: Memory usage is at 75%")
    parser_logger.warning("Warning: Slow response from source (5s)")
    db_logger.warning("Warning: Query took longer than expected")
    
    # Error logs
    main_logger.error("Error: Failed to connect to example.com")
    parser_logger.error("Error: Invalid JSON in response")
    api_logger.error("Error: Rate limit exceeded")
    
    # Simulate ongoing activity
    sources = ['techcrunch', 'verge', 'wired', 'arstechnica']
    activities = ['parsing', 'validating', 'storing', 'processing']
    
    for i in range(20):
        source = random.choice(sources)
        activity = random.choice(activities)
        
        if random.random() > 0.8:
            parser_logger.error(f"Failed {activity} article from {source}")
        elif random.random() > 0.6:
            parser_logger.warning(f"Slow {activity} for {source} (took {random.randint(3, 10)}s)")
        else:
            parser_logger.info(f"Successfully {activity} article from {source}")
        
        time.sleep(0.5)

if __name__ == "__main__":
    print("Generating test logs...")
    generate_test_logs()
    print("Test logs generated!")