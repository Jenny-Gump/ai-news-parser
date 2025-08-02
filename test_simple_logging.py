#!/usr/bin/env python3
"""
Simple test to verify logging is working
"""

from centralized_logging import get_logger

# Create logger
logger = get_logger('simple_test')

# Test basic logging
logger.info("Testing logging system - this should appear in logs/ai_news_parser.log")
logger.warning("This is a warning message")
logger.error("This is an error message")

print("Test completed. Check logs/ai_news_parser.log")