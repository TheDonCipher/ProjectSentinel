"""
Project Sentinel - Data Acquisition Service
Blockchain monitoring and smart contract discovery module
"""

__version__ = "1.0.0"
__author__ = "Project Sentinel Team"
__description__ = "Blockchain monitoring service for smart contract vulnerability detection"

from .blockchain_monitor import BlockchainMonitor, ContractCreationEvent
from .message_queue import MessageQueuePublisher, get_publisher, MessagePriority
from .config import settings, get_settings

# Export main components
__all__ = [
    "BlockchainMonitor",
    "ContractCreationEvent",
    "MessageQueuePublisher",
    "get_publisher",
    "MessagePriority",
    "settings",
    "get_settings",
    "__version__",
]

# Service metadata
SERVICE_INFO = {
    "name": "data_acquisition",
    "version": __version__,
    "description": __description__,
    "capabilities": [
        "real_time_monitoring",
        "historical_scanning",
        "contract_discovery",
        "bytecode_extraction",
        "queue_publishing"
    ],
    "supported_chains": [
        {"id": 1, "name": "Ethereum Mainnet"},
        {"id": 5, "name": "Goerli Testnet"},
        {"id": 11155111, "name": "Sepolia Testnet"},
        {"id": 137, "name": "Polygon Mainnet"},
        {"id": 56, "name": "BSC Mainnet"},
        {"id": 42161, "name": "Arbitrum One"},
        {"id": 10, "name": "Optimism"},
    ]
}
