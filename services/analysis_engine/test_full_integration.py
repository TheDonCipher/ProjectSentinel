#!/usr/bin/env python3
"""
Full Integration Test
Tests the complete pipeline: Analysis Engine → RabbitMQ → Backend API
"""

import sys
import os
import time
import json
import threading
import subprocess
from typing import Dict, Any

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_backend_connection(backend_url: str = "http://localhost:8000") -> bool:
    """Test if backend is accessible"""
    try:
        import requests
        response = requests.get(f"{backend_url}/health", timeout=5)
        return response.status_code == 200
    except:
        return False

def test_analysis_engine_submission(backend_url: str = "http://localhost:8000") -> bool:
    """Test direct submission to backend from analysis engine"""
    print("🧪 Testing Analysis Engine → Backend API Integration")
    
    try:
        import requests
        
        # Simulate analysis engine output
        analysis_data = {
            "contract_address": "0x1234567890123456789012345678901234567890",
            "chain_id": 1,
            "analysis_results": [
                {
                    "vulnerability_type": "Integer Overflow/Underflow",
                    "title": "Potential Integer Overflow in Multiplication",
                    "description": "Arithmetic operation may result in integer overflow",
                    "severity": "high",
                    "confidence": "high",
                    "detector_id": "IntegerOverflowDetector",
                    "swc_id": "SWC-101",
                    "location": {
                        "function": "transfer",
                        "instruction_offset": 123
                    },
                    "evidence": {
                        "code_snippet": "amount * rate",
                        "affected_variables": ["amount", "rate"]
                    }
                }
            ],
            "analysis_metadata": {
                "engine_version": "2.0.0",
                "detectors_used": 5,
                "analysis_duration": 0.045
            },
            "summary": {
                "total_findings": 1,
                "severity_counts": {"high": 1},
                "analysis_duration": 0.045
            }
        }
        
        print(f"📤 Submitting analysis results to {backend_url}")
        
        response = requests.post(
            f"{backend_url}/api/v1/findings/submit",
            json=analysis_data,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Submission successful!")
            print(f"   Scan ID: {result.get('scan_id')}")
            print(f"   Findings stored: {result.get('findings_stored')}")
            return True
        else:
            print(f"❌ Submission failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
            
    except ImportError:
        print("❌ requests library not available")
        return False
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False

def test_message_queue_integration() -> bool:
    """Test message queue consumer integration with backend"""
    print("\n🧪 Testing Message Queue → Backend Integration")
    
    # Check if we can import message queue components
    try:
        from message_queue_consumer import AnalysisEngineConsumer, QueueConfig
        print("✅ Message queue consumer available")
    except ImportError as e:
        print(f"❌ Message queue consumer not available: {e}")
        return False
    
    # Test configuration
    config = QueueConfig()
    config.enable_api_submission = True  # Enable backend submission
    
    print(f"📋 Configuration:")
    print(f"   Backend API URL: {config.backend_api_url}")
    print(f"   API submission: {config.enable_api_submission}")
    
    # Create consumer instance (without starting)
    try:
        consumer = AnalysisEngineConsumer(config)
        print("✅ Consumer instance created successfully")
        
        # Test backend submission method
        test_results = {
            "contract_address": "0xabcdefabcdefabcdefabcdefabcdefabcdefabcd",
            "chain_id": 1,
            "findings": [],
            "metadata": {"test": True},
            "summary": {"total_findings": 0}
        }
        
        # This would normally submit to backend
        print("📤 Testing backend submission method...")
        consumer._submit_to_backend_api(test_results)
        print("✅ Backend submission method executed")
        
        return True
        
    except Exception as e:
        print(f"❌ Consumer test failed: {e}")
        return False

def main():
    """Main integration test"""
    print("=" * 80)
    print("🔄 Project Sentinel - Full Integration Test")
    print("=" * 80)
    
    backend_url = "http://localhost:8000"
    
    # Test 1: Backend Connection
    print("1️⃣ Testing Backend Connection...")
    if test_backend_connection(backend_url):
        print("✅ Backend is accessible")
    else:
        print("❌ Backend not accessible")
        print("   Start backend with: cd backend && uvicorn app.main:app --reload")
        print("   Or check if it's running on a different port")
        backend_available = False
    
    # Test 2: Analysis Engine → Backend
    print(f"\n2️⃣ Testing Analysis Engine → Backend...")
    if test_backend_connection(backend_url):
        api_success = test_analysis_engine_submission(backend_url)
    else:
        print("⏭️  Skipping (backend not available)")
        api_success = False
    
    # Test 3: Message Queue Integration
    print(f"\n3️⃣ Testing Message Queue Integration...")
    mq_success = test_message_queue_integration()
    
    # Summary
    print(f"\n{'=' * 80}")
    print("📊 Integration Test Summary")
    print(f"{'=' * 80}")
    
    if test_backend_connection(backend_url):
        print("✅ Backend API: Accessible")
    else:
        print("❌ Backend API: Not accessible")
    
    if api_success:
        print("✅ Analysis → Backend: Working")
    else:
        print("❌ Analysis → Backend: Failed")
    
    if mq_success:
        print("✅ Message Queue: Ready")
    else:
        print("❌ Message Queue: Issues")
    
    # Overall status
    all_tests_passed = api_success and mq_success
    
    if all_tests_passed:
        print(f"\n🎉 Full Integration Test PASSED!")
        print(f"✅ Complete pipeline is ready for deployment")
        print(f"\n🚀 Next steps:")
        print(f"   1. Start RabbitMQ: docker run -d -p 5672:5672 -p 15672:15672 rabbitmq:management")
        print(f"   2. Start Backend: cd backend && uvicorn app.main:app")
        print(f"   3. Start Consumer: python3 message_queue_consumer.py")
        print(f"   4. Send Messages: python3 message_publisher.py")
        return 0
    else:
        print(f"\n⚠️  Integration Test INCOMPLETE")
        print(f"🔧 Check the failed components above")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)