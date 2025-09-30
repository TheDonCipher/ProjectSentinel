#!/usr/bin/env python3
"""
Test Runner for Project Sentinel
Comprehensive test execution with reporting
"""

import sys
import os
import argparse
import subprocess
import time
import json
from pathlib import Path

# Add project paths
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "backend" / "app"))
sys.path.insert(0, str(project_root / "services" / "analysis_engine"))


def run_unit_tests(verbose=False):
    """Run unit tests"""
    print("🧪 Running Unit Tests...")
    
    cmd = [
        "python", "-m", "pytest",
        "tests/unit/",
        "--tb=short",
        "--cov=.",
        "--cov-report=term-missing",
        "--cov-report=html:htmlcov"
    ]
    
    if verbose:
        cmd.append("-v")
    
    result = subprocess.run(cmd, cwd=project_root)
    return result.returncode == 0


def run_integration_tests(verbose=False):
    """Run integration tests"""
    print("🔗 Running Integration Tests...")
    
    cmd = [
        "python", "-m", "pytest",
        "tests/integration/",
        "--tb=short"
    ]
    
    if verbose:
        cmd.append("-v")
    
    result = subprocess.run(cmd, cwd=project_root)
    return result.returncode == 0


def run_e2e_tests(verbose=False):
    """Run end-to-end tests"""
    print("🎯 Running End-to-End Tests...")
    
    cmd = [
        "python", "-m", "pytest",
        "tests/e2e/",
        "--tb=short",
        "-m", "e2e"
    ]
    
    if verbose:
        cmd.append("-v")
    
    result = subprocess.run(cmd, cwd=project_root)
    return result.returncode == 0


def run_performance_tests(verbose=False):
    """Run performance tests"""
    print("⚡ Running Performance Tests...")
    
    cmd = [
        "python", "-m", "pytest",
        "tests/",
        "--tb=short",
        "-m", "slow"
    ]
    
    if verbose:
        cmd.append("-v")
    
    result = subprocess.run(cmd, cwd=project_root)
    return result.returncode == 0


def run_security_tests(verbose=False):
    """Run security tests"""
    print("🔒 Running Security Tests...")
    
    cmd = [
        "python", "-m", "pytest",
        "tests/",
        "--tb=short",
        "-m", "security"
    ]
    
    if verbose:
        cmd.append("-v")
    
    result = subprocess.run(cmd, cwd=project_root)
    return result.returncode == 0


def generate_test_report(results):
    """Generate comprehensive test report"""
    report = {
        "timestamp": time.time(),
        "results": results,
        "summary": {
            "total_categories": len(results),
            "passed_categories": sum(1 for r in results.values() if r),
            "failed_categories": sum(1 for r in results.values() if not r)
        }
    }
    
    # Save JSON report
    with open("test_results.json", "w") as f:
        json.dump(report, f, indent=2)
    
    # Print summary
    print("\n" + "=" * 80)
    print("📊 Test Results Summary")
    print("=" * 80)
    
    for category, passed in results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{category.replace('_', ' ').title()}: {status}")
    
    overall_success = all(results.values())
    if overall_success:
        print("\n🎉 All test categories passed!")
        print("✅ System is ready for deployment")
    else:
        print(f"\n⚠️  Some tests failed")
        print("🔧 Review failures before deployment")
    
    print(f"\n📄 Detailed report: test_results.json")
    print(f"📊 Coverage report: htmlcov/index.html")
    
    return overall_success


def main():
    """Main test runner"""
    parser = argparse.ArgumentParser(description="Project Sentinel Test Runner")
    parser.add_argument("--unit", action="store_true", help="Run unit tests only")
    parser.add_argument("--integration", action="store_true", help="Run integration tests only")
    parser.add_argument("--e2e", action="store_true", help="Run E2E tests only")
    parser.add_argument("--performance", action="store_true", help="Run performance tests only")
    parser.add_argument("--security", action="store_true", help="Run security tests only")
    parser.add_argument("--all", action="store_true", help="Run all tests")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--quick", action="store_true", help="Run quick tests only (no slow tests)")
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("🚀 Project Sentinel - Test Suite")
    print("=" * 80)
    
    start_time = time.time()
    results = {}
    
    # Determine which tests to run
    if args.unit:
        results["unit_tests"] = run_unit_tests(args.verbose)
    elif args.integration:
        results["integration_tests"] = run_integration_tests(args.verbose)
    elif args.e2e:
        results["e2e_tests"] = run_e2e_tests(args.verbose)
    elif args.performance:
        results["performance_tests"] = run_performance_tests(args.verbose)
    elif args.security:
        results["security_tests"] = run_security_tests(args.verbose)
    elif args.all:
        results["unit_tests"] = run_unit_tests(args.verbose)
        results["integration_tests"] = run_integration_tests(args.verbose)
        results["e2e_tests"] = run_e2e_tests(args.verbose)
        if not args.quick:
            results["performance_tests"] = run_performance_tests(args.verbose)
            results["security_tests"] = run_security_tests(args.verbose)
    else:
        # Default: run core tests
        results["unit_tests"] = run_unit_tests(args.verbose)
        results["integration_tests"] = run_integration_tests(args.verbose)
    
    # Generate report
    overall_success = generate_test_report(results)
    
    elapsed_time = time.time() - start_time
    print(f"\n⏱️  Total execution time: {elapsed_time:.2f}s")
    
    return 0 if overall_success else 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)