#!/usr/bin/env python3
"""
Simple test runner for Project Sentinel
Works without pytest dependencies
"""

import sys
import os
import importlib.util
import traceback
from pathlib import Path

# Add project paths
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root / "backend" / "app"))
sys.path.insert(0, str(project_root / "services" / "analysis_engine"))
sys.path.insert(0, str(project_root / "tests"))

def run_basic_tests():
    """Run basic functionality tests"""
    print("=" * 80)
    print("🧪 Project Sentinel - Basic Test Results")
    print("=" * 80)
    
    test_results = {
        "total_tests": 0,
        "passed_tests": 0,
        "failed_tests": 0,
        "errors": []
    }
    
    # Test 1: Import Analysis Engine Components
    print("\n1️⃣ Testing Analysis Engine Imports...")
    try:
        from detectors.base import BaseDetector, VulnerabilityFinding, Severity, Confidence
        from detectors.reentrancy import ReentrancyDetector
        from detectors.integer_overflow import IntegerOverflowDetector
        from detectors.unchecked_calls import UncheckedCallsDetector
        print("✅ Analysis Engine imports successful")
        test_results["passed_tests"] += 1
    except Exception as e:
        print(f"❌ Analysis Engine imports failed: {e}")
        test_results["failed_tests"] += 1
        test_results["errors"].append(f"Analysis Engine imports: {e}")
    test_results["total_tests"] += 1
    
    # Test 2: Test Detector Instantiation
    print("\n2️⃣ Testing Detector Instantiation...")
    try:
        detectors = [
            ReentrancyDetector(),
            IntegerOverflowDetector(),
            UncheckedCallsDetector()
        ]
        print(f"✅ Successfully created {len(detectors)} detectors")
        test_results["passed_tests"] += 1
    except Exception as e:
        print(f"❌ Detector instantiation failed: {e}")
        test_results["failed_tests"] += 1
        test_results["errors"].append(f"Detector instantiation: {e}")
    test_results["total_tests"] += 1
    
    # Test 3: Test Basic Detection
    print("\n3️⃣ Testing Basic Detection...")
    try:
        from detectors.base import AnalysisContext
        
        test_context = AnalysisContext(
            contract_address="0x1234567890123456789012345678901234567890",
            chain_id=1,
            bytecode="0x608060405234801561001057600080fd5b50600436106100365760003560e01c8063a9059cbb1461003b"
        )
        
        detector = ReentrancyDetector()
        findings = detector.detect(test_context)
        
        print(f"✅ Detection completed: {len(findings)} findings")
        test_results["passed_tests"] += 1
    except Exception as e:
        print(f"❌ Basic detection failed: {e}")
        test_results["failed_tests"] += 1
        test_results["errors"].append(f"Basic detection: {e}")
    test_results["total_tests"] += 1
    
    # Test 4: Test Message Queue Components
    print("\n4️⃣ Testing Message Queue Components...")
    try:
        from message_queue_consumer import AnalysisEngineConsumer, QueueConfig
        from message_publisher import MessagePublisher
        
        config = QueueConfig()
        consumer = AnalysisEngineConsumer(config)
        publisher = MessagePublisher("amqp://test:test@localhost:5672/")
        
        print("✅ Message queue components created")
        test_results["passed_tests"] += 1
    except Exception as e:
        print(f"❌ Message queue components failed: {e}")
        test_results["failed_tests"] += 1
        test_results["errors"].append(f"Message queue: {e}")
    test_results["total_tests"] += 1
    
    # Test 5: Test Backend Components (if available)
    print("\n5️⃣ Testing Backend Components...")
    try:
        # Try to import FastAPI components
        sys.path.insert(0, str(project_root / "backend" / "app"))
        
        # Import core modules
        from core.database import get_db
        from core.auth import get_current_user
        from schemas.findings import AnalysisSubmission
        
        print("✅ Backend components imported successfully")
        test_results["passed_tests"] += 1
    except Exception as e:
        print(f"❌ Backend components failed: {e}")
        test_results["failed_tests"] += 1
        test_results["errors"].append(f"Backend components: {e}")
    test_results["total_tests"] += 1
    
    # Test 6: Test Data Acquisition Components
    print("\n6️⃣ Testing Data Acquisition Components...")
    try:
        sys.path.insert(0, str(project_root / "services" / "data_acquisition"))
        
        from blockchain_monitor import BlockchainMonitor, ContractCreationEvent
        from config import settings
        
        print("✅ Data acquisition components imported")
        test_results["passed_tests"] += 1
    except Exception as e:
        print(f"❌ Data acquisition components failed: {e}")
        test_results["failed_tests"] += 1
        test_results["errors"].append(f"Data acquisition: {e}")
    test_results["total_tests"] += 1
    
    # Test 7: Test Analysis Tools Integration
    print("\n7️⃣ Testing Analysis Tools Integration...")
    try:
        from tools.slither_wrapper import SlitherAnalyzer
        from tools.mythril_wrapper import MythrilAnalyzer
        from tools.pattern_matcher import PatternMatcher
        
        slither = SlitherAnalyzer()
        mythril = MythrilAnalyzer()
        pattern = PatternMatcher()
        
        print("✅ Analysis tools integration working")
        test_results["passed_tests"] += 1
    except Exception as e:
        print(f"❌ Analysis tools integration failed: {e}")
        test_results["failed_tests"] += 1
        test_results["errors"].append(f"Analysis tools: {e}")
    test_results["total_tests"] += 1
    
    # Test 8: Test Configuration Loading
    print("\n8️⃣ Testing Configuration Loading...")
    try:
        # Test analysis engine config
        from analysis_engine import config as analysis_config
        
        # Test data acquisition config  
        from data_acquisition import config as da_config
        
        print("✅ Configuration loading successful")
        test_results["passed_tests"] += 1
    except Exception as e:
        print(f"❌ Configuration loading failed: {e}")
        test_results["failed_tests"] += 1
        test_results["errors"].append(f"Configuration: {e}")
    test_results["total_tests"] += 1
    
    # Generate Results Summary
    print("\n" + "=" * 80)
    print("📊 Test Results Summary")
    print("=" * 80)
    
    total = test_results["total_tests"]
    passed = test_results["passed_tests"]
    failed = test_results["failed_tests"]
    success_rate = (passed / total * 100) if total > 0 else 0
    
    print(f"Total Tests: {total}")
    print(f"✅ Passed: {passed} ({success_rate:.1f}%)")
    print(f"❌ Failed: {failed} ({(failed/total*100):.1f}%)")
    
    if test_results["errors"]:
        print(f"\n📋 Error Details:")
        for i, error in enumerate(test_results["errors"], 1):
            print(f"  {i}. {error}")
    
    # Overall Assessment
    if success_rate >= 80:
        print(f"\n🎉 Overall Status: GOOD - {success_rate:.1f}% tests passing")
        print("✅ Core Project Sentinel components are functional")
    elif success_rate >= 60:
        print(f"\n⚠️  Overall Status: FAIR - {success_rate:.1f}% tests passing")
        print("🔧 Some components need attention")
    else:
        print(f"\n❌ Overall Status: POOR - {success_rate:.1f}% tests passing")
        print("🔧 Major issues need to be resolved")
    
    print(f"\n📝 Note: This is a basic functionality test.")
    print(f"For comprehensive testing, install pytest and run the full test suite.")
    
    return success_rate >= 80

if __name__ == "__main__":
    try:
        success = run_basic_tests()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n💥 Test runner failed: {e}")
        print(traceback.format_exc())
        sys.exit(1)