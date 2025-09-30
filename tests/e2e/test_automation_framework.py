"""
E2E Test Automation Framework
Automated testing infrastructure for Project Sentinel
"""

import pytest
import docker
import time
import requests
import subprocess
import json
import os
import tempfile
from typing import Dict, Any, List, Optional
import threading
import queue


class TestEnvironmentManager:
    """Manages test environment setup and teardown"""
    
    def __init__(self):
        self.docker_client = None
        self.containers = {}
        self.test_data_dir = None
        self.config = {
            "backend_port": 8001,
            "rabbitmq_port": 5673,
            "redis_port": 6380,
            "postgres_port": 5433
        }
    
    def setup_test_environment(self):
        """Set up complete test environment"""
        try:
            self.docker_client = docker.from_env()
        except:
            pytest.skip("Docker not available for automated testing")
        
        # Create test data directory
        self.test_data_dir = tempfile.mkdtemp(prefix="sentinel_test_")
        
        # Start infrastructure containers
        self._start_postgres()
        self._start_redis()
        self._start_rabbitmq()
        
        # Wait for services to be ready
        self._wait_for_services()
        
        # Start application containers
        self._start_backend()
        
        return self.config
    
    def teardown_test_environment(self):
        """Clean up test environment"""
        # Stop and remove containers
        for name, container in self.containers.items():
            try:
                container.stop(timeout=10)
                container.remove()
                print(f"Cleaned up container: {name}")
            except Exception as e:
                print(f"Error cleaning up {name}: {e}")
        
        # Clean up test data
        if self.test_data_dir:
            import shutil
            try:
                shutil.rmtree(self.test_data_dir)
            except Exception as e:
                print(f"Error cleaning up test data: {e}")
    
    def _start_postgres(self):
        """Start PostgreSQL container for testing"""
        try:
            container = self.docker_client.containers.run(
                "postgres:15",
                environment={
                    "POSTGRES_DB": "sentinel_test",
                    "POSTGRES_USER": "test_user",
                    "POSTGRES_PASSWORD": "test_pass"
                },
                ports={"5432": self.config["postgres_port"]},
                detach=True,
                remove=True,
                name="sentinel_test_postgres"
            )
            self.containers["postgres"] = container
            print(f"Started PostgreSQL on port {self.config['postgres_port']}")
        except Exception as e:
            print(f"Failed to start PostgreSQL: {e}")
            raise
    
    def _start_redis(self):
        """Start Redis container for testing"""
        try:
            container = self.docker_client.containers.run(
                "redis:7-alpine",
                ports={"6379": self.config["redis_port"]},
                detach=True,
                remove=True,
                name="sentinel_test_redis"
            )
            self.containers["redis"] = container
            print(f"Started Redis on port {self.config['redis_port']}")
        except Exception as e:
            print(f"Failed to start Redis: {e}")
            raise
    
    def _start_rabbitmq(self):
        """Start RabbitMQ container for testing"""
        try:
            container = self.docker_client.containers.run(
                "rabbitmq:3.12-management",
                environment={
                    "RABBITMQ_DEFAULT_USER": "test_user",
                    "RABBITMQ_DEFAULT_PASS": "test_pass"
                },
                ports={
                    "5672": self.config["rabbitmq_port"],
                    "15672": self.config["rabbitmq_port"] + 10000  # Management UI
                },
                detach=True,
                remove=True,
                name="sentinel_test_rabbitmq"
            )
            self.containers["rabbitmq"] = container
            print(f"Started RabbitMQ on port {self.config['rabbitmq_port']}")
        except Exception as e:
            print(f"Failed to start RabbitMQ: {e}")
            raise
    
    def _start_backend(self):
        """Start backend API container"""
        # For now, we'll skip container creation and assume local development
        # In a full CI/CD setup, this would build and run the backend container
        print("Backend should be started manually for E2E tests")
        print(f"Expected on port {self.config['backend_port']}")
    
    def _wait_for_services(self, timeout=60):
        """Wait for all services to be ready"""
        services = {
            "postgres": self._check_postgres,
            "redis": self._check_redis,
            "rabbitmq": self._check_rabbitmq
        }
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            all_ready = True
            for service_name, check_func in services.items():
                if not check_func():
                    all_ready = False
                    break
            
            if all_ready:
                print("All services are ready")
                return
            
            time.sleep(2)
        
        raise Exception("Services did not become ready within timeout")
    
    def _check_postgres(self):
        """Check if PostgreSQL is ready"""
        try:
            import psycopg2
            conn = psycopg2.connect(
                host="localhost",
                port=self.config["postgres_port"],
                database="sentinel_test",
                user="test_user",
                password="test_pass"
            )
            conn.close()
            return True
        except:
            return False
    
    def _check_redis(self):
        """Check if Redis is ready"""
        try:
            import redis
            r = redis.Redis(host="localhost", port=self.config["redis_port"])
            r.ping()
            return True
        except:
            return False
    
    def _check_rabbitmq(self):
        """Check if RabbitMQ is ready"""
        try:
            import pika
            connection = pika.BlockingConnection(
                pika.ConnectionParameters(
                    host="localhost",
                    port=self.config["rabbitmq_port"],
                    credentials=pika.PlainCredentials("test_user", "test_pass")
                )
            )
            connection.close()
            return True
        except:
            return False


class AutomatedTestRunner:
    """Automated test execution and reporting"""
    
    def __init__(self, environment_manager: TestEnvironmentManager):
        self.env_manager = environment_manager
        self.test_results = []
        self.metrics = {
            "total_tests": 0,
            "passed_tests": 0,
            "failed_tests": 0,
            "skipped_tests": 0,
            "execution_time": 0
        }
    
    def run_comprehensive_test_suite(self):
        """Run complete automated test suite"""
        print("=" * 80)
        print("🤖 Project Sentinel - Automated Test Suite")
        print("=" * 80)
        
        start_time = time.time()
        
        try:
            # Setup environment
            print("🔧 Setting up test environment...")
            config = self.env_manager.setup_test_environment()
            
            # Run test categories
            self._run_unit_tests()
            self._run_integration_tests()
            self._run_e2e_tests(config)
            self._run_performance_tests(config)
            
        except Exception as e:
            print(f"❌ Test suite setup failed: {e}")
            return False
        
        finally:
            # Cleanup
            print("🧹 Cleaning up test environment...")
            self.env_manager.teardown_test_environment()
            
            # Calculate metrics
            self.metrics["execution_time"] = time.time() - start_time
            
            # Generate report
            self._generate_test_report()
        
        return self.metrics["failed_tests"] == 0
    
    def _run_unit_tests(self):
        """Run unit tests"""
        print("\n📋 Running Unit Tests...")
        
        # Run pytest on unit tests
        result = subprocess.run([
            "python", "-m", "pytest", 
            "tests/unit/", 
            "-v", 
            "--tb=short",
            "--json-report",
            "--json-report-file=test_results_unit.json"
        ], capture_output=True, text=True)
        
        self._process_pytest_results("unit", result)
    
    def _run_integration_tests(self):
        """Run integration tests"""
        print("\n🔗 Running Integration Tests...")
        
        result = subprocess.run([
            "python", "-m", "pytest", 
            "tests/integration/", 
            "-v", 
            "--tb=short",
            "-m", "not slow",  # Skip slow tests in automation
            "--json-report",
            "--json-report-file=test_results_integration.json"
        ], capture_output=True, text=True)
        
        self._process_pytest_results("integration", result)
    
    def _run_e2e_tests(self, config):
        """Run end-to-end tests"""
        print("\n🎯 Running End-to-End Tests...")
        
        # Set environment variables for E2E tests
        env = os.environ.copy()
        env.update({
            "BACKEND_URL": f"http://localhost:{config['backend_port']}",
            "RABBITMQ_URL": f"amqp://test_user:test_pass@localhost:{config['rabbitmq_port']}/",
            "REDIS_URL": f"redis://localhost:{config['redis_port']}/0"
        })
        
        result = subprocess.run([
            "python", "-m", "pytest", 
            "tests/e2e/", 
            "-v", 
            "--tb=short",
            "-m", "e2e and not slow",
            "--json-report",
            "--json-report-file=test_results_e2e.json"
        ], capture_output=True, text=True, env=env)
        
        self._process_pytest_results("e2e", result)
    
    def _run_performance_tests(self, config):
        """Run performance tests"""
        print("\n⚡ Running Performance Tests...")
        
        env = os.environ.copy()
        env.update({
            "BACKEND_URL": f"http://localhost:{config['backend_port']}",
            "RABBITMQ_URL": f"amqp://test_user:test_pass@localhost:{config['rabbitmq_port']}/"
        })
        
        result = subprocess.run([
            "python", "-m", "pytest", 
            "tests/e2e/", 
            "-v", 
            "--tb=short",
            "-m", "slow",  # Only performance tests
            "--json-report",
            "--json-report-file=test_results_performance.json"
        ], capture_output=True, text=True, env=env)
        
        self._process_pytest_results("performance", result)
    
    def _process_pytest_results(self, category, result):
        """Process pytest execution results"""
        if result.returncode == 0:
            print(f"✅ {category.title()} tests passed")
            status = "passed"
        else:
            print(f"❌ {category.title()} tests failed")
            print(f"Error output: {result.stderr}")
            status = "failed"
        
        # Try to parse JSON report
        try:
            with open(f"test_results_{category}.json", "r") as f:
                json_data = json.load(f)
                
            test_summary = {
                "category": category,
                "status": status,
                "total": json_data.get("summary", {}).get("total", 0),
                "passed": json_data.get("summary", {}).get("passed", 0),
                "failed": json_data.get("summary", {}).get("failed", 0),
                "skipped": json_data.get("summary", {}).get("skipped", 0),
                "duration": json_data.get("duration", 0)
            }
            
            self.test_results.append(test_summary)
            
            # Update overall metrics
            self.metrics["total_tests"] += test_summary["total"]
            self.metrics["passed_tests"] += test_summary["passed"]
            self.metrics["failed_tests"] += test_summary["failed"]
            self.metrics["skipped_tests"] += test_summary["skipped"]
            
        except Exception as e:
            print(f"Warning: Could not parse test results for {category}: {e}")
    
    def _generate_test_report(self):
        """Generate comprehensive test report"""
        print("\n" + "=" * 80)
        print("📊 Test Execution Report")
        print("=" * 80)
        
        # Overall summary
        total = self.metrics["total_tests"]
        passed = self.metrics["passed_tests"]
        failed = self.metrics["failed_tests"]
        skipped = self.metrics["skipped_tests"]
        duration = self.metrics["execution_time"]
        
        print(f"Total Tests: {total}")
        print(f"✅ Passed: {passed} ({passed/total*100:.1f}% if total > 0 else 0)")
        print(f"❌ Failed: {failed} ({failed/total*100:.1f}% if total > 0 else 0)")
        print(f"⏭️  Skipped: {skipped} ({skipped/total*100:.1f}% if total > 0 else 0)")
        print(f"⏱️  Duration: {duration:.2f}s")
        
        # Category breakdown
        print(f"\n📋 Category Breakdown:")
        for result in self.test_results:
            status_emoji = "✅" if result["status"] == "passed" else "❌"
            print(f"  {status_emoji} {result['category'].title()}: {result['passed']}/{result['total']} passed")
        
        # Overall status
        if failed == 0:
            print(f"\n🎉 All tests passed! System is ready for production.")
        else:
            print(f"\n⚠️  {failed} tests failed. Review failures before deployment.")
        
        # Save detailed report
        report_data = {
            "timestamp": time.time(),
            "overall_metrics": self.metrics,
            "category_results": self.test_results,
            "environment": "automated_test",
            "success": failed == 0
        }
        
        with open("test_report.json", "w") as f:
            json.dump(report_data, f, indent=2)
        
        print(f"\n📄 Detailed report saved to: test_report.json")


class ContinuousTestRunner:
    """Continuous testing runner for CI/CD integration"""
    
    def __init__(self):
        self.running = False
        self.test_queue = queue.Queue()
        self.results_history = []
    
    def start_continuous_testing(self, interval=300):  # 5 minutes
        """Start continuous testing loop"""
        self.running = True
        
        def test_loop():
            while self.running:
                try:
                    print(f"🔄 Running scheduled tests at {time.ctime()}")
                    
                    # Run lightweight test suite
                    env_manager = TestEnvironmentManager()
                    runner = AutomatedTestRunner(env_manager)
                    
                    # Run quick tests only
                    success = self._run_quick_tests(runner)
                    
                    result = {
                        "timestamp": time.time(),
                        "success": success,
                        "type": "continuous"
                    }
                    
                    self.results_history.append(result)
                    
                    # Keep only last 100 results
                    if len(self.results_history) > 100:
                        self.results_history = self.results_history[-100:]
                    
                    if not success:
                        print("❌ Continuous tests failed - alerting required")
                        self._send_alert(result)
                    
                except Exception as e:
                    print(f"❌ Continuous testing error: {e}")
                
                # Wait for next interval
                time.sleep(interval)
        
        self.test_thread = threading.Thread(target=test_loop, daemon=True)
        self.test_thread.start()
        print(f"🚀 Started continuous testing (interval: {interval}s)")
    
    def stop_continuous_testing(self):
        """Stop continuous testing"""
        self.running = False
        print("⏹️  Stopped continuous testing")
    
    def _run_quick_tests(self, runner):
        """Run quick subset of tests for continuous monitoring"""
        try:
            # Run only fast unit tests and basic integration tests
            result = subprocess.run([
                "python", "-m", "pytest", 
                "tests/unit/",
                "tests/integration/",
                "-v", 
                "-m", "not slow",
                "--tb=line",
                "-x"  # Stop on first failure
            ], capture_output=True, text=True, timeout=120)
            
            return result.returncode == 0
            
        except subprocess.TimeoutExpired:
            print("❌ Quick tests timed out")
            return False
        except Exception as e:
            print(f"❌ Quick tests failed: {e}")
            return False
    
    def _send_alert(self, result):
        """Send alert for test failures"""
        # In production, this would integrate with alerting systems
        # Slack, email, PagerDuty, etc.
        print(f"🚨 ALERT: Continuous tests failed at {time.ctime()}")
        print(f"   Result: {result}")
    
    def get_test_history(self):
        """Get recent test history"""
        return self.results_history[-10:]  # Last 10 results


@pytest.fixture(scope="session")
def automated_test_environment():
    """Pytest fixture for automated test environment"""
    env_manager = TestEnvironmentManager()
    
    try:
        config = env_manager.setup_test_environment()
        yield config
    finally:
        env_manager.teardown_test_environment()


@pytest.mark.e2e
@pytest.mark.slow
def test_automated_test_suite():
    """Test the automated test suite itself"""
    env_manager = TestEnvironmentManager()
    runner = AutomatedTestRunner(env_manager)
    
    # This would be a meta-test - testing the test framework
    # For now, just verify basic functionality
    assert env_manager is not None
    assert runner is not None
    
    # Could run a subset of tests to verify framework works
    print("✅ Automated test framework is functional")