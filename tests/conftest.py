"""
Pytest configuration and fixtures for Project Sentinel tests
"""

import pytest
import os
import sys
import tempfile
import json
from typing import Generator, Dict, Any
from unittest.mock import Mock, MagicMock

# Add project paths to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(project_root, 'backend', 'app'))
sys.path.insert(0, os.path.join(project_root, 'services', 'analysis_engine'))

# Test configuration
pytest_plugins = ["pytest_asyncio"]

def pytest_configure(config):
    """Configure pytest with custom markers"""
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "e2e: End-to-end tests")
    config.addinivalue_line("markers", "slow: Slow running tests")
    config.addinivalue_line("markers", "security: Security tests")


@pytest.fixture(scope="session")
def test_config():
    """Global test configuration"""
    return {
        "database_url": "sqlite:///test_sentinel.db",
        "rabbitmq_url": "amqp://guest:guest@localhost:5672/test",
        "backend_url": "http://localhost:8001",  # Different port for testing
        "redis_url": "redis://localhost:6379/1",  # Different DB for testing
        "test_timeout": 30,
        "batch_size": 10
    }


@pytest.fixture(scope="session")
def sample_contracts():
    """Sample contract data for testing"""
    return {
        "vulnerable_contract": {
            "address": "0x1234567890123456789012345678901234567890",
            "chain_id": 1,
            "bytecode": "0x608060405234801561001057600080fd5b50600436106100365760003560e01c8063a9059cbb1461003b578063dd62ed3e14610057575b600080fd5b610055600480360381019061005091906102c7565b610087565b005b610071600480360381019061006c9190610307565b6100a5565b60405161007e9190610356565b60405180910390f35b6000811161009457600080fd5b6100a033836100ca565b505050565b60006020528160005260406000206020528060005260406000206000915091505481565b80600160008473ffffffffffffffffffffffffffffffffffffffff1673ffffffffffffffffffffffffffffffffffffffff168152602001908152602001600020600082825461011991906103a0565b9250508190555080600160008373ffffffffffffffffffffffffffffffffffffffff1673ffffffffffffffffffffffffffffffffffffffff168152602001908152602001600020600082825461016f91906103f6565b92505081905550505050",
            "expected_vulnerabilities": [
                "Integer Overflow/Underflow",
                "Reentrancy"
            ]
        },
        "safe_contract": {
            "address": "0xabcdefabcdefabcdefabcdefabcdefabcdefabcd",
            "chain_id": 1,
            "bytecode": "0x6080604052348015600f57600080fd5b506004361060285760003560e01c80632e64cec114602d575b600080fd5b60336047565b604051603e9190605d565b60405180910390f35b60008054905090565b6057816076565b82525050565b6000602082019050607060008301846050565b92915050565b600081905091905056fea2646970667358221220",
            "expected_vulnerabilities": []
        },
        "complex_contract": {
            "address": "0xdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef",
            "chain_id": 1,
            "bytecode": "0x608060405234801561001057600080fd5b506000600160006101000a81548160ff021916908315150217905550610150806100396000396000f3fe608060405234801561001057600080fd5b50600436106100365760003560e01c80638129fc1c1461003b578063fd5c70c314610045575b600080fd5b610043610063565b005b61004d6100a4565b60405161005a91906100c7565b60405180910390f35b6000600160009054906101000a900460ff161561007f57600080fd5b6001600160006101000a81548160ff0219169083151502179055507f000000000000000000000000000000000000000000000000000000000000000034610103565b60008054905090565b6000819050919050565b6100c1816100ae565b82525050565b60006020820190506100dc60008301846100b8565b92915050565b7f4e487b7100000000000000000000000000000000000000000000000000000000600052601160045260246000fd5b600061011d826100ae565b9150610128836100ae565b9250828201905080821115610140576101406100e2565b5b9291505056fea26469706673582212",
            "expected_vulnerabilities": [
                "Integer Overflow/Underflow",
                "Access Control"
            ]
        }
    }


@pytest.fixture
def sample_analysis_results():
    """Sample analysis results from analysis engine"""
    return {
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
            },
            {
                "vulnerability_type": "Reentrancy",
                "title": "Potential Reentrancy Attack",
                "description": "External call before state update",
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
                    "affected_variables": ["balances"]
                }
            }
        ],
        "analysis_metadata": {
            "engine_version": "2.0.0",
            "detectors_used": 5,
            "analysis_duration": 0.145
        },
        "summary": {
            "total_findings": 2,
            "severity_counts": {
                "critical": 1,
                "high": 1
            },
            "analysis_duration": 0.145
        }
    }


@pytest.fixture
def mock_rabbitmq():
    """Mock RabbitMQ connection and channel"""
    mock_connection = MagicMock()
    mock_channel = MagicMock()
    mock_connection.channel.return_value = mock_channel
    mock_connection.is_closed = False
    
    return {
        "connection": mock_connection,
        "channel": mock_channel
    }


@pytest.fixture
def mock_redis():
    """Mock Redis connection"""
    mock_redis = MagicMock()
    mock_redis.ping.return_value = True
    mock_redis.get.return_value = None
    mock_redis.set.return_value = True
    
    return mock_redis


@pytest.fixture
def temp_database():
    """Temporary database for testing"""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    
    # Create database URL
    db_url = f"sqlite:///{db_path}"
    
    yield db_url
    
    # Cleanup
    try:
        os.unlink(db_path)
    except FileNotFoundError:
        pass


@pytest.fixture
def mock_web3():
    """Mock Web3 connection for blockchain interaction"""
    mock_w3 = MagicMock()
    mock_w3.is_connected.return_value = True
    mock_w3.eth.chain_id = 1
    mock_w3.eth.block_number = 18000000
    
    # Mock transaction and receipt
    mock_tx = {
        'hash': '0xabcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890',
        'to': None,  # Contract creation
        'blockNumber': 18000000
    }
    
    mock_receipt = {
        'contractAddress': '0x1234567890123456789012345678901234567890',
        'status': 1
    }
    
    mock_w3.eth.get_transaction_receipt.return_value = mock_receipt
    mock_w3.eth.get_code.return_value = bytes.fromhex("608060405234801561001057600080fd5b50")
    
    return mock_w3


@pytest.fixture
def test_data_dir():
    """Directory containing test data files"""
    return os.path.join(os.path.dirname(__file__), "fixtures")


@pytest.fixture(autouse=True)
def setup_test_environment(monkeypatch):
    """Setup test environment variables"""
    monkeypatch.setenv("ENVIRONMENT", "testing")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///test.db")
    monkeypatch.setenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/test")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/1")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")


# Markers for test organization
def pytest_collection_modifyitems(config, items):
    """Automatically mark tests based on their location"""
    for item in items:
        # Mark tests by directory
        if "unit" in str(item.fspath):
            item.add_marker(pytest.mark.unit)
        elif "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        elif "e2e" in str(item.fspath):
            item.add_marker(pytest.mark.e2e)
        
        # Mark slow tests
        if "performance" in str(item.fspath) or "load" in item.name.lower():
            item.add_marker(pytest.mark.slow)
        
        # Mark security tests
        if "security" in str(item.fspath) or "auth" in item.name.lower():
            item.add_marker(pytest.mark.security)