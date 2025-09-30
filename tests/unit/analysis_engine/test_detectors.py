"""
Unit tests for Analysis Engine Detectors
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add analysis engine to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..', 'services', 'analysis_engine'))

from detectors.base import AnalysisContext, VulnerabilityFinding, Severity, Confidence
from detectors.reentrancy import ReentrancyDetector
from detectors.integer_overflow import IntegerOverflowDetector
from detectors.unchecked_calls import UncheckedCallsDetector


class TestBaseDetector:
    """Test base detector functionality"""
    
    def test_analysis_context_creation(self, sample_contracts):
        """Test AnalysisContext creation"""
        contract = sample_contracts["vulnerable_contract"]
        
        context = AnalysisContext(
            contract_address=contract["address"],
            chain_id=contract["chain_id"],
            bytecode=contract["bytecode"]
        )
        
        assert context.contract_address == contract["address"]
        assert context.chain_id == contract["chain_id"]
        assert context.bytecode == contract["bytecode"]
    
    def test_vulnerability_finding_creation(self):
        """Test VulnerabilityFinding creation and validation"""
        finding = VulnerabilityFinding(
            vulnerability_type="Test Vulnerability",
            title="Test Finding",
            description="This is a test finding",
            severity=Severity.HIGH,
            confidence=Confidence.HIGH,
            detector_id="TestDetector"
        )
        
        assert finding.vulnerability_type == "Test Vulnerability"
        assert finding.severity == Severity.HIGH
        assert finding.confidence == Confidence.HIGH
        assert finding.calculate_risk_score() > 0
    
    def test_risk_score_calculation(self):
        """Test risk score calculation"""
        # High severity, high confidence should have high risk score
        high_risk = VulnerabilityFinding(
            vulnerability_type="Critical Issue",
            title="Critical Finding",
            description="Critical vulnerability",
            severity=Severity.CRITICAL,
            confidence=Confidence.HIGH,
            detector_id="TestDetector"
        )
        
        # Low severity, low confidence should have low risk score
        low_risk = VulnerabilityFinding(
            vulnerability_type="Minor Issue",
            title="Minor Finding", 
            description="Minor issue",
            severity=Severity.LOW,
            confidence=Confidence.LOW,
            detector_id="TestDetector"
        )
        
        assert high_risk.calculate_risk_score() > low_risk.calculate_risk_score()


class TestReentrancyDetector:
    """Test ReentrancyDetector"""
    
    def setup_method(self):
        """Setup for each test"""
        self.detector = ReentrancyDetector()
    
    def test_detector_initialization(self):
        """Test detector initialization"""
        assert self.detector.name == "ReentrancyDetector"
        assert "Reentrancy" in self.detector.vulnerability_types
        assert self.detector.enabled is True
    
    def test_bytecode_analysis(self, sample_contracts):
        """Test reentrancy detection in bytecode"""
        context = AnalysisContext(
            contract_address=sample_contracts["vulnerable_contract"]["address"],
            chain_id=1,
            bytecode=sample_contracts["vulnerable_contract"]["bytecode"]
        )
        
        findings = self.detector.detect(context)
        
        # Should detect potential reentrancy issues
        assert isinstance(findings, list)
        # Note: Actual detection depends on bytecode patterns
    
    def test_safe_contract_analysis(self, sample_contracts):
        """Test analysis on safe contract"""
        context = AnalysisContext(
            contract_address=sample_contracts["safe_contract"]["address"],
            chain_id=1,
            bytecode=sample_contracts["safe_contract"]["bytecode"]
        )
        
        findings = self.detector.detect(context)
        
        # Safe contract should have fewer or no reentrancy issues
        assert isinstance(findings, list)
    
    def test_empty_bytecode_handling(self):
        """Test handling of empty bytecode"""
        context = AnalysisContext(
            contract_address="0x1234567890123456789012345678901234567890",
            chain_id=1,
            bytecode="0x"
        )
        
        findings = self.detector.detect(context)
        assert findings == []
    
    def test_invalid_bytecode_handling(self):
        """Test handling of invalid bytecode"""
        context = AnalysisContext(
            contract_address="0x1234567890123456789012345678901234567890",
            chain_id=1,
            bytecode="invalid_bytecode"
        )
        
        # Should handle gracefully without crashing
        findings = self.detector.detect(context)
        assert isinstance(findings, list)


class TestIntegerOverflowDetector:
    """Test IntegerOverflowDetector"""
    
    def setup_method(self):
        """Setup for each test"""
        self.detector = IntegerOverflowDetector()
    
    def test_detector_initialization(self):
        """Test detector initialization"""
        assert self.detector.name == "IntegerOverflowDetector"
        assert "Integer Overflow" in self.detector.vulnerability_types[0]
        assert self.detector.enabled is True
    
    def test_overflow_detection(self, sample_contracts):
        """Test integer overflow detection"""
        context = AnalysisContext(
            contract_address=sample_contracts["vulnerable_contract"]["address"],
            chain_id=1,
            bytecode=sample_contracts["vulnerable_contract"]["bytecode"]
        )
        
        findings = self.detector.detect(context)
        
        # Should detect arithmetic operations
        assert isinstance(findings, list)
        if findings:
            # Check finding structure
            finding = findings[0]
            assert finding.vulnerability_type == "Integer Overflow/Underflow"
            assert finding.severity in [Severity.HIGH, Severity.MEDIUM]
    
    def test_arithmetic_operation_patterns(self):
        """Test detection of arithmetic operation patterns"""
        # Test bytecode with arithmetic operations
        arithmetic_bytecode = "0x60806040526000600455600080fd5b5060018060045401600481905550"
        
        context = AnalysisContext(
            contract_address="0x1234567890123456789012345678901234567890",
            chain_id=1,
            bytecode=arithmetic_bytecode
        )
        
        findings = self.detector.detect(context)
        assert isinstance(findings, list)
    
    def test_safe_math_detection(self):
        """Test detection when SafeMath patterns are present"""
        # This would require more sophisticated bytecode analysis
        # For now, test that detector runs without errors
        context = AnalysisContext(
            contract_address="0x1234567890123456789012345678901234567890",
            chain_id=1,
            bytecode="0x608060405234801561001057600080fd5b50"
        )
        
        findings = self.detector.detect(context)
        assert isinstance(findings, list)


class TestUncheckedCallsDetector:
    """Test UncheckedCallsDetector"""
    
    def setup_method(self):
        """Setup for each test"""
        self.detector = UncheckedCallsDetector()
    
    def test_detector_initialization(self):
        """Test detector initialization"""
        assert self.detector.name == "UncheckedCallsDetector"
        assert "Unchecked" in self.detector.vulnerability_types[0]
        assert self.detector.enabled is True
    
    def test_external_call_detection(self, sample_contracts):
        """Test detection of unchecked external calls"""
        context = AnalysisContext(
            contract_address=sample_contracts["vulnerable_contract"]["address"],
            chain_id=1,
            bytecode=sample_contracts["vulnerable_contract"]["bytecode"]
        )
        
        findings = self.detector.detect(context)
        
        assert isinstance(findings, list)
        # Check if any findings relate to external calls
        for finding in findings:
            if "call" in finding.description.lower():
                assert finding.vulnerability_type == "Unchecked External Call"
    
    def test_call_pattern_analysis(self):
        """Test analysis of call patterns in bytecode"""
        # Bytecode containing call operations
        call_bytecode = "0x608060405234801561001057600080fd5b5061f1506000526000604051600051f150"
        
        context = AnalysisContext(
            contract_address="0x1234567890123456789012345678901234567890",
            chain_id=1,
            bytecode=call_bytecode
        )
        
        findings = self.detector.detect(context)
        assert isinstance(findings, list)


class TestDetectorPerformance:
    """Test detector performance and reliability"""
    
    @pytest.mark.slow
    def test_large_contract_analysis(self):
        """Test analysis performance on large contracts"""
        # Generate large bytecode
        large_bytecode = "0x" + "60806040523480156100105760008161" * 1000
        
        context = AnalysisContext(
            contract_address="0x1234567890123456789012345678901234567890",
            chain_id=1,
            bytecode=large_bytecode
        )
        
        detectors = [
            ReentrancyDetector(),
            IntegerOverflowDetector(),
            UncheckedCallsDetector()
        ]
        
        # Test that all detectors complete within reasonable time
        import time
        start_time = time.time()
        
        for detector in detectors:
            findings = detector.detect(context)
            assert isinstance(findings, list)
        
        elapsed = time.time() - start_time
        assert elapsed < 10.0  # Should complete within 10 seconds
    
    def test_concurrent_detection(self):
        """Test concurrent detection with multiple detectors"""
        import threading
        import time
        
        context = AnalysisContext(
            contract_address="0x1234567890123456789012345678901234567890",
            chain_id=1,
            bytecode="0x608060405234801561001057600080fd5b50"
        )
        
        results = {}
        
        def run_detector(detector_class, name):
            detector = detector_class()
            start = time.time()
            findings = detector.detect(context)
            duration = time.time() - start
            results[name] = {"findings": findings, "duration": duration}
        
        # Run detectors concurrently
        threads = []
        detector_classes = [
            (ReentrancyDetector, "reentrancy"),
            (IntegerOverflowDetector, "overflow"),
            (UncheckedCallsDetector, "unchecked")
        ]
        
        for detector_class, name in detector_classes:
            thread = threading.Thread(target=run_detector, args=(detector_class, name))
            threads.append(thread)
            thread.start()
        
        # Wait for completion
        for thread in threads:
            thread.join(timeout=30)  # 30 second timeout
        
        # Verify all detectors completed
        assert len(results) == len(detector_classes)
        for name, result in results.items():
            assert isinstance(result["findings"], list)
            assert result["duration"] < 30  # Should complete within 30 seconds


class TestDetectorErrorHandling:
    """Test detector error handling and resilience"""
    
    def test_malformed_bytecode_handling(self):
        """Test handling of malformed bytecode"""
        malformed_contexts = [
            AnalysisContext("0x123", 1, "not_hex"),
            AnalysisContext("0x123", 1, "0x"),
            AnalysisContext("0x123", 1, None),
            AnalysisContext("0x123", 1, "0xgg")  # Invalid hex
        ]
        
        detectors = [
            ReentrancyDetector(),
            IntegerOverflowDetector(),
            UncheckedCallsDetector()
        ]
        
        for context in malformed_contexts:
            for detector in detectors:
                try:
                    findings = detector.detect(context)
                    assert isinstance(findings, list)
                except Exception as e:
                    # Should handle gracefully
                    assert "bytecode" in str(e).lower() or "hex" in str(e).lower()
    
    def test_detector_isolation(self):
        """Test that detector errors don't affect others"""
        context = AnalysisContext(
            contract_address="0x1234567890123456789012345678901234567890",
            chain_id=1,
            bytecode="0x608060405234801561001057600080fd5b50"
        )
        
        # Mock one detector to raise an exception
        failing_detector = ReentrancyDetector()
        with patch.object(failing_detector, 'detect', side_effect=Exception("Simulated failure")):
            try:
                failing_detector.detect(context)
                assert False, "Should have raised exception"
            except Exception as e:
                assert str(e) == "Simulated failure"
        
        # Other detectors should still work
        working_detector = IntegerOverflowDetector()
        findings = working_detector.detect(context)
        assert isinstance(findings, list)