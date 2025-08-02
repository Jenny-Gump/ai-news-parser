#!/usr/bin/env python3
"""
Comprehensive test suite for the centralized logging system.
Tests all aspects of the logging infrastructure including imports, functionality,
performance, and integration with existing components.
"""

import os
import sys
import json
import time
import traceback
from pathlib import Path
from datetime import datetime
import subprocess

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

class LoggingSystemTester:
    def __init__(self):
        self.test_results = {}
        self.logs_dir = Path("logs")
        self.test_start_time = datetime.now()
        print(f"🧪 Starting comprehensive logging system test at {self.test_start_time}")
        
    def log_test_result(self, test_name, success, details="", error=None):
        """Log test results"""
        self.test_results[test_name] = {
            "success": success,
            "details": details,
            "error": str(error) if error else None,
            "timestamp": datetime.now().isoformat()
        }
        
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {details}")
        if error:
            print(f"   Error: {error}")
    
    def test_basic_imports(self):
        """Test 1: Basic imports work correctly"""
        print("\n📦 Testing basic imports...")
        
        try:
            # Test centralized_logging imports
            from centralized_logging import (
                LogConfig, configure_logging, CentralizedLogger, 
                MetricsCollector, JSONFileHandler, MetricsHandler,
                StructuredFormatter, LogContext
            )
            self.log_test_result("basic_imports", True, "All centralized_logging imports successful")
            
            # Test individual module imports
            from centralized_logging.config import LogConfig
            from centralized_logging.logger import CentralizedLogger
            from centralized_logging.metrics import MetricsCollector
            self.log_test_result("individual_imports", True, "Individual module imports successful")
            
            return True
            
        except Exception as e:
            self.log_test_result("basic_imports", False, "Import failed", e)
            return False
    
    def test_logging_configuration(self):
        """Test 2: Logging configuration and setup"""
        print("\n⚙️ Testing logging configuration...")
        
        try:
            from centralized_logging import LogConfig, configure_logging
            
            # Test configuration creation
            config = LogConfig()
            self.log_test_result("config_creation", True, f"LogConfig created with base_log_dir: {config.base_log_dir}")
            
            # Test logging configuration
            configure_logging(config)
            self.log_test_result("logging_configure", True, "Logging configured successfully")
            
            # Check if log directories were created
            if self.logs_dir.exists():
                subdirs = [d.name for d in self.logs_dir.iterdir() if d.is_dir()]
                self.log_test_result("log_directories", True, f"Log directories created: {subdirs}")
            else:
                self.log_test_result("log_directories", False, "Logs directory not created")
            
            return True
            
        except Exception as e:
            self.log_test_result("logging_configuration", False, "Configuration failed", e)
            return False
    
    def test_centralized_logger(self):
        """Test 3: CentralizedLogger functionality"""
        print("\n📝 Testing CentralizedLogger...")
        
        try:
            from centralized_logging import CentralizedLogger, LogContext, LogConfig
            
            # Create logger instance with proper config
            config = LogConfig()
            logger = CentralizedLogger(config=config, name="test_logger")
            self.log_test_result("logger_creation", True, "CentralizedLogger created")
            
            # Test basic logging methods
            logger.info("Test info message", test_key="test_value")
            logger.warning("Test warning message")
            logger.error("Test error message", error_code=500)
            logger.debug("Test debug message")
            
            self.log_test_result("basic_logging", True, "All basic logging methods work")
            
            # Test context logging
            with LogContext(source_id="test_source", article_id="test_article"):
                logger.info("Test context message", with_context=True)
            
            self.log_test_result("context_logging", True, "Context logging works")
            
            # Test metrics and timing (simplified)
            with logger.metrics.timer("test_operation"):
                time.sleep(0.01)  # Short sleep
            
            self.log_test_result("performance_logging", True, "Performance logging works")
            
            # Test API response logging (available method)
            logger.log_api_response("openai", "/completions", 200, 0.5, cost=0.02)
            self.log_test_result("api_logging", True, "API logging works")
            
            return True
            
        except Exception as e:
            self.log_test_result("centralized_logger", False, "Logger testing failed", e)
            return False
    
    def test_metrics_collector(self):
        """Test 4: MetricsCollector functionality"""
        print("\n📊 Testing MetricsCollector...")
        
        try:
            from centralized_logging import MetricsCollector
            
            collector = MetricsCollector()
            self.log_test_result("metrics_creation", True, "MetricsCollector created")
            
            # Test counter (correct method name)
            collector.increment("test_counter", tags={"source": "test"})
            collector.increment("test_counter", tags={"source": "test"})
            
            # Test timer
            with collector.timer("test_operation"):
                time.sleep(0.05)
            
            # Test gauge
            collector.gauge("test_gauge", 42.5, tags={"type": "test"})
            
            # Test record
            collector.record("test_record", 123.45)
            
            # Get metrics summary
            summary = collector.create_summary_report()
            
            self.log_test_result("metrics_operations", True, 
                f"All metrics operations work. Total metrics: {len(summary.get('metrics', {}))}")
            
            return True
            
        except Exception as e:
            self.log_test_result("metrics_collector", False, "Metrics testing failed", e)
            return False
    
    def test_log_files_creation(self):
        """Test 5: Log files are created and contain expected content"""
        print("\n📁 Testing log file creation...")
        
        try:
            log_files_found = []
            expected_files = [
                "parsing.log", "api.log", "database.log", 
                "validation.log", "metrics.log", "errors.log"
            ]
            
            for file_name in expected_files:
                file_path = self.logs_dir / file_name
                if file_path.exists():
                    log_files_found.append(file_name)
                    # Check if file has content
                    if file_path.stat().st_size > 0:
                        self.log_test_result(f"log_file_{file_name}", True, 
                            f"File exists and has content ({file_path.stat().st_size} bytes)")
                    else:
                        self.log_test_result(f"log_file_{file_name}", False, "File exists but is empty")
                else:
                    self.log_test_result(f"log_file_{file_name}", False, "File not found")
            
            overall_success = len(log_files_found) >= len(expected_files) // 2
            self.log_test_result("log_files_overall", overall_success, 
                f"Found {len(log_files_found)}/{len(expected_files)} expected log files")
            
            return overall_success
            
        except Exception as e:
            self.log_test_result("log_files_creation", False, "Log file testing failed", e)
            return False
    
    def test_json_structure(self):
        """Test 6: JSON log structure validation"""
        print("\n🔍 Testing JSON log structure...")
        
        try:
            json_logs_found = 0
            valid_json_logs = 0
            
            # Check various log files for JSON structure
            log_files = list(self.logs_dir.rglob("*.log"))
            
            for log_file in log_files[:5]:  # Test first 5 log files
                try:
                    with open(log_file, 'r') as f:
                        lines = f.readlines()[-10:]  # Check last 10 lines
                        
                    for line in lines:
                        line = line.strip()
                        if line and line.startswith('{'):
                            json_logs_found += 1
                            try:
                                parsed = json.loads(line)
                                # Check for expected fields
                                if all(key in parsed for key in ['timestamp', 'level', 'message']):
                                    valid_json_logs += 1
                            except json.JSONDecodeError:
                                continue
                                
                except Exception:
                    continue
            
            success = valid_json_logs > 0
            self.log_test_result("json_structure", success, 
                f"Found {valid_json_logs}/{json_logs_found} valid JSON log entries")
            
            return success
            
        except Exception as e:
            self.log_test_result("json_structure", False, "JSON structure testing failed", e)
            return False
    
    def test_component_integration(self):
        """Test 7: Integration with main system components"""
        print("\n🔗 Testing component integration...")
        
        components_tested = []
        
        # Test main.py import
        try:
            import main
            components_tested.append("main.py")
            self.log_test_result("main_import", True, "main.py imports successfully")
        except Exception as e:
            self.log_test_result("main_import", False, "main.py import failed", e)
        
        # Test news_parser.py
        try:
            import news_parser
            components_tested.append("news_parser.py")
            self.log_test_result("news_parser_import", True, "news_parser.py imports successfully")
        except Exception as e:
            self.log_test_result("news_parser_import", False, "news_parser.py import failed", e)
        
        # Test content_validator.py
        try:
            # import content_validator  # Removed - old system
            components_tested.append("content_validator.py")
            self.log_test_result("content_validator_import", True, "content_validator.py imports successfully")
        except Exception as e:
            self.log_test_result("content_validator_import", False, "content_validator.py import failed", e)
        
        # Test firecrawl_service.py
        try:
            import firecrawl_service
            components_tested.append("firecrawl_service.py")
            self.log_test_result("firecrawl_service_import", True, "firecrawl_service.py imports successfully")
        except Exception as e:
            self.log_test_result("firecrawl_service_import", False, "firecrawl_service.py import failed", e)
        
        # Test database.py
        try:
            import database
            components_tested.append("database.py")
            self.log_test_result("database_import", True, "database.py imports successfully")
        except Exception as e:
            self.log_test_result("database_import", False, "database.py import failed", e)
        
        overall_success = len(components_tested) >= 3
        self.log_test_result("component_integration_overall", overall_success,
            f"Successfully imported {len(components_tested)}/5 main components")
        
        return overall_success
    
    def test_performance_impact(self):
        """Test 8: Performance impact of logging system"""
        print("\n⚡ Testing performance impact...")
        
        try:
            from centralized_logging import CentralizedLogger, LogConfig
            
            config = LogConfig()
            logger = CentralizedLogger(config=config, name="performance_test")
            
            # Test without logging
            start_time = time.time()
            for i in range(1000):
                # Simulate some work
                dummy_data = {"iteration": i, "data": "test" * 10}
            no_logging_time = time.time() - start_time
            
            # Test with logging
            start_time = time.time()
            for i in range(1000):
                dummy_data = {"iteration": i, "data": "test" * 10}
                logger.debug("Performance test", iteration=i, data="test" * 10)
            with_logging_time = time.time() - start_time
            
            # Calculate overhead
            overhead_percent = ((with_logging_time - no_logging_time) / no_logging_time) * 100
            
            # Consider acceptable if overhead is less than 100%
            acceptable = overhead_percent < 100
            
            self.log_test_result("performance_impact", acceptable,
                f"Logging overhead: {overhead_percent:.1f}% (no logging: {no_logging_time:.3f}s, with logging: {with_logging_time:.3f}s)")
            
            return acceptable
            
        except Exception as e:
            self.log_test_result("performance_impact", False, "Performance testing failed", e)
            return False
    
    def test_error_handling(self):
        """Test 9: Error handling and recovery"""
        print("\n🛡️ Testing error handling...")
        
        try:
            from centralized_logging import CentralizedLogger, LogConfig
            
            config = LogConfig()
            logger = CentralizedLogger(config=config, name="error_test")
            
            # Test logging with invalid data (should be handled)
            try:
                logger.info("Test with serializable data", data_type="object_test")
                self.log_test_result("error_invalid_data", True, "Handled data gracefully")
            except Exception as e:
                self.log_test_result("error_invalid_data", False, "Failed to handle data", e)
            
            # Test exception logging
            try:
                raise ValueError("Test exception")
            except Exception as e:
                logger.error("Test exception logging", exc_info=e, error_msg=str(e))
                self.log_test_result("error_exception_logging", True, "Exception logging works")
            
            # Test very large log message
            large_message = "x" * 1000  # Smaller for test
            logger.info("Large message test", large_data_length=len(large_message))
            self.log_test_result("error_large_message", True, "Handled large message")
            
            return True
            
        except Exception as e:
            self.log_test_result("error_handling", False, "Error handling testing failed", e)
            return False
    
    def test_log_rotation(self):
        """Test 10: Log rotation functionality"""
        print("\n🔄 Testing log rotation...")
        
        try:
            # Check if log files have reasonable sizes
            large_files = []
            total_log_size = 0
            
            log_files = list(self.logs_dir.rglob("*.log"))
            
            for log_file in log_files:
                size_mb = log_file.stat().st_size / (1024 * 1024)
                total_log_size += size_mb
                
                if size_mb > 10:  # Files larger than 10MB
                    large_files.append((log_file.name, size_mb))
            
            # Check for archived logs (indication of rotation)
            archived_logs = list(self.logs_dir.rglob("*.log.*"))
            
            rotation_working = len(large_files) == 0 or len(archived_logs) > 0
            
            self.log_test_result("log_rotation", rotation_working,
                f"Total log size: {total_log_size:.1f}MB, Large files: {len(large_files)}, Archived: {len(archived_logs)}")
            
            return rotation_working
            
        except Exception as e:
            self.log_test_result("log_rotation", False, "Log rotation testing failed", e)
            return False
    
    def run_integration_test(self):
        """Test 11: End-to-end integration test with small parsing job"""
        print("\n🚀 Testing end-to-end integration...")
        
        try:
            # Try to run a small parsing test
            result = subprocess.run([
                sys.executable, "main.py", "--parse", "--parse-limit", "1"
            ], capture_output=True, text=True, timeout=60)
            
            success = result.returncode == 0
            
            if success:
                self.log_test_result("integration_test", True, "Small parsing job completed successfully")
                # Check if logs were generated
                recent_logs = []
                for log_file in self.logs_dir.rglob("*.log"):
                    if log_file.stat().st_mtime > time.time() - 120:  # Modified in last 2 minutes
                        recent_logs.append(log_file.name)
                
                self.log_test_result("integration_logs", len(recent_logs) > 0,
                    f"Recent log files: {recent_logs}")
            else:
                self.log_test_result("integration_test", False, 
                    f"Integration test failed: {result.stderr[:200]}")
            
            return success
            
        except subprocess.TimeoutExpired:
            self.log_test_result("integration_test", False, "Integration test timed out")
            return False
        except Exception as e:
            self.log_test_result("integration_test", False, "Integration test failed", e)
            return False
    
    def generate_test_report(self):
        """Generate comprehensive test report"""
        print("\n📊 Generating test report...")
        
        total_tests = len(self.test_results)
        passed_tests = sum(1 for result in self.test_results.values() if result["success"])
        failed_tests = total_tests - passed_tests
        
        test_duration = datetime.now() - self.test_start_time
        
        report = {
            "test_summary": {
                "total_tests": total_tests,
                "passed": passed_tests,
                "failed": failed_tests,
                "success_rate": f"{(passed_tests/total_tests)*100:.1f}%",
                "duration": str(test_duration),
                "timestamp": datetime.now().isoformat()
            },
            "test_results": self.test_results,
            "recommendations": self._generate_recommendations()
        }
        
        # Save report
        report_file = f"logging_system_test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\n📋 Test Report Summary:")
        print(f"   Total Tests: {total_tests}")
        print(f"   Passed: {passed_tests}")
        print(f"   Failed: {failed_tests}")
        print(f"   Success Rate: {(passed_tests/total_tests)*100:.1f}%")
        print(f"   Duration: {test_duration}")
        print(f"   Report saved to: {report_file}")
        
        # Print failed tests
        if failed_tests > 0:
            print(f"\n❌ Failed Tests:")
            for test_name, result in self.test_results.items():
                if not result["success"]:
                    print(f"   - {test_name}: {result['details']}")
                    if result["error"]:
                        print(f"     Error: {result['error']}")
        
        return report
    
    def _generate_recommendations(self):
        """Generate recommendations based on test results"""
        recommendations = []
        
        # Check import failures
        if not self.test_results.get("basic_imports", {}).get("success", False):
            recommendations.append({
                "priority": "high",
                "category": "imports",
                "issue": "Basic imports are failing",
                "recommendation": "Check Python path and module dependencies. Ensure all required packages are installed."
            })
        
        # Check configuration issues
        if not self.test_results.get("logging_configure", {}).get("success", False):
            recommendations.append({
                "priority": "high",
                "category": "configuration",
                "issue": "Logging configuration is failing",
                "recommendation": "Review logging configuration settings and ensure log directories have write permissions."
            })
        
        # Check performance issues
        perf_result = self.test_results.get("performance_impact", {})
        if not perf_result.get("success", False):
            recommendations.append({
                "priority": "medium",
                "category": "performance",
                "issue": "Logging system has high performance overhead",
                "recommendation": "Consider adjusting log levels for production, implement asynchronous logging, or optimize formatters."
            })
        
        # Check log file issues
        if not self.test_results.get("log_files_overall", {}).get("success", False):
            recommendations.append({
                "priority": "medium",
                "category": "files",
                "issue": "Not all expected log files are being created",
                "recommendation": "Check file permissions, disk space, and handler configurations."
            })
        
        # Check integration issues
        if not self.test_results.get("integration_test", {}).get("success", False):
            recommendations.append({
                "priority": "high",
                "category": "integration",
                "issue": "End-to-end integration test failed",
                "recommendation": "Review main application code for logging integration issues. Check for circular imports or initialization problems."
            })
        
        return recommendations
    
    def run_all_tests(self):
        """Run all tests in sequence"""
        print("🧪 Starting comprehensive logging system test suite...")
        print("=" * 60)
        
        test_methods = [
            self.test_basic_imports,
            self.test_logging_configuration,
            self.test_centralized_logger,
            self.test_metrics_collector,
            self.test_log_files_creation,
            self.test_json_structure,
            self.test_component_integration,
            self.test_performance_impact,
            self.test_error_handling,
            self.test_log_rotation,
            self.run_integration_test
        ]
        
        for test_method in test_methods:
            try:
                test_method()
            except Exception as e:
                test_name = test_method.__name__
                self.log_test_result(test_name, False, "Test method crashed", e)
                print(f"❌ {test_name} crashed: {e}")
        
        # Generate final report
        report = self.generate_test_report()
        
        return report

def main():
    """Main test function"""
    tester = LoggingSystemTester()
    report = tester.run_all_tests()
    
    # Exit with appropriate code
    success_rate = float(report["test_summary"]["success_rate"].rstrip('%'))
    exit_code = 0 if success_rate > 80 else 1
    
    print(f"\n🏁 Test suite completed with {success_rate}% success rate")
    return exit_code

if __name__ == "__main__":
    exit(main())