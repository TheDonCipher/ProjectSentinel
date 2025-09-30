#!/usr/bin/env python3
"""
Fix import path issues in Project Sentinel
"""

import sys
import os
from pathlib import Path

# Add all necessary paths to PYTHONPATH
project_root = Path(__file__).parent

paths_to_add = [
    str(project_root),
    str(project_root / "backend" / "app"),
    str(project_root / "services" / "analysis_engine"),
    str(project_root / "services" / "data_acquisition"),
    str(project_root / "tests"),
]

for path in paths_to_add:
    if path not in sys.path:
        sys.path.insert(0, path)

print("✅ Python paths configured:")
for path in paths_to_add:
    print(f"   - {path}")

# Test imports after path fixing
def test_imports():
    """Test all critical imports"""
    results = {"passed": 0, "failed": 0, "errors": []}
    
    # Test analysis engine imports
    try:
        from detectors.base import BaseDetector, VulnerabilityFinding
        from detectors.reentrancy import ReentrancyDetector
        results["passed"] += 1
        print("✅ Analysis engine imports working")
    except Exception as e:
        results["failed"] += 1
        results["errors"].append(f"Analysis engine: {e}")
        print(f"❌ Analysis engine imports failed: {e}")
    
    # Test message queue imports
    try:
        from message_queue_consumer import AnalysisEngineConsumer
        from message_publisher import MessagePublisher
        results["passed"] += 1
        print("✅ Message queue imports working")
    except Exception as e:
        results["failed"] += 1
        results["errors"].append(f"Message queue: {e}")
        print(f"❌ Message queue imports failed: {e}")
    
    # Test backend imports
    try:
        from core.database import get_db
        from schemas.findings import AnalysisSubmission
        results["passed"] += 1
        print("✅ Backend imports working")
    except Exception as e:
        results["failed"] += 1
        results["errors"].append(f"Backend: {e}")
        print(f"❌ Backend imports failed: {e}")
    
    # Test data acquisition imports
    try:
        from blockchain_monitor import BlockchainMonitor
        results["passed"] += 1
        print("✅ Data acquisition imports working")
    except Exception as e:
        results["failed"] += 1
        results["errors"].append(f"Data acquisition: {e}")
        print(f"❌ Data acquisition imports failed: {e}")
    
    return results

if __name__ == "__main__":
    results = test_imports()
    print(f"\nImport test results: {results['passed']}/{results['passed'] + results['failed']} passed")
    
    if results["errors"]:
        print("Errors found:")
        for error in results["errors"]:
            print(f"  - {error}")