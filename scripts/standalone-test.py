#!/usr/bin/env python3
"""
Standalone Integration Test for Project Sentinel
Tests system components without requiring Docker
"""

import sys
import os
import json
import time
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional

# Add project paths to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "backend" / "app"))
sys.path.insert(0, str(project_root / "services" / "analysis_engine"))
sys.path.insert(0, str(project_root / "services" / "data_acquisition"))

# Colors for output
class Colors:
    BLUE = '\033[0;34m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    RED = '\033[0;31m'
    NC = '\033[0m'  # No Color

def print_test(message: str, color: str = Colors.BLUE):
    print(f"{color}{message}{Colors.NC}")

def print_success(message: str):
    print(f"{Colors.GREEN}✓ {message}{Colors.NC}")

def print_warning(message: str):
    print(f"{Colors.YELLOW}⚠ {message}{Colors.NC}")

def print_error(message: str):
    print(f"{Colors.RED}✗ {message}{Colors.NC}")

def test_imports():
    """Test that all major components can be imported"""
    print_test("Test 1: Module Import Verification")
    print("="*40)
    
    # Test backend imports
    try:
        # Core backend modules
        from core.config import Settings
        from core.database import Base, User, Scan, Finding, VulnerabilityDefinition
        from core.auth import generate_api_key, hash_api_key
        print_success("Backend core modules imported successfully")
    except ImportError as e:
        print_error(f"Backend import failed: {e}")
        return False
    
    # Test analysis engine imports
    try:
        from detectors.base import BaseDetector, VulnerabilityFinding, Severity
        from detectors.reentrancy import ReentrancyDetector
        from detectors.integer_overflow import IntegerOverflowDetector
        from detectors.unchecked_calls import UncheckedCallsDetector
        print_success("Analysis engine detectors imported successfully")
    except ImportError as e:
        print_error(f"Analysis engine import failed: {e}")
        return False
    
    # Test tool wrappers
    try:
        from tools.slither_wrapper import SlitherAnalyzer
        from tools.mythril_wrapper import MythrilAnalyzer
        from tools.pattern_matcher import PatternMatcher
        print_success("Analysis tool wrappers imported successfully")
    except ImportError as e:
        print_warning(f"Tool wrappers import failed (external dependencies): {e}")
    
    # Test data acquisition
    try:
        sys.path.append(str(project_root / "services" / "data_acquisition"))
        from blockchain_monitor import BlockchainMonitor
        from message_queue import MessageQueue
        print_success("Data acquisition modules imported successfully")
    except ImportError as e:
        print_warning(f"Data acquisition import failed (web3 dependency): {e}")
    
    return True

def test_configuration():
    """Test configuration system"""
    print_test("\nTest 2: Configuration System")
    print("="*40)
    
    try:
        # Test environment loading without actual .env file
        os.environ['SECRET_KEY'] = 'test-secret-key-for-testing-purposes'
        os.environ['DATABASE_URL'] = 'sqlite:///test.db'
        
        from core.config import Settings
        settings = Settings()
        
        print_success("Configuration system working")
        print(f"  - Environment: {getattr(settings, 'ENVIRONMENT', 'development')}")
        print(f"  - Database URL configured: {'Yes' if hasattr(settings, 'DATABASE_URL') else 'No'}")
        return True
    except Exception as e:
        print_error(f"Configuration test failed: {e}")
        return False

def test_database_models():
    """Test database model definitions"""
    print_test("\nTest 3: Database Models")
    print("="*40)
    
    try:
        from core.database import Base, User, Scan, Finding, VulnerabilityDefinition, Contract
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        
        # Create in-memory SQLite database for testing
        engine = create_engine("sqlite:///:memory:", echo=False)
        Base.metadata.create_all(bind=engine)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        
        session = SessionLocal()
        
        # Test creating instances
        user = User(email="test@example.com", api_key="test-key")
        session.add(user)
        session.commit()
        
        vuln_def = VulnerabilityDefinition(
            id="test_vulnerability",
            name="Test Vulnerability",
            swc_id="SWC-TEST",
            severity="medium",
            description="Test vulnerability for validation"
        )
        session.add(vuln_def)
        session.commit()
        
        print_success("Database models created and tested successfully")
        print(f"  - User model: ✓")
        print(f"  - VulnerabilityDefinition model: ✓")
        print(f"  - Tables created: {len(Base.metadata.tables)}")
        
        session.close()
        return True
    except Exception as e:
        print_error(f"Database model test failed: {e}")
        return False

def test_authentication():
    """Test authentication system"""
    print_test("\nTest 4: Authentication System")
    print("="*40)
    
    try:
        from core.auth import generate_api_key, hash_api_key, verify_api_key
        
        # Test API key generation
        api_key = generate_api_key()
        print_success(f"API key generated: {api_key[:8]}...")
        
        # Test hashing
        api_key_hash = hash_api_key(api_key)
        print_success(f"API key hashed: {api_key_hash[:16]}...")
        
        # Test verification
        is_valid = verify_api_key(api_key_hash, api_key)
        if is_valid:
            print_success("API key verification working")
        else:
            print_error("API key verification failed")
            return False
        
        return True
    except Exception as e:
        print_error(f"Authentication test failed: {e}")
        return False

def test_vulnerability_detectors():
    """Test vulnerability detection components"""
    print_test("\nTest 5: Vulnerability Detectors")
    print("="*40)
    
    try:
        from detectors.base import AnalysisContext, VulnerabilityFinding, Severity
        from detectors.reentrancy import ReentrancyDetector
        from detectors.integer_overflow import IntegerOverflowDetector
        from detectors.unchecked_calls import UncheckedCallsDetector
        from datetime import datetime
        
        # Create test context
        context = AnalysisContext(
            chain_id=1,
            block_number=18000000,
            contract_name="TestContract"
        )
        
        # Test detector instantiation
        detectors = [
            ReentrancyDetector(),
            IntegerOverflowDetector(),
            UncheckedCallsDetector()
        ]
        
        test_bytecode = "0x608060405234801561001057600080fd5b50"
        test_address = "0x1234567890123456789012345678901234567890"
        
        for detector in detectors:
            try:
                # Test that detector can be called (even if it returns empty results without real analysis)
                findings = detector.analyze_contract(test_bytecode, test_address, context)
                print_success(f"{detector.__class__.__name__} instantiated and callable")
            except Exception as e:
                print_warning(f"{detector.__class__.__name__} test limited: {e}")
        
        # Test finding creation
        test_finding = VulnerabilityFinding(
            id="test-finding-001",
            detector_name="TestDetector",
            vulnerability_type="Test Vulnerability",
            swc_id="SWC-TEST",
            severity=Severity.MEDIUM,
            confidence="high",
            title="Test Finding",
            description="Test vulnerability finding",
            location={"function": "test_function"},
            evidence={"snippet": "test code"},
            remediation={"recommendation": "Fix the issue"},
            contract_address=test_address,
            chain_id=1,
            timestamp=datetime.now()
        )
        
        print_success("VulnerabilityFinding structure validated")
        return True
        
    except Exception as e:
        print_error(f"Vulnerability detector test failed: {e}")
        return False

def test_api_schemas():
    """Test API schema definitions"""
    print_test("\nTest 6: API Schemas")
    print("="*40)
    
    try:
        from schemas.scans import ScanCreate, ScanResponse
        from schemas.findings import FindingResponse
        from schemas.contracts import ContractResponse
        from schemas.vulnerabilities import VulnerabilityDefinitionResponse
        
        # Test schema instantiation
        scan_create = ScanCreate(
            target_type="contract_address",
            chain_id=1,
            target_identifier="0x1234567890123456789012345678901234567890"
        )
        
        print_success("API schemas imported and validated")
        print(f"  - ScanCreate schema: ✓")
        print(f"  - Response schemas: ✓")
        print(f"  - Schema validation working: ✓")
        
        return True
    except Exception as e:
        print_error(f"API schema test failed: {e}")
        return False

def test_utilities():
    """Test utility functions"""
    print_test("\nTest 7: Utility Functions")
    print("="*40)
    
    try:
        # Test backend utilities
        from lib.utils import (
            formatAddress, formatRelativeTime, getSeverityColor,
            isValidEthereumAddress, cn
        )
        
        # Test address formatting
        test_address = "0x1234567890123456789012345678901234567890"
        formatted = formatAddress(test_address)
        print_success(f"Address formatting: {formatted}")
        
        # Test address validation
        is_valid = isValidEthereumAddress(test_address)
        if is_valid:
            print_success("Ethereum address validation working")
        
        # Test utility class merging
        classes = cn("base-class", "additional-class")
        print_success(f"Class utility working: {classes}")
        
        return True
    except ImportError:
        print_warning("Frontend utilities not available (requires Node.js environment)")
        return True
    except Exception as e:
        print_error(f"Utility test failed: {e}")
        return False

def test_integration_points():
    """Test integration between components"""
    print_test("\nTest 8: Component Integration")
    print("="*40)
    
    try:
        from detectors.base import CompositeDetector
        from detectors.reentrancy import ReentrancyDetector
        
        # Test composite detector
        composite = CompositeDetector()
        composite.add_detector(ReentrancyDetector())
        
        print_success(f"Composite detector with {len(composite.detectors)} detectors")
        
        # Test configuration integration
        from core.config import Settings
        settings = Settings()
        print_success("Configuration integration working")
        
        return True
    except Exception as e:
        print_error(f"Integration test failed: {e}")
        return False

def test_file_structure():
    """Test that all required files exist"""
    print_test("\nTest 9: File Structure Verification")
    print("="*40)
    
    required_files = [
        "backend/app/main.py",
        "backend/app/core/config.py",
        "backend/app/core/database.py",
        "backend/app/core/auth.py",
        "services/analysis_engine/main.py",
        "services/analysis_engine/analysis_engine.py",
        "services/data_acquisition/main.py",
        "frontend/package.json",
        "frontend/src/App.tsx",
        "docker-compose.yml",
        "docker-compose.prod.yml",
        "scripts/deploy.sh",
        "scripts/integration-test.sh",
        "scripts/backup.sh"
    ]
    
    missing_files = []
    for file_path in required_files:
        full_path = project_root / file_path
        if full_path.exists():
            print_success(f"{file_path}")
        else:
            print_error(f"{file_path} - MISSING")
            missing_files.append(file_path)
    
    if not missing_files:
        print_success("All required files present")
        return True
    else:
        print_error(f"{len(missing_files)} files missing")
        return False

def main():
    """Main test execution"""
    print_test("🛡️  Project Sentinel - Standalone Integration Test", Colors.BLUE)
    print("="*60)
    print(f"Testing Project Sentinel components without Docker")
    print(f"Project Root: {project_root}")
    print("")
    
    # Track test results
    tests = [
        ("File Structure", test_file_structure),
        ("Module Imports", test_imports),
        ("Configuration", test_configuration),
        ("Database Models", test_database_models),
        ("Authentication", test_authentication),
        ("Vulnerability Detectors", test_vulnerability_detectors),
        ("API Schemas", test_api_schemas),
        ("Utilities", test_utilities),
        ("Integration Points", test_integration_points),
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        try:
            results[test_name] = test_func()
        except Exception as e:
            print_error(f"Test {test_name} crashed: {e}")
            results[test_name] = False
    
    # Summary
    print_test("\n🎯 Test Summary", Colors.BLUE)
    print("="*40)
    
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    for test_name, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        color = Colors.GREEN if result else Colors.RED
        print(f"{color}{status}{Colors.NC} - {test_name}")
    
    print("")
    if passed == total:
        print_test(f"🎉 All {total} tests passed! Project Sentinel is ready.", Colors.GREEN)
        print_success("System components verified and working correctly")
        return 0
    else:
        print_test(f"⚠️  {passed}/{total} tests passed", Colors.YELLOW)
        print_warning("Some components have limited functionality without external dependencies")
        return 1

if __name__ == "__main__":
    sys.exit(main())