#!/usr/bin/env python3
"""
Backend API Integration Test
Tests the complete backend integration for storing analysis results
"""

import requests
import json
import sys
import time
from typing import Dict, Any

def create_test_analysis_data() -> Dict[str, Any]:
    """Create test analysis data matching the analysis engine output"""
    return {
        "contract_address": "0x1234567890123456789012345678901234567890",
        "chain_id": 1,
        "analysis_results": [
            {
                "vulnerability_type": "Integer Overflow/Underflow",
                "title": "Potential Integer Overflow in Multiplication",
                "description": "Arithmetic operation may result in integer overflow without proper bounds checking",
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
                    "affected_variables": ["amount", "rate"],
                    "additional_info": {
                        "arithmetic_operation": "multiplication",
                        "risk_level": "high"
                    }
                }
            },
            {
                "vulnerability_type": "Reentrancy",
                "title": "Potential Reentrancy in withdraw Function",
                "description": "External call made before state update, allowing potential reentrancy attack",
                "severity": "critical",
                "confidence": "medium",
                "detector_id": "ReentrancyDetector",
                "swc_id": "SWC-107",
                "location": {
                    "function": "withdraw",
                    "instruction_offset": 456
                },
                "evidence": {
                    "code_snippet": "msg.sender.call{value: amount}(\"\")",
                    "affected_variables": ["balances"],
                    "additional_info": {
                        "call_type": "external",
                        "state_change_after": True
                    }
                }
            },
            {
                "vulnerability_type": "Unchecked External Call",
                "title": "Unchecked Return Value",
                "description": "External call return value not checked, may fail silently",
                "severity": "medium",
                "confidence": "high",
                "detector_id": "UncheckedCallsDetector",
                "swc_id": "SWC-104",
                "location": {
                    "function": "sendPayment",
                    "instruction_offset": 789
                },
                "evidence": {
                    "code_snippet": "recipient.call{value: amount}(\"\")",
                    "affected_variables": [],
                    "additional_info": {
                        "return_value_ignored": True
                    }
                }
            }
        ],
        "analysis_metadata": {
            "engine_version": "2.0.0",
            "detectors_used": 5,
            "analysis_duration": 0.145,
            "bytecode": "0x608060405234801561001057600080fd5b50600436106100365760003560e01c8063a9059cbb1461003b578063dd62ed3e14610057575b600080fd5b...",
            "processed_at": "2024-01-01T12:00:00Z"
        },
        "summary": {
            "total_findings": 3,
            "severity_counts": {
                "critical": 1,
                "high": 1,
                "medium": 1
            },
            "analysis_duration": 0.145
        }
    }

def test_backend_api(backend_url: str = "http://localhost:8000") -> bool:
    """Test the backend API integration"""
    print("=" * 80)
    print("🧪 Backend API Integration Test")
    print("=" * 80)
    
    # Test health endpoint first
    try:
        print("🔍 Testing health endpoint...")
        response = requests.get(f"{backend_url}/health", timeout=10)
        
        if response.status_code == 200:
            print("✅ Backend health check passed")
        else:
            print(f"⚠️  Backend health check returned {response.status_code}")
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Backend health check failed: {e}")
        print("   Make sure the backend is running on", backend_url)
        return False
    
    # Test findings submission endpoint
    print("\n📤 Testing findings submission endpoint...")
    
    test_data = create_test_analysis_data()
    
    try:
        response = requests.post(
            f"{backend_url}/api/v1/findings/submit",
            json=test_data,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"📊 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Analysis submission successful!")
            print(f"   📋 Scan ID: {result.get('scan_id')}")
            print(f"   📄 Contract ID: {result.get('contract_id')}")
            print(f"   🔍 Findings Stored: {result.get('findings_stored')}")
            print(f"   💬 Message: {result.get('message')}")
            
            # Test retrieving the contract
            print(f"\n🔍 Testing contract retrieval...")
            contract_response = requests.get(
                f"{backend_url}/api/v1/contracts/{test_data['chain_id']}/{test_data['contract_address']}",
                timeout=10
            )
            
            if contract_response.status_code == 200:
                contract_data = contract_response.json()
                print("✅ Contract retrieval successful!")
                print(f"   📊 Total Findings: {contract_data.get('total_findings', 0)}")
                print(f"   📅 Last Scanned: {contract_data.get('last_scanned')}")
            else:
                print(f"⚠️  Contract retrieval returned {contract_response.status_code}")
            
            return True
            
        elif response.status_code == 422:
            print("❌ Validation error:")
            error_details = response.json()
            print(f"   {json.dumps(error_details, indent=2)}")
            return False
            
        else:
            print(f"❌ Submission failed with status {response.status_code}")
            print(f"   Response: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")
        return False

def test_multiple_submissions(backend_url: str = "http://localhost:8000", count: int = 3) -> bool:
    """Test multiple analysis submissions"""
    print(f"\n📦 Testing {count} submissions...")
    
    success_count = 0
    
    for i in range(count):
        test_data = create_test_analysis_data()
        
        # Make each submission unique
        test_data["contract_address"] = f"0x{'1234567890123456789012345678901234567890'[:-2]}{i:02d}"
        test_data["analysis_metadata"]["submission_id"] = i + 1
        
        try:
            response = requests.post(
                f"{backend_url}/api/v1/findings/submit",
                json=test_data,
                headers={"Content-Type": "application/json"},
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                print(f"   ✅ Submission {i+1}: {result.get('findings_stored')} findings stored")
                success_count += 1
            else:
                print(f"   ❌ Submission {i+1}: Failed with status {response.status_code}")
            
        except Exception as e:
            print(f"   ❌ Submission {i+1}: Error - {e}")
        
        # Small delay between submissions
        time.sleep(0.5)
    
    print(f"\n📊 Batch submission results: {success_count}/{count} successful")
    return success_count == count

def main():
    """Main test runner"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Test backend API integration")
    parser.add_argument("--url", default="http://localhost:8000", help="Backend URL")
    parser.add_argument("--batch", type=int, default=3, help="Number of batch submissions to test")
    
    args = parser.parse_args()
    
    try:
        # Test single submission
        success = test_backend_api(args.url)
        
        if success:
            # Test batch submissions
            batch_success = test_multiple_submissions(args.url, args.batch)
            
            if batch_success:
                print(f"\n🎉 All tests passed!")
                print(f"✅ Backend API integration is working correctly")
                print(f"✅ Ready for production analysis engine integration")
                return 0
            else:
                print(f"\n⚠️  Batch testing had issues")
                return 1
        else:
            print(f"\n❌ Basic integration test failed")
            return 1
            
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)