#!/usr/bin/env python3
"""
RabbitMQ Connection Test
Tests connectivity and queue operations for Project Sentinel
"""

import sys
import time
import json
from typing import Dict, Any

# Try to import pika
try:
    import pika
    PIKA_AVAILABLE = True
    print("✅ pika library available")
except ImportError:
    print("❌ pika library not found")
    print("   Install with: pip3 install pika")
    sys.exit(1)


def test_connection(rabbitmq_url: str) -> bool:
    """Test basic RabbitMQ connection"""
    try:
        print(f"🔌 Testing connection to: {rabbitmq_url}")
        
        connection = pika.BlockingConnection(pika.URLParameters(rabbitmq_url))
        channel = connection.channel()
        
        print("✅ Connection successful!")
        
        # Test queue operations
        test_queue = "test_connection_queue"
        
        # Declare queue
        channel.queue_declare(queue=test_queue, durable=False, auto_delete=True)
        print(f"✅ Queue '{test_queue}' declared")
        
        # Publish test message
        test_message = {
            "test": True,
            "timestamp": int(time.time()),
            "message": "RabbitMQ connection test"
        }
        
        channel.basic_publish(
            exchange='',
            routing_key=test_queue,
            body=json.dumps(test_message)
        )
        print("✅ Test message published")
        
        # Consume test message
        method_frame, header_frame, body = channel.basic_get(queue=test_queue, auto_ack=True)
        
        if method_frame:
            received_message = json.loads(body)
            print(f"✅ Test message received: {received_message['message']}")
        else:
            print("❌ No message received")
            return False
        
        # Cleanup
        channel.queue_delete(queue=test_queue)
        connection.close()
        
        print("✅ Connection test completed successfully!")
        return True
        
    except pika.exceptions.AMQPConnectionError as e:
        print(f"❌ Connection failed: {e}")
        print("   Check if RabbitMQ is running and credentials are correct")
        return False
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False


def test_sentinel_queues(rabbitmq_url: str) -> bool:
    """Test Project Sentinel specific queues"""
    try:
        print(f"🔍 Testing Sentinel queues...")
        
        connection = pika.BlockingConnection(pika.URLParameters(rabbitmq_url))
        channel = connection.channel()
        
        # Declare Sentinel queues
        queues = [
            ("contract_analysis", {}),
            ("priority_analysis", {"x-max-priority": 10}),
            ("vulnerability_findings", {}),
            ("failed_analysis", {})
        ]
        
        for queue_name, arguments in queues:
            channel.queue_declare(
                queue=queue_name,
                durable=True,
                arguments=arguments if arguments else None
            )
            print(f"✅ Queue '{queue_name}' ready")
        
        # Test priority queue
        priority_queue = "priority_analysis"
        
        # Send high priority message
        high_priority_msg = {"priority": "high", "test": True}
        channel.basic_publish(
            exchange='',
            routing_key=priority_queue,
            body=json.dumps(high_priority_msg),
            properties=pika.BasicProperties(priority=10)
        )
        
        # Send low priority message  
        low_priority_msg = {"priority": "low", "test": True}
        channel.basic_publish(
            exchange='',
            routing_key=priority_queue,
            body=json.dumps(low_priority_msg),
            properties=pika.BasicProperties(priority=1)
        )
        
        print("✅ Priority messages sent")
        
        # Check queue status
        method = channel.queue_declare(queue=priority_queue, passive=True)
        message_count = method.method.message_count
        print(f"✅ Priority queue has {message_count} messages")
        
        # Clean up test messages
        while True:
            method_frame, header_frame, body = channel.basic_get(queue=priority_queue, auto_ack=True)
            if not method_frame:
                break
        
        connection.close()
        print("✅ Sentinel queues test completed!")
        return True
        
    except Exception as e:
        print(f"❌ Sentinel queues test failed: {e}")
        return False


def main():
    """Main test runner"""
    print("=" * 80)
    print("🧪 Project Sentinel - RabbitMQ Connection Test")
    print("=" * 80)
    
    # Test configurations
    test_configs = [
        {
            "name": "Default (Docker)",
            "url": "amqp://sentinel_user:sentinel_pass_dev@localhost:5672/sentinel_vhost"
        },
        {
            "name": "Default (Native)",
            "url": "amqp://sentinel_user:sentinel_pass_dev@localhost:5672/"
        },
        {
            "name": "Guest (Default RabbitMQ)",
            "url": "amqp://guest:guest@localhost:5672/"
        }
    ]
    
    success_count = 0
    
    for config in test_configs:
        print(f"\n🧪 Testing configuration: {config['name']}")
        print(f"   URL: {config['url']}")
        
        # Test basic connection
        if test_connection(config['url']):
            print(f"✅ Basic connection test passed for {config['name']}")
            
            # Test Sentinel specific features
            if test_sentinel_queues(config['url']):
                print(f"✅ Sentinel queues test passed for {config['name']}")
                success_count += 1
                
                # If we found a working config, use it for remaining tests
                print(f"\n🎉 Found working RabbitMQ configuration: {config['name']}")
                print(f"   Use this URL in your applications: {config['url']}")
                break
            else:
                print(f"⚠️  Sentinel queues test failed for {config['name']}")
        else:
            print(f"❌ Basic connection test failed for {config['name']}")
    
    print(f"\n{'=' * 80}")
    print("📊 Test Summary")
    print(f"{'=' * 80}")
    
    if success_count > 0:
        print(f"✅ RabbitMQ is working correctly!")
        print(f"✅ {success_count} configuration(s) tested successfully")
        print(f"\n🚀 You can now run:")
        print(f"   python3 message_queue_consumer.py")
        print(f"   python3 message_publisher.py")
        return 0
    else:
        print(f"❌ No working RabbitMQ configuration found")
        print(f"\n🔧 Troubleshooting:")
        print(f"   1. Make sure RabbitMQ is running")
        print(f"   2. Check if the service is listening on port 5672")
        print(f"   3. Verify credentials and vhost configuration")
        print(f"   4. Check firewall settings")
        print(f"\n📋 Quick setup commands:")
        print(f"   # Using Docker:")
        print(f"   docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 \\")
        print(f"     -e RABBITMQ_DEFAULT_USER=sentinel_user \\")
        print(f"     -e RABBITMQ_DEFAULT_PASS=sentinel_pass_dev \\")
        print(f"     rabbitmq:3.12-management")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)