"""
Integration tests for Message Queue components
"""

import pytest
import json
import time
import threading
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add analysis engine to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'services', 'analysis_engine'))

from message_queue_consumer import AnalysisEngineConsumer, QueueConfig
from message_publisher import MessagePublisher


class TestMessageQueueIntegration:
    """Test message queue producer-consumer integration"""
    
    @pytest.fixture
    def mock_queue_config(self):
        """Mock queue configuration for testing"""
        config = QueueConfig()
        config.rabbitmq_url = "amqp://test:test@localhost:5672/test"
        config.enable_api_submission = False  # Disable API calls for testing
        return config
    
    @pytest.fixture
    def mock_consumer(self, mock_queue_config, mock_rabbitmq):
        """Mock consumer with mocked dependencies"""
        with patch('message_queue_consumer.pika') as mock_pika:
            mock_pika.BlockingConnection.return_value = mock_rabbitmq["connection"]
            mock_pika.URLParameters.return_value = "mock_params"
            
            consumer = AnalysisEngineConsumer(mock_queue_config)
            yield consumer, mock_rabbitmq
    
    def test_consumer_initialization(self, mock_consumer):
        """Test consumer initialization"""
        consumer, mock_rabbitmq = mock_consumer
        
        assert consumer.config.rabbitmq_url == "amqp://test:test@localhost:5672/test"
        assert len(consumer.detectors) > 0
        assert consumer.is_running is False
    
    def test_consumer_connection(self, mock_consumer):
        """Test consumer RabbitMQ connection"""
        consumer, mock_rabbitmq = mock_consumer
        
        # Test connection
        success = consumer.connect()
        
        assert success is True
        assert consumer.connection is not None
        assert consumer.channel is not None
        
        # Verify queue declarations
        channel = mock_rabbitmq["channel"]
        assert channel.queue_declare.call_count >= 4  # Should declare all queues
    
    def test_message_processing(self, mock_consumer, sample_analysis_results):
        """Test message processing logic"""
        consumer, mock_rabbitmq = mock_consumer
        
        # Create test message
        test_message = {
            "contract_address": "0x1234567890123456789012345678901234567890",
            "chain_id": 1,
            "bytecode": "0x608060405234801561001057600080fd5b50",
            "block_number": 18000000,
            "transaction_hash": "0xtest",
            "creation_timestamp": int(time.time()),
            "metadata": {"source": "test"}
        }
        
        # Test contract processing
        success = consumer._process_contract(test_message)
        
        # Should succeed (even if no findings)
        assert success is True
    
    def test_findings_publishing(self, mock_consumer):
        """Test findings publishing to queue"""
        consumer, mock_rabbitmq = mock_consumer
        consumer.connect()
        
        test_results = {
            "contract_address": "0x1234567890123456789012345678901234567890",
            "chain_id": 1,
            "findings": [],
            "summary": {"total_findings": 0}
        }
        
        # Test publishing
        consumer._publish_findings(test_results)
        
        # Verify publish was called
        channel = mock_rabbitmq["channel"]
        channel.basic_publish.assert_called()


class TestMessagePublisher:
    """Test message publisher functionality"""
    
    @pytest.fixture
    def mock_publisher(self, mock_rabbitmq):
        """Mock publisher with mocked RabbitMQ"""
        with patch('message_publisher.pika') as mock_pika:
            mock_pika.BlockingConnection.return_value = mock_rabbitmq["connection"]
            mock_pika.URLParameters.return_value = "mock_params"
            mock_pika.BasicProperties = lambda **kwargs: kwargs
            
            publisher = MessagePublisher("amqp://test:test@localhost:5672/")
            yield publisher, mock_rabbitmq
    
    def test_publisher_connection(self, mock_publisher):
        """Test publisher connection to RabbitMQ"""
        publisher, mock_rabbitmq = mock_publisher
        
        success = publisher.connect()
        
        assert success is True
        assert publisher.connection is not None
        assert publisher.channel is not None
    
    def test_contract_publishing(self, mock_publisher, sample_contracts):
        """Test publishing contract analysis requests"""
        publisher, mock_rabbitmq = mock_publisher
        publisher.connect()
        
        contract_data = {
            "contract_address": sample_contracts["vulnerable_contract"]["address"],
            "chain_id": sample_contracts["vulnerable_contract"]["chain_id"],
            "bytecode": sample_contracts["vulnerable_contract"]["bytecode"],
            "block_number": 18000000,
            "transaction_hash": "0xtest",
            "creation_timestamp": int(time.time()),
            "metadata": {"source": "test"}
        }
        
        # Test normal priority
        success = publisher.publish_contract(contract_data, priority=False)
        assert success is True
        
        # Test high priority
        success = publisher.publish_contract(contract_data, priority=True)
        assert success is True
        
        # Verify messages were published
        channel = mock_rabbitmq["channel"]
        assert channel.basic_publish.call_count == 2
    
    def test_batch_publishing(self, mock_publisher, sample_contracts):
        """Test batch contract publishing"""
        publisher, mock_rabbitmq = mock_publisher
        publisher.connect()
        
        contracts = [
            sample_contracts["vulnerable_contract"],
            sample_contracts["safe_contract"],
            sample_contracts["complex_contract"]
        ]
        
        success_count = 0
        for i, contract in enumerate(contracts):
            contract_data = {
                "contract_address": contract["address"],
                "chain_id": contract["chain_id"],
                "bytecode": contract["bytecode"],
                "block_number": 18000000 + i,
                "transaction_hash": f"0xtest{i}",
                "creation_timestamp": int(time.time()) + i,
                "metadata": {"source": "test", "batch_id": i}
            }
            
            if publisher.publish_contract(contract_data):
                success_count += 1
        
        assert success_count == len(contracts)
        
        # Verify all messages were published
        channel = mock_rabbitmq["channel"]
        assert channel.basic_publish.call_count == len(contracts)


class TestMessageQueueErrorHandling:
    """Test error handling in message queue operations"""
    
    def test_consumer_connection_failure(self, mock_queue_config):
        """Test consumer behavior on connection failure"""
        with patch('message_queue_consumer.pika') as mock_pika:
            # Mock connection failure
            mock_pika.BlockingConnection.side_effect = Exception("Connection failed")
            
            consumer = AnalysisEngineConsumer(mock_queue_config)
            success = consumer.connect()
            
            assert success is False
            assert consumer.connection is None
    
    def test_consumer_message_processing_error(self, mock_consumer):
        """Test consumer handling of message processing errors"""
        consumer, mock_rabbitmq = mock_consumer
        
        # Create invalid message
        invalid_message = {
            "contract_address": "invalid_address",  # Invalid format
            "chain_id": "invalid_chain",  # Invalid type
            "bytecode": None  # Invalid bytecode
        }
        
        # Should handle gracefully without crashing
        success = consumer._process_contract(invalid_message)
        assert success is False
    
    def test_publisher_connection_failure(self):
        """Test publisher behavior on connection failure"""
        with patch('message_publisher.pika') as mock_pika:
            # Mock connection failure
            mock_pika.BlockingConnection.side_effect = Exception("Connection failed")
            
            publisher = MessagePublisher("amqp://invalid:invalid@localhost:5672/")
            success = publisher.connect()
            
            assert success is False
    
    def test_publisher_publishing_failure(self, mock_publisher):
        """Test publisher handling of publishing failures"""
        publisher, mock_rabbitmq = mock_publisher
        publisher.connect()
        
        # Mock publishing failure
        channel = mock_rabbitmq["channel"]
        channel.basic_publish.side_effect = Exception("Publishing failed")
        
        contract_data = {
            "contract_address": "0x1234567890123456789012345678901234567890",
            "chain_id": 1,
            "bytecode": "0x608060405234801561001057600080fd5b50",
            "block_number": 18000000,
            "transaction_hash": "0xtest",
            "creation_timestamp": int(time.time()),
            "metadata": {"source": "test"}
        }
        
        success = publisher.publish_contract(contract_data)
        assert success is False


class TestMessageQueuePerformance:
    """Test message queue performance characteristics"""
    
    @pytest.mark.slow
    def test_consumer_throughput(self, mock_consumer, sample_contracts):
        """Test consumer message processing throughput"""
        consumer, mock_rabbitmq = mock_consumer
        
        # Create multiple test messages
        messages = []
        for i in range(10):
            message = {
                "contract_address": f"0x123456789012345678901234567890123456789{i:01d}",
                "chain_id": 1,
                "bytecode": sample_contracts["vulnerable_contract"]["bytecode"],
                "block_number": 18000000 + i,
                "transaction_hash": f"0xtest{i}",
                "creation_timestamp": int(time.time()) + i,
                "metadata": {"source": "test", "index": i}
            }
            messages.append(message)
        
        # Process messages and measure time
        start_time = time.time()
        
        processed_count = 0
        for message in messages:
            if consumer._process_contract(message):
                processed_count += 1
        
        elapsed_time = time.time() - start_time
        
        # Should process at least 5 messages per second
        throughput = processed_count / elapsed_time
        assert throughput >= 5.0
        assert processed_count == len(messages)
    
    @pytest.mark.slow
    def test_publisher_throughput(self, mock_publisher, sample_contracts):
        """Test publisher message publishing throughput"""
        publisher, mock_rabbitmq = mock_publisher
        publisher.connect()
        
        # Create multiple contract data
        contracts = []
        for i in range(20):
            contract = {
                "contract_address": f"0x123456789012345678901234567890123456789{i:01d}",
                "chain_id": 1,
                "bytecode": sample_contracts["safe_contract"]["bytecode"],
                "block_number": 18000000 + i,
                "transaction_hash": f"0xtest{i}",
                "creation_timestamp": int(time.time()) + i,
                "metadata": {"source": "test", "index": i}
            }
            contracts.append(contract)
        
        # Publish messages and measure time
        start_time = time.time()
        
        published_count = 0
        for contract in contracts:
            if publisher.publish_contract(contract):
                published_count += 1
        
        elapsed_time = time.time() - start_time
        
        # Should publish at least 10 messages per second
        throughput = published_count / elapsed_time
        assert throughput >= 10.0
        assert published_count == len(contracts)


class TestMessageQueueReliability:
    """Test message queue reliability features"""
    
    def test_message_acknowledgment(self, mock_consumer):
        """Test proper message acknowledgment"""
        consumer, mock_rabbitmq = mock_consumer
        consumer.connect()
        
        # Mock successful message processing
        test_message = json.dumps({
            "contract_address": "0x1234567890123456789012345678901234567890",
            "chain_id": 1,
            "bytecode": "0x608060405234801561001057600080fd5b50",
            "block_number": 18000000,
            "transaction_hash": "0xtest",
            "creation_timestamp": int(time.time()),
            "metadata": {"source": "test"}
        })
        
        # Mock method and properties objects
        mock_method = Mock()
        mock_method.delivery_tag = "test_tag"
        mock_properties = Mock()
        
        # Test message callback
        consumer._message_callback(
            mock_rabbitmq["channel"],
            mock_method,
            mock_properties,
            test_message
        )
        
        # Should acknowledge successful processing
        mock_rabbitmq["channel"].basic_ack.assert_called_with(delivery_tag="test_tag")
    
    def test_message_rejection_on_error(self, mock_consumer):
        """Test message rejection on processing errors"""
        consumer, mock_rabbitmq = mock_consumer
        consumer.connect()
        
        # Invalid JSON message
        invalid_message = "invalid json"
        
        mock_method = Mock()
        mock_method.delivery_tag = "test_tag"
        mock_properties = Mock()
        
        # Test message callback with invalid data
        consumer._message_callback(
            mock_rabbitmq["channel"],
            mock_method,
            mock_properties,
            invalid_message
        )
        
        # Should reject message without requeue
        mock_rabbitmq["channel"].basic_nack.assert_called_with(
            delivery_tag="test_tag", 
            requeue=False
        )
    
    def test_message_requeue_on_temporary_failure(self, mock_consumer):
        """Test message requeue on temporary failures"""
        consumer, mock_rabbitmq = mock_consumer
        consumer.connect()
        
        # Mock temporary processing failure
        with patch.object(consumer, '_process_contract', return_value=False):
            test_message = json.dumps({
                "contract_address": "0x1234567890123456789012345678901234567890",
                "chain_id": 1,
                "bytecode": "0x608060405234801561001057600080fd5b50",
                "block_number": 18000000,
                "transaction_hash": "0xtest",
                "creation_timestamp": int(time.time()),
                "metadata": {"source": "test"}
            })
            
            mock_method = Mock()
            mock_method.delivery_tag = "test_tag"
            mock_properties = Mock()
            
            consumer._message_callback(
                mock_rabbitmq["channel"],
                mock_method,
                mock_properties,
                test_message
            )
            
            # Should requeue message for retry
            mock_rabbitmq["channel"].basic_nack.assert_called_with(
                delivery_tag="test_tag", 
                requeue=True
            )