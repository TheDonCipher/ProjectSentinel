#!/usr/bin/env python3
"""
RabbitMQ Message Queue Consumer for Analysis Engine
Handles real-time contract analysis requests from data acquisition service
"""

import json
import sys
import os
import time
import signal
import logging
from typing import Dict, Any, Optional, Callable
from datetime import datetime
from dataclasses import dataclass

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import core analysis components
from detectors.base import AnalysisContext, VulnerabilityFinding
from detectors.reentrancy import ReentrancyDetector
from detectors.integer_overflow import IntegerOverflowDetector  
from detectors.unchecked_calls import UncheckedCallsDetector
from tools.slither_wrapper import SlitherAnalyzer
from tools.pattern_matcher import PatternMatcher

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Try to import pika, fallback to mock if not available
try:
    import pika
    PIKA_AVAILABLE = True
except ImportError:
    logger.warning("pika not available - using mock for development")
    PIKA_AVAILABLE = False
    
    # Mock pika for development/testing
    class MockChannel:
        def queue_declare(self, queue, durable=True, **kwargs):
            logger.info(f"Mock: Declaring queue {queue}")
            
        def basic_qos(self, prefetch_count):
            logger.info(f"Mock: Setting QoS prefetch_count={prefetch_count}")
            
        def basic_consume(self, queue, on_message_callback, **kwargs):
            logger.info(f"Mock: Setting consumer for queue {queue}")
            
        def start_consuming(self):
            logger.info("Mock: Starting consumption (simulation mode)")
            # Simulate consumption for testing
            self._simulate_consumption()
            
        def stop_consuming(self):
            logger.info("Mock: Stopping consumption")
            
        def basic_ack(self, delivery_tag):
            logger.info(f"Mock: ACK message {delivery_tag}")
            
        def basic_nack(self, delivery_tag, requeue=False):
            logger.info(f"Mock: NACK message {delivery_tag}, requeue={requeue}")
            
        def basic_publish(self, exchange, routing_key, body, properties=None):
            logger.info(f"Mock: Publishing to {routing_key}: {len(body)} bytes")
            
        def _simulate_consumption(self):
            """Simulate message consumption for testing"""
            time.sleep(1)
            
            # Create mock messages
            test_messages = [
                {
                    "contract_address": "0x1234567890123456789012345678901234567890",
                    "chain_id": 1,
                    "bytecode": "0x608060405234801561001057600080fd5b50600436106100365760003560e01c8063a9059cbb1461003b578063dd62ed3e14610057575b600080fd5b610055600480360381019061005091906102c7565b610087565b005b610071600480360381019061006c9190610307565b6100a5565b60405161007e9190610356565b60405180910390f35b6000811161009457600080fd5b6100a033836100ca565b505050565b60006020528160005260406000206020528060005260406000206000915091505481565b80600160008473ffffffffffffffffffffffffffffffffffffffff1673ffffffffffffffffffffffffffffffffffffffff168152602001908152602001600020600082825461011991906103a0565b9250508190555080600160008373ffffffffffffffffffffffffffffffffffffffff1673ffffffffffffffffffffffffffffffffffffffff168152602001908152602001600020600082825461016f91906103f6565b92505081905550505050",
                    "block_number": 18000000,
                    "transaction_hash": "0xabcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
                    "creation_timestamp": int(time.time()),
                    "metadata": {"source": "mock", "contract_size": 500}
                }
            ]
            
            for message in test_messages:
                logger.info(f"Mock: Processing message for {message['contract_address']}")
                if hasattr(self, '_callback') and self._callback:
                    self._callback(self, type('Method', (), {'delivery_tag': 1})(), None, json.dumps(message))
                time.sleep(2)
    
    class MockConnection:
        def __init__(self, *args, **kwargs):
            self.is_closed = False
            
        def channel(self):
            return MockChannel()
            
        def close(self):
            self.is_closed = True
            logger.info("Mock: Connection closed")
    
    # Create mock pika module
    pika = type('MockPika', (), {
        'BlockingConnection': MockConnection,
        'URLParameters': lambda url: f"mock://{url}",
        'BasicProperties': lambda **kwargs: kwargs
    })()


@dataclass
class QueueConfig:
    """Configuration for RabbitMQ queues"""
    rabbitmq_url: str = "amqp://sentinel_user:sentinel_pass_dev@localhost:5672/sentinel_vhost"
    contract_queue: str = "contract_analysis"
    priority_queue: str = "priority_analysis"
    findings_queue: str = "vulnerability_findings"
    dead_letter_queue: str = "failed_analysis"
    prefetch_count: int = 1
    max_retries: int = 3
    retry_delay: int = 30  # seconds
    backend_api_url: str = "http://localhost:8000"
    api_timeout: int = 30
    enable_api_submission: bool = True


class AnalysisEngineConsumer:
    """
    RabbitMQ Consumer for the Analysis Engine
    Processes contract analysis requests in real-time
    """
    
    def __init__(self, config: Optional[QueueConfig] = None):
        self.config = config or QueueConfig()
        self.connection = None
        self.channel = None
        self.detectors = []
        self.is_running = False
        self.processed_count = 0
        self.error_count = 0
        
        # Initialize signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        self._initialize_detectors()
        
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.stop()
        
    def _initialize_detectors(self):
        """Initialize all available detectors"""
        logger.info("Initializing detectors...")
        
        detector_classes = [
            ReentrancyDetector,
            IntegerOverflowDetector,
            UncheckedCallsDetector,
            SlitherAnalyzer,
            PatternMatcher
        ]
        
        for DetectorClass in detector_classes:
            try:
                detector = DetectorClass()
                self.detectors.append(detector)
                logger.info(f"✓ Initialized {detector.name}")
            except Exception as e:
                logger.error(f"✗ Failed to initialize {DetectorClass.__name__}: {e}")
        
        logger.info(f"Initialized {len(self.detectors)} detectors")
        
    def connect(self) -> bool:
        """Establish connection to RabbitMQ"""
        try:
            logger.info(f"Connecting to RabbitMQ: {self.config.rabbitmq_url}")
            
            if PIKA_AVAILABLE:
                self.connection = pika.BlockingConnection(
                    pika.URLParameters(self.config.rabbitmq_url)
                )
            else:
                self.connection = pika.BlockingConnection(self.config.rabbitmq_url)
                
            self.channel = self.connection.channel()
            
            # Declare queues
            self._declare_queues()
            
            # Set QoS
            self.channel.basic_qos(prefetch_count=self.config.prefetch_count)
            
            logger.info("✓ Successfully connected to RabbitMQ")
            return True
            
        except Exception as e:
            logger.error(f"✗ Failed to connect to RabbitMQ: {e}")
            return False
    
    def _declare_queues(self):
        """Declare all required queues"""
        queues = [
            (self.config.contract_queue, {}),
            (self.config.priority_queue, {'x-max-priority': 10}),
            (self.config.findings_queue, {}),
            (self.config.dead_letter_queue, {})
        ]
        
        for queue_name, arguments in queues:
            self.channel.queue_declare(
                queue=queue_name,
                durable=True,
                arguments=arguments if arguments else None
            )
            logger.info(f"✓ Declared queue: {queue_name}")
    
    def start_consuming(self):
        """Start consuming messages from queues"""
        if not self.connection or self.connection.is_closed:
            if not self.connect():
                return False
        
        logger.info("Starting message consumption...")
        self.is_running = True
        
        # Set up consumers for both queues
        self.channel.basic_consume(
            queue=self.config.priority_queue,
            on_message_callback=self._message_callback
        )
        self.channel.basic_consume(
            queue=self.config.contract_queue,
            on_message_callback=self._message_callback
        )
        
        # Store callback for mock
        if hasattr(self.channel, '_callback'):
            self.channel._callback = self._message_callback
        
        logger.info("✓ Consumers registered, starting consumption...")
        
        try:
            self.channel.start_consuming()
        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt")
        except Exception as e:
            logger.error(f"Consumption error: {e}")
        finally:
            self.stop()
            
        return True
    
    def _message_callback(self, ch, method, properties, body):
        """Process incoming messages"""
        try:
            # Parse message
            message = json.loads(body)
            contract_address = message.get('contract_address', 'unknown')
            
            logger.info(f"📨 Processing contract: {contract_address}")
            
            # Process the contract
            success = self._process_contract(message)
            
            if success:
                # Acknowledge message
                ch.basic_ack(delivery_tag=method.delivery_tag)
                self.processed_count += 1
                logger.info(f"✓ Contract {contract_address} processed successfully")
            else:
                # Reject and requeue
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
                self.error_count += 1
                logger.error(f"✗ Contract {contract_address} processing failed")
                
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON message: {e}")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            self.error_count += 1
        except Exception as e:
            logger.error(f"Message processing error: {e}")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
            self.error_count += 1
    
    def _process_contract(self, message: Dict[str, Any]) -> bool:
        """Process a single contract analysis request"""
        try:
            # Create analysis context
            context = AnalysisContext(
                contract_address=message['contract_address'],
                chain_id=message['chain_id'],
                bytecode=message['bytecode'],
                metadata=message.get('metadata', {})
            )
            
            # Run all detectors
            all_findings = []
            detector_results = {}
            
            for detector in self.detectors:
                detector_name = detector.name
                logger.debug(f"🔍 Running {detector_name}...")
                
                try:
                    start_time = time.time()
                    findings = detector.detect(context)
                    duration = time.time() - start_time
                    
                    detector_results[detector_name] = {
                        "findings_count": len(findings),
                        "duration": round(duration, 3),
                        "success": True
                    }
                    
                    all_findings.extend(findings)
                    logger.debug(f"   → {len(findings)} findings in {duration:.3f}s")
                    
                except Exception as e:
                    detector_results[detector_name] = {
                        "error": str(e),
                        "success": False
                    }
                    logger.warning(f"   ✗ {detector_name} failed: {e}")
            
            # Process and format findings
            processed_findings = self._process_findings(all_findings)
            
            # Create results package
            results = {
                "contract_address": message['contract_address'],
                "chain_id": message['chain_id'],
                "analysis_timestamp": datetime.utcnow().isoformat(),
                "findings": [f.to_dict() for f in processed_findings],
                "detector_results": detector_results,
                "summary": {
                    "total_findings": len(processed_findings),
                    "severity_counts": self._get_severity_counts(processed_findings),
                    "analysis_duration": sum(
                        r["duration"] for r in detector_results.values() 
                        if r.get("success", False)
                    )
                },
                "metadata": {
                    "engine_version": "2.0.0",
                    "detectors_used": len(self.detectors),
                    "processed_at": datetime.utcnow().isoformat()
                }
            }
            
            # Send results to findings queue
            self._publish_findings(results)
            
            # Send results to backend API if enabled
            if self.config.enable_api_submission:
                self._submit_to_backend_api(results)
            
            logger.info(
                f"📊 Analysis complete: {len(processed_findings)} findings "
                f"({results['summary']['analysis_duration']:.3f}s)"
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Contract processing failed: {e}")
            return False
    
    def _process_findings(self, findings: list) -> list:
        """Process and filter findings"""
        if not findings:
            return []
        
        # Remove duplicates (simple deduplication by title and location)
        seen = set()
        unique_findings = []
        
        for finding in findings:
            key = (finding.title, str(finding.location) if finding.location else "")
            if key not in seen:
                seen.add(key)
                unique_findings.append(finding)
        
        # Sort by risk score
        unique_findings.sort(key=lambda f: f.calculate_risk_score(), reverse=True)
        
        return unique_findings
    
    def _get_severity_counts(self, findings: list) -> Dict[str, int]:
        """Get breakdown of findings by severity"""
        counts = {}
        for finding in findings:
            severity = finding.severity.value
            counts[severity] = counts.get(severity, 0) + 1
        return counts
    
    def _publish_findings(self, results: Dict[str, Any]):
        """Publish findings to results queue"""
        try:
            message_body = json.dumps(results)
            
            if PIKA_AVAILABLE:
                properties = pika.BasicProperties(
                    delivery_mode=2,  # Persistent
                    timestamp=int(time.time()),
                    content_type='application/json'
                )
            else:
                properties = {
                    'delivery_mode': 2,
                    'timestamp': int(time.time()),
                    'content_type': 'application/json'
                }
            
            self.channel.basic_publish(
                exchange='',
                routing_key=self.config.findings_queue,
                body=message_body,
                properties=properties
            )
            
            logger.debug(f"📤 Published findings for {results['contract_address']}")
            
        except Exception as e:
            logger.error(f"Failed to publish findings: {e}")
    
    def _submit_to_backend_api(self, results: Dict[str, Any]):
        """Submit findings to backend API"""
        try:
            import requests
            
            # Prepare API payload
            api_payload = {
                "contract_address": results["contract_address"],
                "chain_id": results["chain_id"],
                "analysis_results": results["findings"],
                "analysis_metadata": results["metadata"],
                "summary": results["summary"]
            }
            
            # Submit to backend
            logger.debug(f"📤 Submitting findings to backend API...")
            
            response = requests.post(
                f"{self.config.backend_api_url}/api/v1/findings/submit",
                json=api_payload,
                headers={"Content-Type": "application/json"},
                timeout=self.config.api_timeout
            )
            
            if response.status_code == 200:
                logger.info(f"✅ Successfully submitted findings to backend API")
            else:
                logger.warning(f"⚠️  Backend API returned status {response.status_code}: {response.text}")
                
        except ImportError:
            logger.warning("requests library not available - install with: pip install requests")
        except Exception as e:
            logger.error(f"Failed to submit to backend API: {e}")
    
    def stop(self):
        """Stop consuming and close connections"""
        logger.info("Stopping message consumption...")
        self.is_running = False
        
        if self.channel:
            try:
                self.channel.stop_consuming()
            except:
                pass
        
        if self.connection and not self.connection.is_closed:
            self.connection.close()
        
        logger.info(f"📊 Session stats - Processed: {self.processed_count}, Errors: {self.error_count}")
        logger.info("✓ Consumer stopped")
    
    def health_check(self) -> Dict[str, Any]:
        """Get consumer health status"""
        return {
            "is_running": self.is_running,
            "connection_open": self.connection and not self.connection.is_closed,
            "detectors_loaded": len(self.detectors),
            "processed_count": self.processed_count,
            "error_count": self.error_count,
            "success_rate": (
                self.processed_count / (self.processed_count + self.error_count) * 100
                if (self.processed_count + self.error_count) > 0 else 0
            )
        }


def main():
    """Main entry point"""
    print("=" * 80)
    print("🚀 Project Sentinel - Analysis Engine Message Queue Consumer")
    print("=" * 80)
    
    # Create consumer
    config = QueueConfig()
    consumer = AnalysisEngineConsumer(config)
    
    try:
        # Start consuming
        logger.info("Starting Analysis Engine Consumer...")
        success = consumer.start_consuming()
        
        if success:
            logger.info("✓ Consumer completed successfully")
            return 0
        else:
            logger.error("✗ Consumer failed to start")
            return 1
            
    except Exception as e:
        logger.error(f"Consumer error: {e}")
        return 1
    finally:
        consumer.stop()


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)