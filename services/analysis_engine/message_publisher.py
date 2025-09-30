#!/usr/bin/env python3
"""
Message Publisher for Testing RabbitMQ Integration
Simulates the Data Acquisition Service sending contract analysis requests
"""

import json
import sys
import os
import time
import argparse
from typing import Dict, Any, List
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Try to import pika, fallback to mock if not available
try:
    import pika
    PIKA_AVAILABLE = True
except ImportError:
    print("⚠️  pika not available - install with: pip install pika")
    PIKA_AVAILABLE = False
    sys.exit(1)


class MessagePublisher:
    """
    Publisher for sending contract analysis requests to RabbitMQ
    Simulates the Data Acquisition Service
    """
    
    def __init__(self, rabbitmq_url: str = "amqp://sentinel_user:sentinel_pass_dev@localhost:5672/sentinel_vhost"):
        self.rabbitmq_url = rabbitmq_url
        self.connection = None
        self.channel = None
        
    def connect(self) -> bool:
        """Connect to RabbitMQ"""
        try:
            print(f"🔌 Connecting to RabbitMQ: {self.rabbitmq_url}")
            
            self.connection = pika.BlockingConnection(
                pika.URLParameters(self.rabbitmq_url)
            )
            self.channel = self.connection.channel()
            
            # Declare queues (in case they don't exist)
            queues = ["contract_analysis", "priority_analysis", "vulnerability_findings", "failed_analysis"]
            for queue in queues:
                self.channel.queue_declare(queue=queue, durable=True)
            
            print("✅ Connected to RabbitMQ successfully")
            return True
            
        except Exception as e:
            print(f"❌ Failed to connect to RabbitMQ: {e}")
            return False
    
    def publish_contract(self, contract_data: Dict[str, Any], priority: bool = False) -> bool:
        """Publish a contract analysis request"""
        try:
            queue = "priority_analysis" if priority else "contract_analysis"
            
            message = json.dumps(contract_data)
            
            properties = pika.BasicProperties(
                delivery_mode=2,  # Persistent
                timestamp=int(time.time()),
                content_type='application/json',
                priority=10 if priority else 0
            )
            
            self.channel.basic_publish(
                exchange='',
                routing_key=queue,
                body=message,
                properties=properties
            )
            
            print(f"📤 Published contract {contract_data['contract_address']} to {queue}")
            return True
            
        except Exception as e:
            print(f"❌ Failed to publish contract: {e}")
            return False
    
    def close(self):
        """Close connection"""
        if self.connection and not self.connection.is_closed:
            self.connection.close()
            print("🔌 Connection closed")


def create_test_contracts() -> List[Dict[str, Any]]:
    """Create test contract data"""
    contracts = [
        {
            "contract_address": "0x1234567890123456789012345678901234567890",
            "chain_id": 1,
            "bytecode": "0x608060405234801561001057600080fd5b50600436106100365760003560e01c8063a9059cbb1461003b578063dd62ed3e14610057575b600080fd5b610055600480360381019061005091906102c7565b610087565b005b610071600480360381019061006c9190610307565b6100a5565b60405161007e9190610356565b60405180910390f35b6000811161009457600080fd5b6100a033836100ca565b505050565b60006020528160005260406000206020528060005260406000206000915091505481565b80600160008473ffffffffffffffffffffffffffffffffffffffff1673ffffffffffffffffffffffffffffffffffffffff168152602001908152602001600020600082825461011991906103a0565b9250508190555080600160008373ffffffffffffffffffffffffffffffffffffffff1673ffffffffffffffffffffffffffffffffffffffff168152602001908152602001600020600082825461016f91906103f6565b92505081905550505050",
            "block_number": 18000000,
            "transaction_hash": "0xabcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
            "creation_timestamp": int(time.time()),
            "metadata": {
                "source": "test_publisher",
                "contract_size": 752,
                "deployment_cost": "0.05 ETH",
                "compiler_version": "0.8.19"
            }
        },
        {
            "contract_address": "0xabcdefabcdefabcdefabcdefabcdefabcdefabcd",
            "chain_id": 1,
            "bytecode": "0x6080604052348015600f57600080fd5b506004361060285760003560e01c80632e64cec114602d575b600080fd5b60336047565b604051603e9190605d565b60405180910390f35b60008054905090565b6057816076565b82525050565b6000602082019050607060008301846050565b92915050565b600081905091905056fea2646970667358221220",
            "block_number": 18000001,
            "transaction_hash": "0x123456789abcdef123456789abcdef123456789abcdef123456789abcdef1234",
            "creation_timestamp": int(time.time()) - 60,
            "metadata": {
                "source": "test_publisher",
                "contract_size": 280,
                "deployment_cost": "0.02 ETH",
                "compiler_version": "0.8.19"
            }
        },
        {
            "contract_address": "0xdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef",
            "chain_id": 1,
            "bytecode": "0x608060405234801561001057600080fd5b506000600160006101000a81548160ff021916908315150217905550610150806100396000396000f3fe608060405234801561001057600080fd5b50600436106100365760003560e01c80638129fc1c1461003b578063fd5c70c314610045575b600080fd5b610043610063565b005b61004d6100a4565b60405161005a91906100c7565b60405180910390f35b6000600160009054906101000a900460ff161561007f57600080fd5b6001600160006101000a81548160ff0219169083151502179055507f000000000000000000000000000000000000000000000000000000000000000034610103565b60008054905090565b6000819050919050565b6100c1816100ae565b82525050565b60006020820190506100dc60008301846100b8565b92915050565b7f4e487b7100000000000000000000000000000000000000000000000000000000600052601160045260246000fd5b600061011d826100ae565b9150610128836100ae565b9250828201905080821115610140576101406100e2565b5b9291505056fea26469706673582212",
            "block_number": 18000002,
            "transaction_hash": "0xfedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210",
            "creation_timestamp": int(time.time()) - 120,
            "metadata": {
                "source": "test_publisher",
                "contract_size": 600,
                "deployment_cost": "0.03 ETH",
                "compiler_version": "0.8.19",
                "has_vulnerabilities": True
            }
        }
    ]
    
    return contracts


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Publish test contracts to RabbitMQ")
    parser.add_argument(
        "--url", 
        default="amqp://sentinel_user:sentinel_pass_dev@localhost:5672/sentinel_vhost",
        help="RabbitMQ connection URL"
    )
    parser.add_argument(
        "--count", 
        type=int, 
        default=3,
        help="Number of contracts to publish"
    )
    parser.add_argument(
        "--priority", 
        action="store_true",
        help="Send to priority queue"
    )
    parser.add_argument(
        "--interval", 
        type=float, 
        default=2.0,
        help="Interval between messages in seconds"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("📤 Project Sentinel - Message Publisher")
    print("=" * 80)
    
    # Create publisher
    publisher = MessagePublisher(args.url)
    
    if not publisher.connect():
        return 1
    
    try:
        # Get test contracts
        contracts = create_test_contracts()
        
        print(f"📋 Publishing {min(args.count, len(contracts))} contracts...")
        print(f"⏱️  Interval: {args.interval}s")
        print(f"🔥 Priority: {'Yes' if args.priority else 'No'}")
        print()
        
        published_count = 0
        
        for i in range(min(args.count, len(contracts))):
            contract = contracts[i % len(contracts)]
            
            # Add unique timestamp to avoid duplicate processing
            contract = contract.copy()
            contract["creation_timestamp"] = int(time.time())
            contract["metadata"]["publish_timestamp"] = datetime.utcnow().isoformat()
            contract["metadata"]["message_id"] = f"test_{i+1}_{int(time.time())}"
            
            print(f"📤 Publishing message {i+1}/{args.count}:")
            print(f"   Contract: {contract['contract_address']}")
            print(f"   Chain: {contract['chain_id']}")
            print(f"   Bytecode: {len(contract['bytecode'])} chars")
            
            success = publisher.publish_contract(contract, args.priority)
            
            if success:
                published_count += 1
                print(f"   ✅ Published successfully")
            else:
                print(f"   ❌ Failed to publish")
            
            if i < args.count - 1:  # Don't sleep after last message
                time.sleep(args.interval)
        
        print()
        print(f"📊 Summary: {published_count}/{args.count} contracts published successfully")
        
        if published_count > 0:
            print("✅ Messages are now in the queue waiting for analysis!")
            print("🚀 Start the consumer with: python3 message_queue_consumer.py")
            print("🌐 View RabbitMQ Management UI at: http://localhost:15672")
            print("   Username: sentinel_user")
            print("   Password: sentinel_pass_dev")
        
        return 0
        
    except KeyboardInterrupt:
        print("\n⏹️  Publishing interrupted")
        return 0
    except Exception as e:
        print(f"❌ Publishing failed: {e}")
        return 1
    finally:
        publisher.close()


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)