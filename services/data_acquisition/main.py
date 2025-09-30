"""
Project Sentinel - Data Acquisition Service
Main entry point for blockchain monitoring and contract discovery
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

from config import settings, get_settings
from blockchain_monitor import BlockchainMonitor
from message_queue import get_publisher
from utils.logger import setup_logger, setup_loguru_logger
from utils.metrics import get_metrics, MetricType


# Setup logger
logger = setup_logger(__name__)
metrics = get_metrics()


class DataAcquisitionService:
    """
    Main service class for data acquisition
    Coordinates blockchain monitoring and message publishing
    """

    def __init__(self):
        self.monitor: Optional[BlockchainMonitor] = None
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
        metrics.register('data_acquisition.uptime', MetricType.GAUGE,
                        'Service uptime in seconds')
        metrics.register('data_acquisition.health', MetricType.GAUGE,
                        'Service health status (1=healthy, 0=unhealthy)')

        # Blockchain metrics
        metrics.register('blockchain.blocks.processed', MetricType.COUNTER,
                        'Total number of blocks processed')
        metrics.register('blockchain.blocks.lag', MetricType.GAUGE,
                        'Number of blocks behind chain head')
        metrics.register('blockchain.contracts.discovered', MetricType.COUNTER,
                        'Total number of contracts discovered')
        metrics.register('blockchain.contracts.queued', MetricType.COUNTER,
                        'Total number of contracts queued for analysis')

        # Queue metrics
        metrics.register('queue.publish.success', MetricType.COUNTER,
                        'Successful message publications')
        metrics.register('queue.publish.failure', MetricType.COUNTER,
                        'Failed message publications')
        metrics.register('queue.size', MetricType.GAUGE,
                        'Current queue size')

        # Performance metrics
        metrics.register('processing.block.duration', MetricType.HISTOGRAM,
                        'Block processing duration in seconds',
                        buckets=[0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0])
        metrics.register('processing.contract.duration', MetricType.HISTOGRAM,
                        'Contract extraction duration in seconds',
                        buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.0])

    async def start(self):
        """Start the data acquisition service"""
        logger.info("=" * 60)
        logger.info("Starting Project Sentinel Data Acquisition Service")
        logger.info(f"Environment: {settings.environment}")
        logger.info(f"Chain ID: {settings.chain_id}")
        logger.info(f"RPC URL: {settings.rpc_url[:30]}...")
        logger.info("=" * 60)

        self.is_running = True
        metrics.gauge('data_acquisition.health', 1)
        metrics.gauge('service.up', 1)
        metrics.gauge('service.start_time', datetime.utcnow().timestamp())

        try:
            # Initialize components
            await self._initialize_components()

            # Start monitoring based on configuration
            if settings.enable_historical_scanning and hasattr(self, 'historical_range'):
                await self._run_historical_scan()

            if settings.enable_real_time_monitoring:
                await self._run_realtime_monitoring()

        except Exception as e:
            logger.critical(f"Fatal error in service: {e}")
            logger.exception(e)
            metrics.gauge('data_acquisition.health', 0)
            raise
        finally:
            self.stop()

    async def _initialize_components(self):
        """Initialize service components"""
        logger.info("Initializing service components...")

        # Test message queue connection
        try:
            publisher = get_publisher()
            if not publisher.health_check():
                raise ConnectionError("Message queue health check failed")
            logger.info("✓ Message queue connection established")
        except Exception as e:
            logger.error(f"✗ Failed to connect to message queue: {e}")
            raise

        # Initialize blockchain monitor
        try:
            self.monitor = BlockchainMonitor()
            logger.info("✓ Blockchain monitor initialized")

            # Log current blockchain state
            web3 = self.monitor.web3
            chain_id = web3.eth.chain_id
            latest_block = web3.eth.block_number
            gas_price = web3.eth.gas_price

            logger.info(f"Connected to chain {chain_id}")
            logger.info(f"Latest block: {latest_block}")
            logger.info(f"Current gas price: {web3.from_wei(gas_price, 'gwei')} Gwei")

        except Exception as e:
            logger.error(f"✗ Failed to initialize blockchain monitor: {e}")
            raise

    async def _run_realtime_monitoring(self):
        """Run real-time blockchain monitoring"""
        logger.info("Starting real-time blockchain monitoring...")

        try:
            # Create monitoring task
            monitor_task = asyncio.create_task(self.monitor.monitor_realtime())

            # Create periodic status reporting task
            status_task = asyncio.create_task(self._periodic_status_report())

            # Wait for shutdown signal or task completion
            done, pending = await asyncio.wait(
                [monitor_task, status_task, self.shutdown_event.wait()],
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
            logger.error(f"Error in real-time monitoring: {e}")
            raise

    async def _run_historical_scan(self):
        """Run historical blockchain scan"""
        if not hasattr(self, 'historical_range'):
            logger.warning("No historical range specified, skipping historical scan")
            return

        start_block, end_block = self.historical_range
        logger.info(f"Starting historical scan from block {start_block} to {end_block}")

        try:
            await self.monitor.scan_historical(start_block, end_block)
            logger.info("Historical scan completed successfully")
        except Exception as e:
            logger.error(f"Error in historical scan: {e}")
            raise

    async def _periodic_status_report(self):
        """Generate periodic status reports"""
        while self.is_running:
            try:
                await asyncio.sleep(60)  # Report every minute

                if self.monitor:
                    # Get current statistics
                    stats = {
                        'blocks_processed': self.monitor.blocks_processed,
                        'contracts_found': self.monitor.contracts_found,
                        'consecutive_errors': self.monitor.consecutive_errors,
                        'last_processed_block': self.monitor.last_processed_block
                    }

                    # Get queue statistics
                    publisher = get_publisher()
                    queue_stats = publisher.get_statistics()

                    # Log status
                    logger.info("=" * 50)
                    logger.info("SERVICE STATUS REPORT")
                    logger.info(f"Blocks Processed: {stats['blocks_processed']}")
                    logger.info(f"Contracts Found: {stats['contracts_found']}")
                    logger.info(f"Last Block: {stats['last_processed_block']}")
                    logger.info(f"Messages Published: {queue_stats.get('messages_published', 0)}")
                    logger.info(f"Current Errors: {stats['consecutive_errors']}")
                    logger.info("=" * 50)

                    # Update metrics
                    metrics.gauge('blockchain.blocks.processed', stats['blocks_processed'])
                    metrics.gauge('blockchain.contracts.discovered', stats['contracts_found'])

                    # Calculate lag
                    try:
                        current_block = self.monitor.web3.eth.block_number
                        lag = current_block - stats['last_processed_block']
                        metrics.gauge('blockchain.blocks.lag', lag)
                    except:
                        pass

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in status reporting: {e}")

    def stop(self):
        """Stop the data acquisition service"""
        logger.info("Stopping Data Acquisition Service...")
        self.is_running = False

        if self.monitor:
            self.monitor.stop()

        # Close message queue connections
        try:
            publisher = get_publisher()
            publisher.close()
        except:
            pass

        metrics.gauge('data_acquisition.health', 0)
        metrics.gauge('service.up', 0)

        logger.info("Data Acquisition Service stopped")

    def health_check(self) -> bool:
        """Check service health"""
        try:
            # Check monitor
            if not self.monitor:
                return False

            # Check blockchain connection
            if not self.monitor.web3.is_connected():
                return False

            # Check message queue
            publisher = get_publisher()
            if not publisher.health_check():
                return False

            # Check error threshold
            if self.monitor.consecutive_errors >= settings.max_consecutive_errors:
                return False

            return True

        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False


def parse_arguments():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description='Project Sentinel - Data Acquisition Service',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )

    parser.add_argument(
        '--config',
        type=str,
        help='Path to configuration file',
        default=None
    )

    parser.add_argument(
        '--chain-id',
        type=int,
        help='Blockchain chain ID to monitor',
        default=None
    )

    parser.add_argument(
        '--rpc-url',
        type=str,
        help='RPC endpoint URL',
        default=None
    )

    parser.add_argument(
        '--start-block',
        type=str,
        help='Starting block number or "latest"',
        default=None
    )

    parser.add_argument(
        '--historical-scan',
        type=str,
        help='Historical scan range (format: start-end)',
        default=None
    )

    parser.add_argument(
        '--mode',
        choices=['realtime', 'historical', 'both'],
        help='Monitoring mode',
        default='realtime'
    )

    parser.add_argument(
        '--log-level',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
        help='Logging level',
        default=None
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Run without publishing to queue'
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
    if args.chain_id:
        settings.chain_id = args.chain_id

    if args.rpc_url:
        settings.rpc_url = args.rpc_url

    if args.start_block:
        settings.start_block = args.start_block

    if args.log_level:
        settings.log_level = args.log_level
        # Reconfigure logger
        import logging
        logging.getLogger().setLevel(args.log_level)

    if args.mode:
        settings.enable_real_time_monitoring = args.mode in ['realtime', 'both']
        settings.enable_historical_scanning = args.mode in ['historical', 'both']

    if args.dry_run:
        logger.warning("DRY RUN MODE - Messages will not be published to queue")
        settings.dry_run = True


async def main():
    """Main entry point"""
    # Parse arguments
    args = parse_arguments()
    apply_cli_overrides(args)

    # Create service instance
    service = DataAcquisitionService()

    # Handle historical scan range if provided
    if args.historical_scan:
        try:
            start, end = args.historical_scan.split('-')
            service.historical_range = (int(start), int(end))
        except ValueError:
            logger.error(f"Invalid historical scan range format: {args.historical_scan}")
            logger.error("Expected format: start-end (e.g., 18000000-18001000)")
            return 1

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
