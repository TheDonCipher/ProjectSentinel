"""
Message Queue Publisher Module
Handles publishing contract data to RabbitMQ for analysis processing
"""

import json
import time
import threading
from typing import Dict, Any, Optional, List
from datetime import datetime
from contextlib import contextmanager
from dataclasses import dataclass, asdict
import logging
import traceback
from enum import Enum

import pika
import pika.exceptions
from pika.exchange_type import ExchangeType
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from config import settings
from utils.logger import setup_logger
from utils.metrics import MetricsCollector


logger = setup_logger(__name__)
metrics = MetricsCollector()


class MessagePriority(Enum):
    """Message priority levels"""
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


@dataclass
class QueueConfig:
    """Configuration for a message queue"""
    name: str
    durable: bool = True
    exclusive: bool = False
    auto_delete: bool = False
    arguments: Optional[Dict[str, Any]] = None
    exchange: str = ""
    routing_key: str = ""
    max_priority: int = 10


class ConnectionPool:
    """
    Connection pool for RabbitMQ connections
    Manages multiple connections for better throughput and resilience
    """

    def __init__(self, pool_size: int = 5):
        self.pool_size = pool_size
        self.connections = []
        self.channels = []
        self.lock = threading.Lock()
        self.current_index = 0
        self._initialize_pool()

    def _create_connection(self) -> pika.BlockingConnection:
        """Create a new RabbitMQ connection"""
        try:
            parameters = pika.URLParameters(settings.rabbitmq_connection_url)
            parameters.connection_attempts = 3
            parameters.retry_delay = 2.0
            parameters.heartbeat = 600
            parameters.blocked_connection_timeout = 300
            parameters.socket_timeout = 10.0

            connection = pika.BlockingConnection(parameters)
            logger.debug("Created new RabbitMQ connection")
            metrics.increment("rabbitmq.connection.created")
            return connection

        except Exception as e:
            logger.error(f"Failed to create RabbitMQ connection: {e}")
            metrics.increment("rabbitmq.connection.failed")
            raise

    def _initialize_pool(self):
        """Initialize the connection pool"""
        logger.info(f"Initializing RabbitMQ connection pool with {self.pool_size} connections")

        for i in range(self.pool_size):
            try:
                connection = self._create_connection()
                channel = connection.channel()
                channel.confirm_delivery()  # Enable publisher confirms

                self.connections.append(connection)
                self.channels.append(channel)

            except Exception as e:
                logger.warning(f"Failed to create connection {i}: {e}")
                # Continue with fewer connections if some fail
                if i == 0:
                    raise  # Must have at least one connection

        logger.info(f"Connection pool initialized with {len(self.connections)} connections")

    def get_channel(self) -> pika.channel.Channel:
        """Get an available channel from the pool"""
        with self.lock:
            # Round-robin through channels
            self.current_index = (self.current_index + 1) % len(self.channels)
            channel = self.channels[self.current_index]

            # Check if channel is still open
            if channel.is_closed or channel.connection.is_closed:
                logger.warning(f"Channel {self.current_index} is closed, recreating...")
                try:
                    connection = self._create_connection()
                    channel = connection.channel()
                    channel.confirm_delivery()

                    # Replace old connection and channel
                    old_connection = self.connections[self.current_index]
                    self.connections[self.current_index] = connection
                    self.channels[self.current_index] = channel

                    # Try to close old connection gracefully
                    try:
                        old_connection.close()
                    except:
                        pass

                except Exception as e:
                    logger.error(f"Failed to recreate channel: {e}")
                    raise

            return channel

    def close_all(self):
        """Close all connections in the pool"""
        for connection in self.connections:
            try:
                if connection.is_open:
                    connection.close()
            except Exception as e:
                logger.warning(f"Error closing connection: {e}")


class MessageQueuePublisher:
    """
    Publisher for sending messages to RabbitMQ queues
    Handles contract data publishing with reliability and monitoring
    """

    def __init__(self):
        self.connection_pool = ConnectionPool(pool_size=3)
        self.queue_configs = self._initialize_queue_configs()
        self._declare_queues()
        self.publish_lock = threading.Lock()
        self.message_count = 0
        self.error_count = 0
        self.last_error_time = None

    def _initialize_queue_configs(self) -> Dict[str, QueueConfig]:
        """Initialize queue configurations"""
        configs = {
            settings.contract_queue: QueueConfig(
                name=settings.contract_queue,
                durable=settings.queue_durable,
                arguments={
                    'x-message-ttl': settings.queue_message_ttl,
                    'x-max-length': 100000,
                    'x-overflow': 'drop-head',
                    'x-dead-letter-exchange': 'dlx',
                    'x-dead-letter-routing-key': 'failed'
                }
            ),
            settings.priority_queue: QueueConfig(
                name=settings.priority_queue,
                durable=settings.queue_durable,
                arguments={
                    'x-max-priority': 10,
                    'x-message-ttl': settings.queue_message_ttl,
                    'x-max-length': 10000,
                    'x-overflow': 'reject-publish',
                    'x-dead-letter-exchange': 'dlx',
                    'x-dead-letter-routing-key': 'failed'
                },
                max_priority=10
            ),
            settings.dead_letter_queue: QueueConfig(
                name=settings.dead_letter_queue,
                durable=True,
                arguments={
                    'x-message-ttl': 86400000,  # 24 hours
                    'x-max-length': 10000
                }
            )
        }
        return configs

    def _declare_queues(self):
        """Declare all required queues and exchanges"""
        try:
            channel = self.connection_pool.get_channel()

            # Declare dead letter exchange
            channel.exchange_declare(
                exchange='dlx',
                exchange_type=ExchangeType.direct,
                durable=True
            )

            # Declare all queues
            for config in self.queue_configs.values():
                channel.queue_declare(
                    queue=config.name,
                    durable=config.durable,
                    exclusive=config.exclusive,
                    auto_delete=config.auto_delete,
                    arguments=config.arguments
                )

                # Bind dead letter queue
                if config.name == settings.dead_letter_queue:
                    channel.queue_bind(
                        exchange='dlx',
                        queue=config.name,
                        routing_key='failed'
                    )

            logger.info("Successfully declared all queues")
            metrics.increment("rabbitmq.queues.declared")

        except Exception as e:
            logger.error(f"Failed to declare queues: {e}")
            metrics.increment("rabbitmq.queues.declaration_failed")
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(pika.exceptions.AMQPError)
    )
    def publish(
        self,
        queue_name: str,
        message: Dict[str, Any],
        priority: int = MessagePriority.NORMAL.value,
        expiration: Optional[int] = None,
        headers: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Publish a message to a queue with retry logic

        Args:
            queue_name: Name of the target queue
            message: Message payload (will be JSON serialized)
            priority: Message priority (0-10)
            expiration: Message TTL in milliseconds
            headers: Additional message headers

        Returns:
            Boolean indicating success
        """
        try:
            # Validate queue exists
            if queue_name not in self.queue_configs:
                logger.error(f"Unknown queue: {queue_name}")
                return False

            # Add metadata to message
            message['_metadata'] = {
                'publisher': 'data_acquisition',
                'published_at': datetime.utcnow().isoformat(),
                'version': '1.0',
                'retry_count': 0
            }

            # Serialize message
            message_body = json.dumps(message, default=str)

            # Prepare message properties
            properties = pika.BasicProperties(
                delivery_mode=2,  # Persistent
                priority=min(priority, 10),
                content_type='application/json',
                timestamp=int(time.time()),
                app_id='project_sentinel',
                headers=headers or {}
            )

            if expiration:
                properties.expiration = str(expiration)

            # Get channel and publish
            channel = self.connection_pool.get_channel()

            # Publish with confirmation
            channel.basic_publish(
                exchange='',
                routing_key=queue_name,
                body=message_body,
                properties=properties,
                mandatory=True  # Ensure message is routed
            )

            self.message_count += 1
            metrics.increment(f"rabbitmq.messages.published.{queue_name}")

            # Log high-priority messages
            if priority >= MessagePriority.HIGH.value:
                logger.info(
                    f"Published high-priority message to {queue_name}: "
                    f"contract={message.get('contract_address', 'unknown')}"
                )

            return True

        except pika.exceptions.UnroutableError:
            logger.error(f"Message was not routed to queue {queue_name}")
            metrics.increment(f"rabbitmq.messages.unroutable.{queue_name}")
            self._handle_unroutable_message(queue_name, message)
            return False

        except Exception as e:
            logger.error(f"Failed to publish message to {queue_name}: {e}")
            logger.debug(f"Message content: {message}")
            logger.debug(traceback.format_exc())
            metrics.increment(f"rabbitmq.messages.failed.{queue_name}")
            self.error_count += 1
            self.last_error_time = time.time()

            # Store failed message for retry
            self._store_failed_message(queue_name, message, str(e))
            return False

    def publish_batch(
        self,
        queue_name: str,
        messages: List[Dict[str, Any]],
        priority: int = MessagePriority.NORMAL.value
    ) -> int:
        """
        Publish multiple messages in a batch

        Args:
            queue_name: Name of the target queue
            messages: List of message payloads
            priority: Message priority for all messages

        Returns:
            Number of successfully published messages
        """
        success_count = 0

        try:
            channel = self.connection_pool.get_channel()

            for message in messages:
                try:
                    # Add metadata
                    message['_metadata'] = {
                        'publisher': 'data_acquisition',
                        'published_at': datetime.utcnow().isoformat(),
                        'batch_size': len(messages),
                        'batch_index': success_count
                    }

                    message_body = json.dumps(message, default=str)

                    properties = pika.BasicProperties(
                        delivery_mode=2,
                        priority=priority,
                        content_type='application/json',
                        timestamp=int(time.time())
                    )

                    channel.basic_publish(
                        exchange='',
                        routing_key=queue_name,
                        body=message_body,
                        properties=properties
                    )

                    success_count += 1

                except Exception as e:
                    logger.error(f"Failed to publish message in batch: {e}")
                    self._store_failed_message(queue_name, message, str(e))

            self.message_count += success_count
            metrics.increment(f"rabbitmq.batch.published.{queue_name}", success_count)

            logger.info(
                f"Published batch to {queue_name}: "
                f"{success_count}/{len(messages)} messages successful"
            )

        except Exception as e:
            logger.error(f"Batch publish failed: {e}")
            metrics.increment(f"rabbitmq.batch.failed.{queue_name}")

        return success_count

    def _handle_unroutable_message(self, queue_name: str, message: Dict[str, Any]):
        """Handle messages that couldn't be routed to a queue"""
        try:
            # Try to send to dead letter queue
            self.publish(
                queue_name=settings.dead_letter_queue,
                message={
                    'original_queue': queue_name,
                    'reason': 'unroutable',
                    'message': message,
                    'timestamp': datetime.utcnow().isoformat()
                },
                priority=MessagePriority.LOW.value
            )
        except Exception as e:
            logger.critical(f"Failed to send unroutable message to DLQ: {e}")

    def _store_failed_message(self, queue_name: str, message: Dict[str, Any], error: str):
        """Store failed messages for later retry or inspection"""
        try:
            # Send to dead letter queue with error information
            self.publish(
                queue_name=settings.dead_letter_queue,
                message={
                    'original_queue': queue_name,
                    'reason': 'publish_failed',
                    'error': error,
                    'message': message,
                    'timestamp': datetime.utcnow().isoformat(),
                    'retry_count': message.get('_metadata', {}).get('retry_count', 0)
                },
                priority=MessagePriority.LOW.value
            )
        except Exception as e:
            logger.critical(f"Failed to store failed message: {e}")
            # As a last resort, write to disk
            self._write_to_disk(queue_name, message, error)

    def _write_to_disk(self, queue_name: str, message: Dict[str, Any], error: str):
        """Write failed messages to disk as last resort"""
        try:
            import os
            os.makedirs("failed_messages", exist_ok=True)

            filename = f"failed_messages/{queue_name}_{int(time.time())}.json"
            with open(filename, 'w') as f:
                json.dump({
                    'queue': queue_name,
                    'error': error,
                    'message': message,
                    'timestamp': datetime.utcnow().isoformat()
                }, f, indent=2, default=str)

            logger.warning(f"Written failed message to {filename}")

        except Exception as e:
            logger.critical(f"Failed to write message to disk: {e}")

    def get_queue_size(self, queue_name: str) -> Optional[int]:
        """Get the current size of a queue"""
        try:
            channel = self.connection_pool.get_channel()
            method = channel.queue_declare(
                queue=queue_name,
                passive=True  # Don't create, just check
            )
            return method.method.message_count

        except Exception as e:
            logger.error(f"Failed to get queue size for {queue_name}: {e}")
            return None

    def purge_queue(self, queue_name: str) -> bool:
        """Purge all messages from a queue (use with caution)"""
        try:
            channel = self.connection_pool.get_channel()
            channel.queue_purge(queue_name)
            logger.warning(f"Purged queue: {queue_name}")
            metrics.increment(f"rabbitmq.queue.purged.{queue_name}")
            return True

        except Exception as e:
            logger.error(f"Failed to purge queue {queue_name}: {e}")
            return False

    def get_statistics(self) -> Dict[str, Any]:
        """Get publisher statistics"""
        uptime = time.time() - (self.last_error_time or time.time())

        stats = {
            'messages_published': self.message_count,
            'errors_encountered': self.error_count,
            'uptime_since_last_error': uptime,
            'queues': {}
        }

        # Get queue sizes
        for queue_name in self.queue_configs:
            size = self.get_queue_size(queue_name)
            if size is not None:
                stats['queues'][queue_name] = {
                    'size': size,
                    'configured': True
                }

        return stats

    def health_check(self) -> bool:
        """Check if publisher is healthy"""
        try:
            # Try to get a channel
            channel = self.connection_pool.get_channel()

            # Check if we can declare a temporary queue
            result = channel.queue_declare(
                queue='',
                exclusive=True,
                auto_delete=True
            )

            # Delete the temporary queue
            channel.queue_delete(result.method.queue)

            return True

        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False

    def close(self):
        """Close all connections and cleanup"""
        logger.info(f"Closing message publisher (published {self.message_count} messages)")
        self.connection_pool.close_all()

        # Log final statistics
        stats = self.get_statistics()
        logger.info(f"Final statistics: {stats}")


# Singleton instance
_publisher_instance = None
_publisher_lock = threading.Lock()


def get_publisher() -> MessageQueuePublisher:
    """Get or create singleton publisher instance"""
    global _publisher_instance

    if _publisher_instance is None:
        with _publisher_lock:
            if _publisher_instance is None:
                _publisher_instance = MessageQueuePublisher()

    return _publisher_instance


@contextmanager
def publisher_context():
    """Context manager for using the publisher"""
    publisher = get_publisher()
    try:
        yield publisher
    finally:
        # Don't close in context manager, let it live
        pass
