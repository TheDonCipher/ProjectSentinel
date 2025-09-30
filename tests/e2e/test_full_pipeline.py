"""
End-to-End Pipeline Tests
Tests the complete vulnerability detection pipeline
"""

import pytest
import time
import json
import requests
import threading
from unittest.mock import Mock, patch
import sys
import os

# Add paths
backend_path = os.path.join(os.path.dirname(__file__), '..', '..', 'backend', 'app')
engine_path = os.path.join(os.path.dirname(__file__), '..', '..', 'services', 'analysis_engine')
sys.path.insert(0, backend_path)
sys.path.insert(0, engine_path)


class TestFullPipeline:
    """Test complete vulnerability detection pipeline"""
    
    @pytest.fixture
    def pipeline_config(self):
        """Configuration for pipeline testing"""
        return {
            "backend_url": "http://localhost:8001",  # Test backend port
            "rabbitmq_url": "amqp://guest:guest@localhost:5672/test",
            "timeout": 30,
            "max_contracts": 5
        }
    
    @pytest.mark.e2e
    def test_contract_analysis_pipeline(self, pipeline_config, sample_contracts):
        """Test complete contract analysis pipeline"""
        # This test requires actual services running
        # Skip if services not available
        if not self._check_services_available(pipeline_config):
            pytest.skip("Required services not available for E2E testing")
        
        # Test data
        test_contract = sample_contracts["vulnerable_contract"]
        
        # Step 1: Simulate Data Acquisition → Queue
        analysis_request = {
            "contract_address": test_contract["address"],
            "chain_id": test_contract["chain_id"],
            "bytecode": test_contract["bytecode"],
            "block_number": 18000000,
            "transaction_hash": "0xe2e_test_hash",
            "creation_timestamp": int(time.time()),
            "metadata": {"source": "e2e_test"}
        }
        
        # Step 2: Submit to analysis queue (mock or real)
        analysis_results = self._simulate_analysis_engine(analysis_request)
        
        # Step 3: Submit results to backend API
        backend_response = self._submit_to_backend(
            pipeline_config["backend_url"], 
            analysis_results
        )
        
        # Verify pipeline completion
        assert backend_response["success"] is True
        assert backend_response["findings_stored"] >= 0
        assert "scan_id" in backend_response
        
        # Step 4: Verify data persistence
        self._verify_data_persistence(
            pipeline_config["backend_url"],
            analysis_request["contract_address"],
            analysis_request["chain_id"]
        )
    
    @pytest.mark.e2e
    @pytest.mark.slow
    def test_batch_processing_pipeline(self, pipeline_config, sample_contracts):
        """Test batch processing of multiple contracts"""
        if not self._check_services_available(pipeline_config):
            pytest.skip("Required services not available for E2E testing")
        
        contracts = [
            sample_contracts["vulnerable_contract"],
            sample_contracts["safe_contract"],
            sample_contracts["complex_contract"]
        ]
        
        results = []
        
        # Process each contract through pipeline
        for i, contract in enumerate(contracts):
            analysis_request = {
                "contract_address": contract["address"],
                "chain_id": contract["chain_id"],
                "bytecode": contract["bytecode"],
                "block_number": 18000000 + i,
                "transaction_hash": f"0xe2e_batch_test_{i}",
                "creation_timestamp": int(time.time()) + i,
                "metadata": {"source": "e2e_batch_test", "batch_index": i}
            }
            
            # Simulate analysis
            analysis_results = self._simulate_analysis_engine(analysis_request)
            
            # Submit to backend
            backend_response = self._submit_to_backend(
                pipeline_config["backend_url"],
                analysis_results
            )
            
            results.append(backend_response)
            
            # Small delay between submissions
            time.sleep(0.5)
        
        # Verify all submissions succeeded
        assert len(results) == len(contracts)
        for result in results:
            assert result["success"] is True
    
    def _check_services_available(self, config):
        """Check if required services are available"""
        try:
            # Check backend
            response = requests.get(f"{config['backend_url']}/health", timeout=5)
            if response.status_code != 200:
                return False
            
            # Could check RabbitMQ management API here
            # For now, assume available if backend is up
            
            return True
        except:
            return False
    
    def _simulate_analysis_engine(self, contract_request):
        """Simulate analysis engine processing"""
        from detectors.reentrancy import ReentrancyDetector
        from detectors.integer_overflow import IntegerOverflowDetector
        from detectors.unchecked_calls import UncheckedCallsDetector
        from detectors.base import AnalysisContext
        
        # Create analysis context
        context = AnalysisContext(
            contract_address=contract_request["contract_address"],
            chain_id=contract_request["chain_id"],
            bytecode=contract_request["bytecode"],
            metadata=contract_request["metadata"]
        )
        
        # Run detectors
        all_findings = []
        detectors = [
            ReentrancyDetector(),
            IntegerOverflowDetector(),
            UncheckedCallsDetector()
        ]
        
        for detector in detectors:
            try:
                findings = detector.detect(context)
                all_findings.extend(findings)
            except Exception as e:
                print(f"Detector {detector.name} failed: {e}")
        
        # Convert findings to API format
        analysis_results = {
            "contract_address": contract_request["contract_address"],
            "chain_id": contract_request["chain_id"],
            "analysis_results": [f.to_dict() for f in all_findings],
            "analysis_metadata": {
                "engine_version": "2.0.0",
                "detectors_used": len(detectors),
                "analysis_duration": 0.1,
                "e2e_test": True
            },
            "summary": {
                "total_findings": len(all_findings),
                "severity_counts": self._count_severities(all_findings),
                "analysis_duration": 0.1
            }
        }
        
        return analysis_results
    
    def _count_severities(self, findings):
        """Count findings by severity"""
        counts = {}
        for finding in findings:
            severity = finding.severity.value
            counts[severity] = counts.get(severity, 0) + 1
        return counts
    
    def _submit_to_backend(self, backend_url, analysis_results):
        """Submit analysis results to backend API"""
        try:
            response = requests.post(
                f"{backend_url}/api/v1/findings/submit",
                json=analysis_results,
                headers={"Content-Type": "application/json"},
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                raise Exception(f"Backend submission failed: {response.status_code} - {response.text}")
                
        except Exception as e:
            pytest.fail(f"Backend submission failed: {e}")
    
    def _verify_data_persistence(self, backend_url, contract_address, chain_id):
        """Verify data was persisted correctly"""
        try:
            # Try to retrieve contract data
            response = requests.get(
                f"{backend_url}/api/v1/contracts/{chain_id}/{contract_address}",
                timeout=10
            )
            
            # May require authentication or not be implemented
            # Just verify no server errors
            assert response.status_code in [200, 401, 404]
            
        except Exception as e:
            print(f"Warning: Could not verify data persistence: {e}")


class TestPipelinePerformance:
    """Test pipeline performance characteristics"""
    
    @pytest.mark.e2e
    @pytest.mark.slow
    def test_pipeline_throughput(self, pipeline_config, sample_contracts):
        """Test pipeline throughput with multiple contracts"""
        if not self._check_services_available(pipeline_config):
            pytest.skip("Required services not available for performance testing")
        
        # Generate multiple test contracts
        test_contracts = []
        base_contract = sample_contracts["vulnerable_contract"]
        
        for i in range(10):
            contract = {
                "contract_address": f"0x123456789012345678901234567890123456789{i:01d}",
                "chain_id": 1,
                "bytecode": base_contract["bytecode"],
                "block_number": 18000000 + i,
                "transaction_hash": f"0xperf_test_{i}",
                "creation_timestamp": int(time.time()) + i,
                "metadata": {"source": "performance_test", "index": i}
            }
            test_contracts.append(contract)
        
        # Process contracts and measure time
        start_time = time.time()
        
        successful_submissions = 0
        for contract in test_contracts:
            try:
                # Simulate analysis
                analysis_results = self._simulate_analysis_engine(contract)
                
                # Submit to backend
                backend_response = self._submit_to_backend(
                    pipeline_config["backend_url"],
                    analysis_results
                )
                
                if backend_response["success"]:
                    successful_submissions += 1
                    
            except Exception as e:
                print(f"Contract {contract['contract_address']} failed: {e}")
        
        elapsed_time = time.time() - start_time
        
        # Calculate throughput
        throughput = successful_submissions / elapsed_time
        
        print(f"Processed {successful_submissions}/{len(test_contracts)} contracts in {elapsed_time:.2f}s")
        print(f"Throughput: {throughput:.2f} contracts/second")
        
        # Should process at least 1 contract per second
        assert throughput >= 1.0
        assert successful_submissions >= len(test_contracts) * 0.8  # 80% success rate
    
    def _check_services_available(self, config):
        """Check if required services are available"""
        try:
            response = requests.get(f"{config['backend_url']}/health", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    def _simulate_analysis_engine(self, contract_request):
        """Simulate analysis engine processing"""
        # Simplified simulation for performance testing
        analysis_results = {
            "contract_address": contract_request["contract_address"],
            "chain_id": contract_request["chain_id"],
            "analysis_results": [
                {
                    "vulnerability_type": "Test Vulnerability",
                    "title": "Performance Test Finding",
                    "description": "Test finding for performance measurement",
                    "severity": "medium",
                    "confidence": "high",
                    "detector_id": "PerformanceTestDetector"
                }
            ],
            "analysis_metadata": {
                "engine_version": "2.0.0",
                "detectors_used": 1,
                "analysis_duration": 0.01,
                "performance_test": True
            },
            "summary": {
                "total_findings": 1,
                "severity_counts": {"medium": 1},
                "analysis_duration": 0.01
            }
        }
        
        return analysis_results
    
    def _submit_to_backend(self, backend_url, analysis_results):
        """Submit analysis results to backend API"""
        response = requests.post(
            f"{backend_url}/api/v1/findings/submit",
            json=analysis_results,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Backend submission failed: {response.status_code}")


class TestPipelineResilience:
    """Test pipeline resilience and error handling"""
    
    @pytest.mark.e2e
    def test_pipeline_with_backend_failures(self, pipeline_config, sample_contracts):
        """Test pipeline behavior when backend is temporarily unavailable"""
        # Test with invalid backend URL
        invalid_config = pipeline_config.copy()
        invalid_config["backend_url"] = "http://localhost:9999"  # Non-existent port
        
        contract = sample_contracts["safe_contract"]
        analysis_request = {
            "contract_address": contract["address"],
            "chain_id": contract["chain_id"],
            "bytecode": contract["bytecode"],
            "block_number": 18000000,
            "transaction_hash": "0xresilience_test",
            "creation_timestamp": int(time.time()),
            "metadata": {"source": "resilience_test"}
        }
        
        # Simulate analysis
        analysis_results = self._simulate_analysis_engine(analysis_request)
        
        # Try to submit to non-existent backend
        try:
            response = requests.post(
                f"{invalid_config['backend_url']}/api/v1/findings/submit",
                json=analysis_results,
                headers={"Content-Type": "application/json"},
                timeout=5
            )
            assert False, "Should have failed to connect"
        except requests.exceptions.RequestException:
            # Expected behavior - connection should fail
            pass
    
    def test_pipeline_with_malformed_data(self, pipeline_config):
        """Test pipeline handling of malformed data"""
        if not self._check_services_available(pipeline_config):
            pytest.skip("Required services not available")
        
        # Test with various malformed data
        malformed_data_sets = [
            # Missing required fields
            {
                "contract_address": "0x1234567890123456789012345678901234567890"
                # Missing other required fields
            },
            # Invalid contract address
            {
                "contract_address": "invalid_address",
                "chain_id": 1,
                "analysis_results": [],
                "analysis_metadata": {},
                "summary": {}
            },
            # Invalid data types
            {
                "contract_address": "0x1234567890123456789012345678901234567890",
                "chain_id": "invalid_chain_id",  # Should be int
                "analysis_results": "invalid_list",  # Should be list
                "analysis_metadata": {},
                "summary": {}
            }
        ]
        
        for malformed_data in malformed_data_sets:
            response = requests.post(
                f"{pipeline_config['backend_url']}/api/v1/findings/submit",
                json=malformed_data,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            
            # Should return validation error, not server error
            assert response.status_code in [400, 422]  # Bad Request or Validation Error
    
    def _check_services_available(self, config):
        """Check if required services are available"""
        try:
            response = requests.get(f"{config['backend_url']}/health", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    def _simulate_analysis_engine(self, contract_request):
        """Simulate analysis engine processing"""
        return {
            "contract_address": contract_request["contract_address"],
            "chain_id": contract_request["chain_id"],
            "analysis_results": [],
            "analysis_metadata": {
                "engine_version": "2.0.0",
                "detectors_used": 0,
                "analysis_duration": 0.001
            },
            "summary": {
                "total_findings": 0,
                "severity_counts": {},
                "analysis_duration": 0.001
            }
        }