"""
Analysis Engine - Core Orchestrator
Manages the complete vulnerability analysis pipeline for smart contracts
"""

import asyncio
import json
import time
import traceback
from typing import List, Dict, Any, Optional, Set, Tuple
from datetime import datetime
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, TimeoutError
import logging
import hashlib
from enum import Enum

import pika
import redis
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import requests

# Import configuration
from config import settings, AnalysisMode, SeverityLevel

# Import detectors
from detectors.base import (
    BaseDetector,
    VulnerabilityFinding,
    AnalysisContext,
    CompositeDetector,
    Severity,
    Confidence
)
from detectors.reentrancy import ReentrancyDetector
from detectors.integer_overflow import IntegerOverflowDetector
from detectors.unchecked_calls import UncheckedCallsDetector

# Import analysis tools
from tools.slither_wrapper import SlitherAnalyzer
from tools.mythril_wrapper import MythrilAnalyzer
from tools.pattern_matcher import PatternMatcher

# Import utilities
from utils.logger import setup_logger, log_execution_time, log_exceptions
from utils.metrics import MetricsCollector, timer
from utils.cache import CacheManager

logger = setup_logger(__name__)
metrics = MetricsCollector()


class AnalysisStatus(Enum):
    """Analysis job status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    SKIPPED = "skipped"


@dataclass
class AnalysisJob:
    """Represents an analysis job"""
    job_id: str
    contract_address: str
    chain_id: int
    bytecode: str
    priority: int = 0
    status: AnalysisStatus = AnalysisStatus.PENDING
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    findings: List[VulnerabilityFinding] = None
    errors: List[str] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.findings is None:
            self.findings = []
        if self.errors is None:
            self.errors = []
        if self.metadata is None:
            self.metadata = {}


class AnalysisEngine:
    """
    Main analysis engine that orchestrates vulnerability detection
    Manages detector lifecycle, job processing, and result aggregation
    """

    def __init__(self):
        self.name = "AnalysisEngine"
        self.version = "2.0.0"

        # Initialize components
        self.detectors = self._initialize_detectors()
        self.cache_manager = CacheManager(settings.redis_url)
        self.executor = ThreadPoolExecutor(max_workers=settings.max_analysis_workers)
        self.process_executor = ProcessPoolExecutor(max_workers=2)  # For CPU-intensive tasks

        # Queue management
        self.rabbitmq_connection = None
        self.rabbitmq_channel = None
        self._setup_message_queue()

        # State tracking
        self.active_jobs: Dict[str, AnalysisJob] = {}
        self.completed_jobs: List[AnalysisJob] = []
        self.is_running = False
        self.consecutive_errors = 0

        # Initialize metrics
        self._initialize_metrics()

    def _initialize_detectors(self) -> CompositeDetector:
        """Initialize all vulnerability detectors"""
        composite = CompositeDetector()

        # Core detectors
        if settings.detect_reentrancy:
            composite.add_detector(ReentrancyDetector())

        if settings.detect_integer_overflow:
            composite.add_detector(IntegerOverflowDetector())

        if settings.detect_unchecked_calls:
            composite.add_detector(UncheckedCallsDetector())

        # Tool-based detectors
        if settings.slither_enabled:
            composite.add_detector(SlitherAnalyzer())

        if settings.mythril_enabled:
            composite.add_detector(MythrilAnalyzer())

        if settings.pattern_matching_enabled:
            composite.add_detector(PatternMatcher())

        logger.info(f"Initialized {len(composite.detectors)} detectors")
        return composite

    def _initialize_metrics(self):
        """Initialize metrics for monitoring"""
        metrics.register('analysis.jobs.total', 'counter', 'Total analysis jobs processed')
        metrics.register('analysis.jobs.successful', 'counter', 'Successful analysis jobs')
        metrics.register('analysis.jobs.failed', 'counter', 'Failed analysis jobs')
        metrics.register('analysis.findings.total', 'counter', 'Total vulnerabilities found')
        metrics.register('analysis.duration', 'histogram', 'Analysis duration in seconds')
        metrics.register('analysis.queue.size', 'gauge', 'Current queue size')
        metrics.register('analysis.active.jobs', 'gauge', 'Currently active analysis jobs')

    def _setup_message_queue(self):
        """Setup RabbitMQ connection and channel"""
        try:
            self.rabbitmq_connection = pika.BlockingConnection(
                pika.URLParameters(settings.rabbitmq_url)
            )
            self.rabbitmq_channel = self.rabbitmq_connection.channel()

            # Declare queues
            self.rabbitmq_channel.queue_declare(
                queue=settings.contract_queue,
                durable=True
            )
            self.rabbitmq_channel.queue_declare(
                queue=settings.priority_queue,
                durable=True,
                arguments={'x-max-priority': 10}
            )
            self.rabbitmq_channel.queue_declare(
                queue=settings.findings_queue,
                durable=True
            )

            # Set QoS
            self.rabbitmq_channel.basic_qos(prefetch_count=settings.queue_prefetch_count)

            logger.info("Message queue connection established")

        except Exception as e:
            logger.error(f"Failed to setup message queue: {e}")
            raise

    async def start(self):
        """Start the analysis engine"""
        logger.info("="*60)
        logger.info("Starting Project Sentinel Analysis Engine")
        logger.info(f"Version: {self.version}")
        logger.info(f"Analysis Mode: {settings.analysis_mode}")
        logger.info(f"Workers: {settings.max_analysis_workers}")
        logger.info("="*60)

        self.is_running = True
        metrics.gauge('analysis.engine.running', 1)

        try:
            # Start consuming messages
            await self._consume_messages()

        except KeyboardInterrupt:
            logger.info("Received shutdown signal")
        except Exception as e:
            logger.critical(f"Fatal error in analysis engine: {e}")
            logger.debug(traceback.format_exc())
        finally:
            self.stop()

    async def _consume_messages(self):
        """Consume messages from the queue"""
        def callback(ch, method, properties, body):
            """Callback for message consumption"""
            try:
                # Parse message
                message = json.loads(body)

                # Create analysis job
                job = self._create_job_from_message(message)

                # Process job asynchronously
                future = self.executor.submit(self._process_job, job)

                # Wait for completion with timeout
                try:
                    future.result(timeout=settings.analysis_timeout)
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                    self.consecutive_errors = 0

                except TimeoutError:
                    logger.error(f"Analysis timeout for job {job.job_id}")
                    job.status = AnalysisStatus.TIMEOUT
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
                    self._send_to_dead_letter(message, "timeout")

                except Exception as e:
                    logger.error(f"Analysis failed for job {job.job_id}: {e}")
                    job.status = AnalysisStatus.FAILED
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
                    self.consecutive_errors += 1

                    if self.consecutive_errors >= settings.max_consecutive_errors:
                        logger.critical("Max consecutive errors reached, stopping engine")
                        self.stop()

            except Exception as e:
                logger.error(f"Error processing message: {e}")
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

        # Setup consumers for both queues
        self.rabbitmq_channel.basic_consume(
            queue=settings.priority_queue,
            on_message_callback=callback
        )
        self.rabbitmq_channel.basic_consume(
            queue=settings.contract_queue,
            on_message_callback=callback
        )

        logger.info("Started consuming from queues")

        try:
            self.rabbitmq_channel.start_consuming()
        except Exception as e:
            logger.error(f"Queue consumption error: {e}")
            raise

    def _create_job_from_message(self, message: Dict[str, Any]) -> AnalysisJob:
        """Create an analysis job from a queue message"""
        job_id = hashlib.sha256(
            f"{message['contract_address']}:{message['block_number']}".encode()
        ).hexdigest()[:16]

        return AnalysisJob(
            job_id=job_id,
            contract_address=message['contract_address'],
            chain_id=message['chain_id'],
            bytecode=message['bytecode'],
            priority=message.get('priority', 0),
            metadata=message.get('metadata', {})
        )

    @log_execution_time(logger)
    @log_exceptions(logger)
    def _process_job(self, job: AnalysisJob) -> AnalysisJob:
        """Process a single analysis job"""
        logger.info(f"Processing job {job.job_id} for contract {job.contract_address}")

        job.status = AnalysisStatus.RUNNING
        job.started_at = datetime.utcnow()
        self.active_jobs[job.job_id] = job

        metrics.increment('analysis.jobs.total')
        metrics.gauge('analysis.active.jobs', len(self.active_jobs))

        try:
            # Check cache first
            cached_result = self._check_cache(job)
            if cached_result:
                logger.info(f"Using cached results for {job.contract_address}")
                job.findings = cached_result
                job.status = AnalysisStatus.COMPLETED
                return job

            # Check if contract should be analyzed
            if not self._should_analyze(job):
                logger.info(f"Skipping analysis for {job.contract_address}")
                job.status = AnalysisStatus.SKIPPED
                return job

            # Create analysis context
            context = AnalysisContext(
                contract_address=job.contract_address,
                chain_id=job.chain_id,
                bytecode=job.bytecode,
                metadata=job.metadata
            )

            # Run analysis based on mode
            with metrics.timer('analysis.duration'):
                if settings.analysis_mode == AnalysisMode.FAST:
                    findings = self._run_fast_analysis(context)
                elif settings.analysis_mode == AnalysisMode.DEEP:
                    findings = self._run_deep_analysis(context)
                else:  # BALANCED
                    findings = self._run_balanced_analysis(context)

            # Process and aggregate findings
            job.findings = self._process_findings(findings)

            # Store results
            self._store_results(job)

            # Cache results
            self._cache_results(job)

            job.status = AnalysisStatus.COMPLETED
            job.completed_at = datetime.utcnow()

            metrics.increment('analysis.jobs.successful')
            metrics.increment('analysis.findings.total', len(job.findings))

            logger.info(
                f"Completed job {job.job_id}: {len(job.findings)} findings "
                f"in {(job.completed_at - job.started_at).total_seconds():.2f}s"
            )

        except Exception as e:
            logger.error(f"Error processing job {job.job_id}: {e}")
            logger.debug(traceback.format_exc())
            job.status = AnalysisStatus.FAILED
            job.errors.append(str(e))
            metrics.increment('analysis.jobs.failed')

        finally:
            # Cleanup
            if job.job_id in self.active_jobs:
                del self.active_jobs[job.job_id]
            metrics.gauge('analysis.active.jobs', len(self.active_jobs))

        return job

    def _should_analyze(self, job: AnalysisJob) -> bool:
        """Check if contract should be analyzed"""
        bytecode_size = len(job.bytecode) // 2  # Hex to bytes

        # Apply size filters
        if not settings.should_analyze_contract(bytecode_size):
            return False

        # Check if already analyzed recently
        if self.cache_manager.exists(f"analyzed:{job.contract_address}"):
            return False

        return True

    def _run_fast_analysis(self, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Run fast static analysis only"""
        findings = []

        # Run only static detectors
        for detector in self.detectors.detectors:
            if detector.detector_type.value == 'static' and detector.enabled:
                try:
                    detector_findings = detector.analyze(context)
                    findings.extend(detector_findings)
                except Exception as e:
                    logger.error(f"Detector {detector.name} failed: {e}")

        return findings

    def _run_deep_analysis(self, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Run comprehensive analysis with all detectors"""
        findings = []

        # Run all detectors
        for detector in self.detectors.detectors:
            if detector.enabled:
                try:
                    detector_findings = detector.analyze(context)
                    findings.extend(detector_findings)
                except Exception as e:
                    logger.error(f"Detector {detector.name} failed: {e}")

        return findings

    def _run_balanced_analysis(self, context: AnalysisContext) -> List[VulnerabilityFinding]:
        """Run balanced analysis - SAST first, then selective DAST"""
        findings = []

        # First pass: Static analysis
        static_findings = []
        for detector in self.detectors.detectors:
            if detector.detector_type.value == 'static' and detector.enabled:
                try:
                    detector_findings = detector.analyze(context)
                    static_findings.extend(detector_findings)
                    findings.extend(detector_findings)
                except Exception as e:
                    logger.error(f"Static detector {detector.name} failed: {e}")

        # Determine if deep analysis needed
        high_risk = any(f.severity in [Severity.HIGH, Severity.CRITICAL] for f in static_findings)

        # Second pass: Dynamic analysis if high risk
        if high_risk:
            for detector in self.detectors.detectors:
                if detector.detector_type.value == 'dynamic' and detector.enabled:
                    try:
                        detector_findings = detector.analyze(context)
                        findings.extend(detector_findings)
                    except Exception as e:
                        logger.error(f"Dynamic detector {detector.name} failed: {e}")

        return findings

    def _process_findings(self, findings: List[VulnerabilityFinding]) -> List[VulnerabilityFinding]:
        """Process and aggregate findings"""
        # Remove duplicates
        if settings.deduplicate_findings:
            findings = self._deduplicate_findings(findings)

        # Filter by severity
        findings = [
            f for f in findings
            if f.severity.value >= settings.min_severity_to_report.value
        ]

        # Group similar findings
        if settings.group_similar_findings:
            findings = self._group_similar_findings(findings)

        # Limit number of findings
        if len(findings) > settings.max_findings_per_contract:
            # Sort by risk score and take top findings
            findings.sort(key=lambda f: f.calculate_risk_score(), reverse=True)
            findings = findings[:settings.max_findings_per_contract]

        return findings

    def _deduplicate_findings(self, findings: List[VulnerabilityFinding]) -> List[VulnerabilityFinding]:
        """Remove duplicate findings"""
        seen = set()
        unique_findings = []

        for finding in findings:
            # Create unique key for finding
            key = (
                finding.vulnerability_type,
                finding.location.function if finding.location else None,
                finding.location.instruction_offset if finding.location else None
            )

            if key not in seen:
                seen.add(key)
                unique_findings.append(finding)
            else:
                # Keep the finding with higher confidence
                for uf in unique_findings:
                    if (uf.vulnerability_type == finding.vulnerability_type and
                        uf.confidence.value < finding.confidence.value):
                        unique_findings.remove(uf)
                        unique_findings.append(finding)
                        break

        return unique_findings

    def _group_similar_findings(self, findings: List[VulnerabilityFinding]) -> List[VulnerabilityFinding]:
        """Group similar findings together"""
        # Simple grouping by vulnerability type
        # More sophisticated grouping could be implemented
        return findings

    def _store_results(self, job: AnalysisJob):
        """Store analysis results"""
        try:
            # Prepare findings for storage
            findings_data = {
                'job_id': job.job_id,
                'contract_address': job.contract_address,
                'chain_id': job.chain_id,
                'findings': [f.to_dict() for f in job.findings],
                'analysis_metadata': {
                    'engine_version': self.version,
                    'analysis_mode': settings.analysis_mode.value,
                    'started_at': job.started_at.isoformat() if job.started_at else None,
                    'completed_at': job.completed_at.isoformat() if job.completed_at else None,
                    'duration': (job.completed_at - job.started_at).total_seconds() if job.completed_at and job.started_at else None
                }
            }

            # Send to findings queue
            self.rabbitmq_channel.basic_publish(
                exchange='',
                routing_key=settings.findings_queue,
                body=json.dumps(findings_data),
                properties=pika.BasicProperties(
                    delivery_mode=2  # Persistent
                )
            )

            # Send to backend API
            self._send_to_backend(findings_data)

        except Exception as e:
            logger.error(f"Failed to store results: {e}")

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    def _send_to_backend(self, findings_data: Dict[str, Any]):
        """Send findings to backend API"""
        try:
            response = requests.post(
                f"{settings.backend_api_url}/api/v1/findings",
                json=findings_data,
                timeout=settings.api_timeout
            )
            response.raise_for_status()
            logger.debug(f"Sent findings to backend for {findings_data['contract_address']}")

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send findings to backend: {e}")
            raise

    def _check_cache(self, job: AnalysisJob) -> Optional[List[VulnerabilityFinding]]:
        """Check if analysis results are cached"""
        if not settings.enable_result_caching:
            return None

        cache_key = f"findings:{job.chain_id}:{job.contract_address}"
        cached_data = self.cache_manager.get(cache_key)

        if cached_data:
            try:
                findings_data = json.loads(cached_data)
                # Reconstruct findings from cached data
                # This would need proper deserialization
                return []  # Placeholder
            except Exception as e:
                logger.warning(f"Failed to deserialize cached findings: {e}")

        return None

    def _cache_results(self, job: AnalysisJob):
        """Cache analysis results"""
        if not settings.enable_result_caching:
            return

        cache_key = f"findings:{job.chain_id}:{job.contract_address}"
        findings_data = json.dumps([f.to_dict() for f in job.findings])

        self.cache_manager.set(
            cache_key,
            findings_data,
            ttl=settings.cache_ttl_analysis
        )

        # Mark as analyzed
        self.cache_manager.set(
            f"analyzed:{job.contract_address}",
            "1",
            ttl=settings.cache_ttl_analysis
        )

    def _send_to_dead_letter(self, message: Dict[str, Any], reason: str):
        """Send failed message to dead letter queue"""
        try:
            dead_letter_message = {
                'original_message': message,
                'reason': reason,
                'timestamp': datetime.utcnow().isoformat(),
                'engine_version': self.version
            }

            self.rabbitmq_channel.basic_publish(
                exchange='',
                routing_key=settings.dead_letter_queue,
                body=json.dumps(dead_letter_message),
                properties=pika.BasicProperties(delivery_mode=2)
            )

        except Exception as e:
            logger.error(f"Failed to send to dead letter queue: {e}")

    def stop(self):
        """Stop the analysis engine"""
        logger.info("Stopping analysis engine...")
        self.is_running = False

        # Stop consuming
        if self.rabbitmq_channel:
            try:
                self.rabbitmq_channel.stop_consuming()
            except:
                pass

        # Close connections
        if self.rabbitmq_connection and not self.rabbitmq_connection.is_closed:
            self.rabbitmq_connection.close()

        # Shutdown executors
        self.executor.shutdown(wait=True)
        self.process_executor.shutdown(wait=True)

        # Close cache
        self.cache_manager.close()

        metrics.gauge('analysis.engine.running', 0)
        logger.info("Analysis engine stopped")

    def health_check(self) -> bool:
        """Check engine health"""
        try:
            # Check RabbitMQ connection
            if not self.rabbitmq_connection or self.rabbitmq_connection.is_closed:
                return False

            # Check Redis connection
            if not self.cache_manager.ping():
                return False

            # Check error threshold
            if self.consecutive_errors >= settings.max_consecutive_errors:
                return False

            return True

        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False
