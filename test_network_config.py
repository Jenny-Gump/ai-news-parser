#!/usr/bin/env python3
"""
Test script for network configuration
Tests timeouts, retry logic, and circuit breaker patterns
"""
import asyncio
from network_config import network_config


def test_timeout_configuration():
    """Test timeout configuration for different source types"""
    print("\n=== Testing Timeout Configuration ===")
    
    test_sources = [
        ('techcrunch_ai', 'metadata'),
        ('techcrunch_ai', 'content'),
        ('doaj', 'metadata'),
        ('bbc_tech', 'content'),
        ('huggingface', 'default'),
        ('unknown_source', 'content')
    ]
    
    for source_id, operation in test_sources:
        timeout = network_config.get_timeout_for_source(source_id, operation)
        print(f"{source_id} ({operation}): {timeout}s")


def test_retry_configuration():
    """Test retry configuration with different error scenarios"""
    print("\n=== Testing Retry Configuration ===")
    
    test_scenarios = [
        ('techcrunch', 0, None),
        ('techcrunch', 1, Exception("TimeoutError")),
        ('techcrunch', 2, Exception("429 Rate Limited")),
        ('meta_ai', 1, Exception("ERR_INTERNET_DISCONNECTED")),
        ('cohere', 2, Exception("503 Service Unavailable"))
    ]
    
    for source_id, attempt, error in test_scenarios:
        config = network_config.get_retry_config(source_id, attempt, error)
        should_retry = network_config.should_retry(source_id, attempt, error) if error else True
        print(f"\n{source_id} - Attempt {attempt + 1}:")
        print(f"  Error: {error}")
        print(f"  Should retry: {should_retry}")
        print(f"  Retry delay: {config['retry_delay']}s")


def test_circuit_breaker():
    """Test circuit breaker functionality"""
    print("\n=== Testing Circuit Breaker ===")
    
    source_id = 'test_source'
    breaker = network_config.get_circuit_breaker(source_id)
    
    print(f"\nInitial state: {breaker.state}")
    print(f"Is available: {breaker.is_available()}")
    
    # Simulate failures
    print("\nSimulating 5 failures...")
    for i in range(5):
        breaker.record_failure(Exception(f"Test failure {i + 1}"))
        print(f"  Failure {i + 1} - State: {breaker.state}, Available: {breaker.is_available()}")
    
    print(f"\nAfter 5 failures:")
    print(f"  State: {breaker.state}")
    print(f"  Is available: {breaker.is_available()}")
    print(f"  Recovery time: {breaker.recovery_time}")
    
    # Test recovery
    print("\nTesting recovery (simulating time passage)...")
    # In real scenario, we would wait for recovery_time
    # For testing, we'll manually transition
    breaker._transition_to_half_open()
    print(f"  State: {breaker.state}")
    print(f"  Is available: {breaker.is_available()}")
    
    # Simulate success
    print("\nSimulating successful request...")
    breaker.record_success()
    print(f"  State: {breaker.state}")
    print(f"  Is available: {breaker.is_available()}")


def test_unavailable_sources():
    """Test tracking of unavailable sources"""
    print("\n=== Testing Unavailable Sources Tracking ===")
    
    # Create some failures
    sources = ['failing_source_1', 'failing_source_2']
    
    for source in sources:
        breaker = network_config.get_circuit_breaker(source)
        # Force open the circuit
        for _ in range(5):
            breaker.record_failure(Exception("Test failure"))
    
    # Get unavailable sources
    unavailable = network_config.get_unavailable_sources()
    print(f"\nUnavailable sources: {len(unavailable)}")
    for source_id, info in unavailable.items():
        print(f"\n{source_id}:")
        print(f"  State: {info['state']}")
        print(f"  Failures: {info['failures']}")
        print(f"  Last failure: {info['last_failure']}")
        print(f"  Recovery time: {info['recovery_time']}")


async def test_timeout_in_action():
    """Test actual timeout behavior"""
    print("\n=== Testing Timeout in Action ===")
    
    async def simulate_request(source_id: str, delay: float):
        """Simulate a request with specified delay"""
        timeout = network_config.get_timeout_for_source(source_id, 'content')
        print(f"\n{source_id}: Timeout={timeout}s, Simulated delay={delay}s")
        
        try:
            await asyncio.wait_for(
                asyncio.sleep(delay),
                timeout=timeout
            )
            print(f"  ✓ Request completed successfully")
        except asyncio.TimeoutError:
            print(f"  ✗ Request timed out")
    
    # Test different scenarios
    await simulate_request('default_source', 25)  # Should succeed (30s timeout)
    await simulate_request('default_source', 35)  # Should timeout (30s timeout)
    await simulate_request('techcrunch_ai', 170)  # Should succeed (180s timeout)
    await simulate_request('techcrunch_ai', 190)  # Should timeout (180s timeout)


def main():
    """Run all tests"""
    print("Network Configuration Test Suite")
    print("=" * 50)
    
    test_timeout_configuration()
    test_retry_configuration()
    test_circuit_breaker()
    test_unavailable_sources()
    
    # Run async tests
    print("\n" + "=" * 50)
    asyncio.run(test_timeout_in_action())
    
    print("\n" + "=" * 50)
    print("All tests completed!")


if __name__ == "__main__":
    main()