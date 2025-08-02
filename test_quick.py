#!/usr/bin/env python3
"""Quick test to check logging without hanging"""

import os
os.environ['DISABLE_LOG_BUFFERING'] = '1'  # Disable buffering to prevent hanging

from centralized_logging import get_logger

logger = get_logger('quick_test')
logger.info("If you see this message, logging is working!")
print("Test completed successfully!")