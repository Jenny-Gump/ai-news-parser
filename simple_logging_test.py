#!/usr/bin/env python3
"""
Simple test to quickly validate core logging functionality
"""

import os
import sys
import time
from pathlib import Path

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_basic_functionality():
    """Test basic logging functionality"""
    print("🧪 Testing basic logging functionality...")
    
    try:
        # Test imports
        print("✓ Testing imports...")
        from centralized_logging import LogConfig, configure_logging, CentralizedLogger
        print("✓ Basic imports successful")
        
        # Test configuration
        print("✓ Testing configuration...")
        config = LogConfig()
        configure_logging(config)
        print(f"✓ Configuration successful (log dir: {config.base_log_dir})")
        
        # Test logger creation
        print("✓ Testing logger creation...")
        logger = CentralizedLogger(config=config, name="simple_test")
        print("✓ Logger created successfully")
        
        # Test basic logging
        print("✓ Testing basic logging...")
        logger.info("Simple test message", test_id="simple_001")
        logger.warning("Simple warning message")
        logger.error("Simple error message", error_code=500)
        print("✓ Basic logging successful")
        
        # Test log files exist
        print("✓ Testing log files...")
        logs_dir = Path("logs")
        if logs_dir.exists():
            log_files = list(logs_dir.glob("*.log"))
            print(f"✓ Found {len(log_files)} log files: {[f.name for f in log_files[:5]]}")
        else:
            print("⚠ Log directory not found")
        
        print("✅ All basic tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_individual_components():
    """Test individual component imports"""
    print("\n🔧 Testing individual component imports...")
    
    components = [
        ("main.py", "main"),
        ("database.py", "database"), 
        ("firecrawl_service.py", "firecrawl_service"),
        ("content_validator.py", "content_validator"),
        ("news_parser.py", "news_parser")
    ]
    
    results = {}
    
    for file_name, module_name in components:
        try:
            __import__(module_name)
            results[module_name] = "✅ SUCCESS"
            print(f"✓ {file_name} imports successfully")
        except Exception as e:
            results[module_name] = f"❌ FAILED: {str(e)[:100]}"
            print(f"✗ {file_name} failed: {str(e)[:100]}")
    
    successful = sum(1 for r in results.values() if "SUCCESS" in r)
    print(f"\n📊 Component import results: {successful}/{len(components)} successful")
    
    return results

def test_performance_simple():
    """Simple performance test"""
    print("\n⚡ Testing logging performance...")
    
    try:
        from centralized_logging import LogConfig, CentralizedLogger
        
        config = LogConfig()
        logger = CentralizedLogger(config=config, name="perf_test")
        
        # Time 100 log operations
        start_time = time.time()
        for i in range(100):
            logger.debug(f"Performance test {i}", iteration=i)
        duration = time.time() - start_time
        
        avg_per_log = (duration / 100) * 1000  # ms per log
        
        print(f"✓ 100 log operations completed in {duration:.3f}s")
        print(f"✓ Average: {avg_per_log:.2f}ms per log entry")
        
        if avg_per_log < 10:  # Less than 10ms per log is good
            print("✅ Performance is acceptable")
            return True
        else:
            print("⚠ Performance may be slow")
            return False
            
    except Exception as e:
        print(f"❌ Performance test failed: {e}")
        return False

def main():
    """Run simple tests"""
    print("🚀 Starting simple logging system tests...\n")
    
    # Test basic functionality
    basic_success = test_basic_functionality()
    
    # Test component imports
    component_results = test_individual_components()
    
    # Test performance
    perf_success = test_performance_simple()
    
    # Summary
    print("\n" + "="*60)
    print("📋 TEST SUMMARY")
    print(f"Basic functionality: {'✅ PASS' if basic_success else '❌ FAIL'}")
    print(f"Performance test: {'✅ PASS' if perf_success else '❌ FAIL'}")
    print("\nComponent imports:")
    for module, result in component_results.items():
        print(f"  {module}: {result}")
    
    # Check log files
    logs_dir = Path("logs")
    if logs_dir.exists():
        log_files = list(logs_dir.glob("*.log"))
        non_empty_logs = [f for f in log_files if f.stat().st_size > 0]
        print(f"\nLog files: {len(log_files)} total, {len(non_empty_logs)} non-empty")
    
    print("\n🏁 Simple test completed!")
    
    return basic_success and perf_success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)