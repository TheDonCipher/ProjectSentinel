#!/usr/bin/env python3
"""
End-to-End Integration Test
Tests the complete message queue integration pipeline
"""

import sys
import os
import time
import json
import threading
import signal
from typing import Dict, Any, List

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from message_queue_consumer import AnalysisEngineConsumer, QueueConfig
from message_publisher import MessagePublisher, create_test_contracts


class IntegrationTest:
    """End-to-end integration test for message queue pipeline"""
    
    def __init__(self):
        self.config = QueueConfig()
        self.consumer = None
        self.publisher = None
        self.consumer_thread = None
        self.test_results = {
            "messages_sent": 0,
            "messages_processed": 0,
            "findings_generated": 0,
            "errors": []
        }
        
    def setup(self) -> bool:
        """Setup test environment"""
        print("🔧 Setting up integration test...")
        
        # Try to import required dependencies
        try:
            import pika
            print("✅ pika available")
        except ImportError:
            print("❌ pika not available - install with: pip install pika")
            return False
        
        try:
            import requests
            print("✅ requests available")
        except ImportError:
            print("⚠️  requests not available - install with: pip install requests")
            print("   (Backend API submission will be disabled)")
            self.config.enable_api_submission = False
        
        # Initialize consumer and publisher
        self.consumer = AnalysisEngineConsumer(self.config)
        self.publisher = MessagePublisher(self.config.rabbitmq_url)
        
        # Test connections
        if not self.publisher.connect():
            print("❌ Failed to connect publisher to RabbitMQ")
            return False
        
        if not self.consumer.connect():
            print("❌ Failed to connect consumer to RabbitMQ")
            return False
        
        print("✅ Setup completed successfully")
        return True
    
    def start_consumer_thread(self):
        """Start consumer in background thread"""
        def consumer_worker():
            try:
                self.consumer.start_consuming()
            except Exception as e:
                self.test_results["errors"].append(f"Consumer error: {e}")
        
        self.consumer_thread = threading.Thread(target=consumer_worker, daemon=True)
        self.consumer_thread.start()
        print("🚀 Consumer started in background thread")
        
        # Give consumer time to start
        time.sleep(2)
    
    def send_test_messages(self, count: int = 3) -> bool:
        """Send test messages to queue"""
        print(f"📤 Sending {count} test messages...")
        
        contracts = create_test_contracts()
        
        for i in range(count):
            contract = contracts[i % len(contracts)].copy()
            
            # Make each message unique
            contract["creation_timestamp"] = int(time.time()) + i
            contract["metadata"]["test_id"] = f"integration_test_{i+1}"
            
            # Send with different priorities
            priority = i % 2 == 0  # Alternate between normal and priority
            
            success = self.publisher.publish_contract(contract, priority)
            
            if success:
                self.test_results["messages_sent"] += 1
                print(f"   ✅ Message {i+1} sent ({'priority' if priority else 'normal'})")
            else:
                print(f"   ❌ Message {i+1} failed")
                self.test_results["errors"].append(f"Failed to send message {i+1}")
            
            time.sleep(0.5)  # Small delay between messages
        
        return self.test_results["messages_sent"] == count
    
    def wait_for_processing(self, timeout: int = 60):
        """Wait for messages to be processed"""
        print(f"⏳ Waiting for message processing (timeout: {timeout}s)...")
        
        start_time = time.time()
        last_processed = 0
        
        while time.time() - start_time < timeout:
            current_processed = self.consumer.processed_count
            current_errors = self.consumer.error_count
            
            if current_processed != last_processed:
                print(f"   📊 Processed: {current_processed}, Errors: {current_errors}")
                last_processed = current_processed
            
            # Check if all messages processed
            if current_processed >= self.test_results["messages_sent"]:
                self.test_results["messages_processed"] = current_processed
                print(f"✅ All messages processed!")
                return True
            
            time.sleep(1)
        
        print(f"⏰ Timeout reached - processed {self.consumer.processed_count}/{self.test_results['messages_sent']} messages")
        self.test_results["messages_processed"] = self.consumer.processed_count
        return False
    
    def check_queue_status(self):
        """Check queue status and message counts"""
        try:
            # This is a simplified check - in real implementation would use RabbitMQ management API
            health = self.consumer.health_check()
            
            print("📊 Queue Status:")
            print(f"   Consumer running: {health['is_running']}")
            print(f"   Connection open: {health['connection_open']}")
            print(f"   Detectors loaded: {health['detectors_loaded']}")
            print(f"   Success rate: {health['success_rate']:.1f}%")
            
        except Exception as e:
            print(f"⚠️  Could not check queue status: {e}")
    
    def cleanup(self):
        """Cleanup test resources"""
        print("🧹 Cleaning up...")
        
        if self.consumer:
            self.consumer.stop()
        
        if self.publisher:
            self.publisher.close()
        
        print("✅ Cleanup completed")
    
    def run_test(self, message_count: int = 3) -> bool:
        """Run the complete integration test"""
        print("=" * 80)
        print("🧪 Project Sentinel - Integration Test")
        print("=" * 80)
        
        try:
            # Setup
            if not self.setup():
                return False
            
            # Start consumer
            self.start_consumer_thread()
            
            # Send test messages
            if not self.send_test_messages(message_count):
                print("❌ Failed to send all test messages")
                return False
            
            # Wait for processing
            all_processed = self.wait_for_processing()
            
            # Check final status
            self.check_queue_status()
            
            # Results
            print(f"\n{'=' * 80}")
            print("📊 Integration Test Results")
            print(f"{'=' * 80}")
            print(f"Messages sent: {self.test_results['messages_sent']}")
            print(f"Messages processed: {self.test_results['messages_processed']}")
            print(f"Processing success rate: {(self.test_results['messages_processed'] / self.test_results['messages_sent'] * 100):.1f}%")
            
            if self.test_results["errors"]:
                print(f"Errors encountered: {len(self.test_results['errors'])}")
                for error in self.test_results["errors"]:
                    print(f"  - {error}")
            
            if all_processed and not self.test_results["errors"]:
                print("\n🎉 Integration test PASSED!")
                print("✅ Message queue integration is working correctly")
                return True
            else:
                print("\n⚠️  Integration test COMPLETED with issues")
                print("🔧 Check the errors above for troubleshooting")
                return False
                
        except KeyboardInterrupt:
            print("\n⏹️  Test interrupted by user")
            return False
        except Exception as e:
            print(f"\n❌ Test failed with error: {e}")
            self.test_results["errors"].append(str(e))
            return False
        finally:
            self.cleanup()


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run integration test for message queue")
    parser.add_argument("--messages", type=int, default=3, help="Number of test messages to send")
    parser.add_argument("--rabbitmq-url", help="RabbitMQ connection URL")
    
    args = parser.parse_args()
    
    # Create test instance
    test = IntegrationTest()
    
    # Override config if provided
    if args.rabbitmq_url:
        test.config.rabbitmq_url = args.rabbitmq_url
    
    # Run test
    success = test.run_test(args.messages)
    
    if success:
        print("\n🚀 Ready for production!")
        print("   Start consumer: python3 message_queue_consumer.py")
        print("   Send messages: python3 message_publisher.py")
        return 0
    else:
        print("\n🔧 Integration needs attention")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)