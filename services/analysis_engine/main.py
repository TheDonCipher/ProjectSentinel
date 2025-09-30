"""
Project Sentinel - Analysis Engine Service
Main entry point for smart contract vulnerability analysis
"""

import os
import sys
import signal
import asyncio
import argparse
from typing import Optional
from pathlib import Path
import json
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import settings, get_settings, AnalysisMode
from analysis_engine import AnalysisEngine, AnalysisStatus
from utils.logger import setup_logger, setup_loguru_logger
from utils.metrics import get_metrics, MetricType

# Setup logger
logger = setup_logger(__name__)
metrics = get_metrics()


class AnalysisEngineService:
    """
    Main service class for vulnerability analysis
    Coordinates analysis engine and manages service lifecycle
    """

    def __init__(self):
        self.engine: Optional[AnalysisEngine] = None
        self.is_running = False
        self.shutdown_event = asyncio.Event()
        self._setup_signal_handlers()
        self._initialize_metrics()

    def _setup_signal_handlers(self):
        """Setup graceful shutdown signal handlers"""
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}, initiating graceful shutdown...")
            self.shutdown_event.set()
            self.stop()

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

    def _initialize_metrics(self):
        """Initialize service-specific metrics"""
        # Service metrics
        metrics.register('analysis_engine.uptime', MetricType.GAUGE,
                        'Service uptime in seconds')
        metrics.register('analysis_engine.health', MetricType.GAUGE,
                        'Service health status (1=healthy, 0=unhealthy)')

        # Analysis metrics
        metrics.register('analysis.contracts.processed', MetricType.COUNTER,
                        'Total number of contracts analyzed')
        metrics.register('analysis.vulnerabilities.detected', MetricType.COUNTER,
                        'Total number of vulnerabilities detected')
        metrics.register('analysis.severity.critical', MetricType.COUNTER,
                        'Critical severity vulnerabilities found')
        metrics.register('analysis.severity.high', MetricType.COUNTER,
                        'High severity vulnerabilities found')
        metrics.register('analysis.severity.medium', MetricType.COUNTER,
                        'Medium severity vulnerabilities found')
        metrics.register('analysis.severity.low', MetricType.COUNTER,
                        'Low severity vulnerabilities found')

        # Performance metrics
        metrics.register('analysis.time.total', MetricType.HISTOGRAM,
                        'Total analysis time per contract',
                        buckets=[1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0])
        metrics.register('analysis.time.sast', MetricType.HISTOGRAM,
                        'Static analysis time',
                        buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 30.0])
        metrics.register('analysis.time.dast', MetricType.HISTOGRAM,
                        'Dynamic analysis time',
                        buckets=[5.0, 10.0, 30.0, 60.0, 120.0, 300.0])

        # Queue metrics
        metrics.register('analysis.queue.size', MetricType.GAUGE,
                        'Current analysis queue size')
        metrics.register('analysis.queue.processed', MetricType.COUNTER,
                        'Messages processed from queue')
        metrics.register('analysis.queue.failed', MetricType.COUNTER,
                        'Failed queue messages')

        # Tool metrics
        metrics.register('tools.slither.executions', MetricType.COUNTER,
                        'Slither tool executions')
        metrics.register('tools.mythril.executions', MetricType.COUNTER,
                        'Mythril tool executions')
        metrics.register('tools.pattern.executions', MetricType.COUNTER,
                        'Pattern matcher executions')

    async def start(self):
        """Start the analysis engine service"""
        logger.info("=" * 60)
        logger.info("Starting Project Sentinel Analysis Engine Service")
        logger.info(f"Environment: {settings.environment}")
        logger.info(f"Analysis Mode: {settings.analysis_mode}")
        logger.info(f"Workers: {settings.max_analysis_workers}")
        logger.info(f"Timeout: {settings.analysis_timeout}s")
        logger.info("=" * 60)

        self.is_running = True
        metrics.gauge('analysis_engine.health', 1)
        metrics.gauge('service.up', 1)
        metrics.gauge('service.start_time', datetime.utcnow().timestamp())

        try:
            # Initialize components
            await self._initialize_components()

            # Start the analysis engine
            await self._run_analysis_engine()

        except Exception as e:
            logger.critical(f"Fatal error in service: {e}")
            logger.exception(e)
            metrics.gauge('analysis_engine.health', 0)
            raise
        finally:
            self.stop()

    async def _initialize_components(self):
        """Initialize service components"""
        logger.info("Initializing service components...")

        try:
            # Initialize analysis engine
            self.engine = AnalysisEngine()
            logger.info("✓ Analysis engine initialized")

            # Log detector configuration
            detector_count = len(self.engine.detectors.detectors)
            enabled_detectors = [d.name for d in self.engine.detectors.detectors if d.enabled]
            logger.info(f"✓ Loaded {detector_count} detectors")
            logger.info(f"  Enabled detectors: {', '.join(enabled_detectors)}")

            # Test connections
            if not self._test_connections():
                raise ConnectionError("Failed to establish required connections")

        except Exception as e:
            logger.error(f"✗ Failed to initialize components: {e}")
            raise

    def _test_connections(self) -> bool:
        """Test all required connections"""
        logger.info("Testing connections...")

        # Test RabbitMQ
        try:
            if self.engine.rabbitmq_connection and not self.engine.rabbitmq_connection.is_closed:
                logger.info("✓ RabbitMQ connection established")
            else:
                logger.error("✗ RabbitMQ connection failed")
                return False
        except Exception as e:
            logger.error(f"✗ RabbitMQ connection test failed: {e}")
            return False

        # Test Redis
        try:
            if self.engine.cache_manager.ping():
                logger.info("✓ Redis connection established")
            else:
                logger.error("✗ Redis connection failed")
                return False
        except Exception as e:
            logger.error(f"✗ Redis connection test failed: {e}")
            return False

        # Test Backend API (optional)
        try:
            import requests
            response = requests.get(
                f"{settings.backend_api_url}/health",
                timeout=5
            )
            if response.status_code == 200:
                logger.info("✓ Backend API connection established")
            else:
                logger.warning(f"⚠ Backend API returned status {response.status_code}")
        except Exception as e:
            logger.warning(f"⚠ Backend API connection failed (non-critical): {e}")

        return True

    async def _run_analysis_engine(self):
        """Run the analysis engine"""
        logger.info("Starting analysis engine...")

        try:
            # Create engine task
            engine_task = asyncio.create_task(self.engine.start())

            # Create periodic status reporting task
            status_task = asyncio.create_task(self._periodic_status_report())

            # Create health check task
            health_task = asyncio.create_task(self._periodic_health_check())

            # Wait for shutdown signal or task completion
            done, pending = await asyncio.wait(
                [engine_task, status_task, health_task, self.shutdown_event.wait()],
                return_when=asyncio.FIRST_COMPLETED
            )

            # Cancel pending tasks
            for task in pending:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

        except Exception as e:
            logger.error(f"Error running analysis engine: {e}")
            raise

    async def _periodic_status_report(self):
        """Generate periodic status reports"""
        while self.is_running:
            try:
                await asyncio.sleep(60)  # Report every minute

                if self.engine:
                    # Get current statistics
                    active_jobs = len(self.engine.active_jobs)
                    completed_jobs = len(self.engine.completed_jobs)

                    # Calculate statistics
                    total_findings = sum(len(job.findings) for job in self.engine.completed_jobs)

                    # Log status
                    logger.info("=" * 50)
                    logger.info("SERVICE STATUS REPORT")
                    logger.info(f"Active Jobs: {active_jobs}")
                    logger.info(f"Completed Jobs: {completed_jobs}")
                    logger.info(f"Total Findings: {total_findings}")
                    logger.info(f"Consecutive Errors: {self.engine.consecutive_errors}")

                    # Severity breakdown
                    severity_counts = self._calculate_severity_breakdown()
                    logger.info(f"Severity Breakdown:")
                    for severity, count in severity_counts.items():
                        logger.info(f"  {severity}: {count}")
                    logger.info("=" * 50)

                    # Update metrics
                    metrics.gauge('analysis.contracts.processed', completed_jobs)
                    metrics.gauge('analysis.vulnerabilities.detected', total_findings)
                    metrics.gauge('analysis.queue.size', active_jobs)

                    # Update severity metrics
                    for severity, count in severity_counts.items():
                        metrics.gauge(f'analysis.severity.{severity.lower()}', count)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in status reporting: {e}")

    async def _periodic_health_check(self):
        """Perform periodic health checks"""
        while self.is_running:
            try:
                await asyncio.sleep(30)  # Check every 30 seconds

                if self.engine:
                    is_healthy = self.engine.health_check()
                    metrics.gauge('analysis_engine.health', 1 if is_healthy else 0)

                    if not is_healthy:
                        logger.warning("Health check failed - attempting recovery...")
                        # Attempt to recover connections
                        self._attempt_recovery()

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in health check: {e}")

    def _calculate_severity_breakdown(self) -> dict:
        """Calculate breakdown of findings by severity"""
        severity_counts = {
            'critical': 0,
            'high': 0,
            'medium': 0,
            'low': 0,
            'info': 0
        }

        if self.engine:
            for job in self.engine.completed_jobs:
                for finding in job.findings:
                    severity = finding.severity.value
                    if severity in severity_counts:
                        severity_counts[severity] += 1

        return severity_counts

    def _attempt_recovery(self):
        """Attempt to recover from failures"""
        try:
            # Try to reconnect to RabbitMQ
            if self.engine.rabbitmq_connection.is_closed:
                logger.info("Attempting to reconnect to RabbitMQ...")
                self.engine._setup_message_queue()

            # Try to reconnect to Redis
            if not self.engine.cache_manager.ping():
                logger.info("Attempting to reconnect to Redis...")
                from utils.cache import CacheManager
                self.engine.cache_manager = CacheManager(settings.redis_url)

            # Reset error counter if recovery successful
            if self.engine.health_check():
                self.engine.consecutive_errors = 0
                logger.info("Recovery successful")

        except Exception as e:
            logger.error(f"Recovery failed: {e}")

    def stop(self):
        """Stop the analysis engine service"""
        logger.info("Stopping Analysis Engine Service...")
        self.is_running = False

        if self.engine:
            self.engine.stop()

        metrics.gauge('analysis_engine.health', 0)
        metrics.gauge('service.up', 0)

        logger.info("Analysis Engine Service stopped")

    def health_check(self) -> bool:
        """Check service health"""
        try:
            if not self.engine:
                return False

            return self.engine.health_check()

        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False


def parse_arguments():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description='Project Sentinel - Analysis Engine Service',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )

    parser.add_argument(
        '--config',
        type=str,
        help='Path to configuration file',
        default=None
    )

    parser.add_argument(
        '--mode',
        choices=['fast', 'balanced', 'deep', 'custom'],
        help='Analysis mode',
        default=None
    )

    parser.add_argument(
        '--workers',
        type=int,
        help='Number of analysis workers',
        default=None
    )

    parser.add_argument(
        '--timeout',
        type=int,
        help='Analysis timeout in seconds',
        default=None
    )

    parser.add_argument(
        '--log-level',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
        help='Logging level',
        default=None
    )

    parser.add_argument(
        '--disable-slither',
        action='store_true',
        help='Disable Slither static analysis'
    )

    parser.add_argument(
        '--disable-mythril',
        action='store_true',
        help='Disable Mythril dynamic analysis'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Run without storing results'
    )

    return parser.parse_args()


def apply_cli_overrides(args):
    """Apply command-line argument overrides to settings"""
    if args.config:
        # Load configuration from file
        config_path = Path(args.config)
        if config_path.exists():
            with open(config_path) as f:
                config = json.load(f)
                for key, value in config.items():
                    if hasattr(settings, key):
                        setattr(settings, key, value)

    # Apply individual overrides
    if args.mode:
        settings.analysis_mode = AnalysisMode(args.mode)

    if args.workers:
        settings.max_analysis_workers = args.workers

    if args.timeout:
        settings.analysis_timeout = args.timeout

    if args.log_level:
        settings.log_level = args.log_level
        # Reconfigure logger
        import logging
        logging.getLogger().setLevel(args.log_level)

    if args.disable_slither:
        settings.slither_enabled = False
        logger.info("Slither analysis disabled")

    if args.disable_mythril:
        settings.mythril_enabled = False
        logger.info("Mythril analysis disabled")

    if args.dry_run:
        logger.warning("DRY RUN MODE - Results will not be stored")
        settings.dry_run = True


async def main():
    """Main entry point"""
    # Parse arguments
    args = parse_arguments()
    apply_cli_overrides(args)

    # Create service instance
    service = AnalysisEngineService()

    try:
        # Start service
        await service.start()
        return 0

    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
        return 0

    except Exception as e:
        logger.critical(f"Service failed: {e}")
        logger.exception(e)
        return 1

    finally:
        service.stop()


if __name__ == "__main__":
    # Run the service
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
