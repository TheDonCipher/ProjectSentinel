"""
Blockchain Monitor Module
Monitors blockchain for new smart contract deployments and extracts bytecode
"""

import asyncio
import json
import time
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime
from dataclasses import dataclass, asdict
import logging
from concurrent.futures import ThreadPoolExecutor
from functools import wraps
import traceback

from web3 import Web3, HTTPProvider, WebsocketProvider
from web3.types import BlockData, TxData, TxReceipt
from web3.exceptions import BlockNotFound, TransactionNotFound
from eth_utils import to_checksum_address, is_address
from hexbytes import HexBytes
import aiohttp
import redis
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from config import settings
from message_queue import MessageQueuePublisher
from utils.logger import setup_logger
from utils.metrics import MetricsCollector


logger = setup_logger(__name__)
metrics = MetricsCollector()


@dataclass
class ContractCreationEvent:
    """Data class for contract creation events"""
    chain_id: int
    contract_address: str
    creator_address: str
    bytecode: str
    transaction_hash: str
    block_number: int
    block_timestamp: int
    gas_used: int
    gas_price: int
    value: int
    creation_code_size: int
    runtime_code_size: int
    metadata: Dict[str, Any]


class BlockchainConnectionManager:
    """Manages connections to blockchain nodes with failover support"""

    def __init__(self):
        self.primary_url = settings.rpc_url
        self.fallback_urls = settings.get_fallback_rpc_urls()
        self.current_provider_index = 0
        self.providers = self._initialize_providers()
        self.web3 = self._connect()
        self.connection_failures = 0
        self.max_failures = 5

    def _initialize_providers(self) -> List[str]:
        """Initialize list of RPC providers"""
        providers = [self.primary_url]
        providers.extend(self.fallback_urls)
        return providers

    def _connect(self) -> Web3:
        """Establish connection to blockchain node"""
        for attempt in range(len(self.providers)):
            provider_url = self.providers[self.current_provider_index]

            try:
                if provider_url.startswith(('ws://', 'wss://')):
                    provider = WebsocketProvider(
                        provider_url,
                        websocket_timeout=settings.rpc_timeout,
                        websocket_kwargs={'max_size': 2**20}  # 1MB max message size
                    )
                else:
                    provider = HTTPProvider(
                        provider_url,
                        request_kwargs={
                            'timeout': settings.rpc_timeout,
                            'headers': {
                                'Content-Type': 'application/json',
                                'User-Agent': 'ProjectSentinel/1.0'
                            }
                        }
                    )

                web3 = Web3(provider)

                if web3.is_connected():
                    chain_id = web3.eth.chain_id
                    latest_block = web3.eth.block_number
                    logger.info(
                        f"Connected to blockchain: Chain ID={chain_id}, "
                        f"Latest Block={latest_block}, Provider={provider_url}"
                    )
                    self.connection_failures = 0
                    metrics.increment("blockchain.connection.success")
                    return web3

            except Exception as e:
                logger.warning(f"Failed to connect to {provider_url}: {str(e)}")
                metrics.increment("blockchain.connection.failure")
                self.current_provider_index = (self.current_provider_index + 1) % len(self.providers)

        raise ConnectionError("Failed to connect to any blockchain provider")

    def get_connection(self) -> Web3:
        """Get active Web3 connection with automatic reconnection"""
        if not self.web3.is_connected():
            logger.warning("Connection lost, attempting to reconnect...")
            self.connection_failures += 1

            if self.connection_failures >= self.max_failures:
                logger.error("Maximum connection failures reached")
                raise ConnectionError("Unable to maintain blockchain connection")

            self.web3 = self._connect()

        return self.web3

    def rotate_provider(self):
        """Rotate to next available provider"""
        self.current_provider_index = (self.current_provider_index + 1) % len(self.providers)
        self.web3 = self._connect()


class BlockchainMonitor:
    """
    Main blockchain monitoring service
    Scans blocks for contract creation transactions and extracts bytecode
    """

    def __init__(self):
        self.connection_manager = BlockchainConnectionManager()
        self.web3 = self.connection_manager.get_connection()
        self.redis_client = self._init_redis()
        self.message_publisher = MessageQueuePublisher()
        self.executor = ThreadPoolExecutor(max_workers=settings.max_workers)

        # Monitoring state
        self.last_processed_block = self._get_last_processed_block()
        self.consecutive_errors = 0
        self.is_running = False

        # Statistics
        self.contracts_found = 0
        self.blocks_processed = 0
        self.start_time = None

    def _init_redis(self) -> redis.Redis:
        """Initialize Redis client for caching and state management"""
        try:
            client = redis.from_url(
                settings.redis_connection_url,
                decode_responses=True,
                socket_keepalive=True,
                socket_keepalive_options={
                    1: 1,  # TCP_KEEPIDLE
                    2: 1,  # TCP_KEEPINTVL
                    3: 5,  # TCP_KEEPCNT
                }
            )
            client.ping()
            logger.info("Connected to Redis for state management")
            return client
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}. Using in-memory state.")
            return None

    def _get_last_processed_block(self) -> int:
        """Get the last processed block from Redis or configuration"""
        if self.redis_client:
            try:
                cached_block = self.redis_client.get(f"last_processed_block:{settings.chain_id}")
                if cached_block:
                    return int(cached_block)
            except Exception as e:
                logger.warning(f"Failed to get last block from Redis: {e}")

        # Parse start block from configuration
        if settings.start_block.lower() == "latest":
            return self.web3.eth.block_number
        else:
            return int(settings.start_block)

    def _save_last_processed_block(self, block_number: int):
        """Save the last processed block to Redis"""
        if self.redis_client:
            try:
                self.redis_client.setex(
                    f"last_processed_block:{settings.chain_id}",
                    86400,  # 24 hours TTL
                    block_number
                )
            except Exception as e:
                logger.warning(f"Failed to save last block to Redis: {e}")

    @retry(
        stop=stop_after_attempt(settings.rpc_retry_attempts),
        wait=wait_exponential(multiplier=1, min=2, max=settings.rpc_retry_delay),
        retry=retry_if_exception_type((BlockNotFound, TransactionNotFound, ConnectionError))
    )
    def _get_block_with_retry(self, block_number: int) -> BlockData:
        """Get block data with retry logic"""
        try:
            self.web3 = self.connection_manager.get_connection()
            block = self.web3.eth.get_block(block_number, full_transactions=True)
            metrics.increment("blockchain.rpc.get_block.success")
            return block
        except Exception as e:
            metrics.increment("blockchain.rpc.get_block.error")
            logger.error(f"Error fetching block {block_number}: {e}")
            raise

    @retry(
        stop=stop_after_attempt(settings.rpc_retry_attempts),
        wait=wait_exponential(multiplier=1, min=2, max=settings.rpc_retry_delay),
        retry=retry_if_exception_type((TransactionNotFound, ConnectionError))
    )
    def _get_transaction_receipt_with_retry(self, tx_hash: str) -> TxReceipt:
        """Get transaction receipt with retry logic"""
        try:
            self.web3 = self.connection_manager.get_connection()
            receipt = self.web3.eth.get_transaction_receipt(tx_hash)
            metrics.increment("blockchain.rpc.get_receipt.success")
            return receipt
        except Exception as e:
            metrics.increment("blockchain.rpc.get_receipt.error")
            logger.error(f"Error fetching receipt for {tx_hash}: {e}")
            raise

    @retry(
        stop=stop_after_attempt(settings.rpc_retry_attempts),
        wait=wait_exponential(multiplier=1, min=2, max=settings.rpc_retry_delay),
        retry=retry_if_exception_type(ConnectionError)
    )
    def _get_code_with_retry(self, address: str) -> HexBytes:
        """Get contract bytecode with retry logic"""
        try:
            self.web3 = self.connection_manager.get_connection()
            code = self.web3.eth.get_code(address)
            metrics.increment("blockchain.rpc.get_code.success")
            return code
        except Exception as e:
            metrics.increment("blockchain.rpc.get_code.error")
            logger.error(f"Error fetching code for {address}: {e}")
            raise

    def _is_contract_creation(self, tx: TxData) -> bool:
        """Check if transaction is a contract creation"""
        return tx.get('to') is None or tx.get('to') == '0x0000000000000000000000000000000000000000'

    def _extract_contract_creation_data(
        self,
        tx: TxData,
        receipt: TxReceipt,
        block: BlockData
    ) -> Optional[ContractCreationEvent]:
        """Extract contract creation event data from transaction and receipt"""
        try:
            contract_address = receipt.get('contractAddress')

            if not contract_address:
                logger.debug(f"No contract address in receipt for tx {tx['hash'].hex()}")
                return None

            # Convert to checksum address
            contract_address = to_checksum_address(contract_address)

            # Fetch deployed bytecode
            bytecode = self._get_code_with_retry(contract_address)

            # Skip empty contracts
            if not bytecode or bytecode == HexBytes('0x'):
                logger.debug(f"Empty bytecode for contract {contract_address}")
                metrics.increment("contracts.empty")
                return None

            bytecode_hex = bytecode.hex()
            bytecode_size = len(bytecode)

            # Apply size filters
            if bytecode_size < settings.min_contract_size:
                logger.debug(f"Contract {contract_address} too small: {bytecode_size} bytes")
                metrics.increment("contracts.filtered.too_small")
                return None

            if bytecode_size > settings.max_contract_size:
                logger.debug(f"Contract {contract_address} too large: {bytecode_size} bytes")
                metrics.increment("contracts.filtered.too_large")
                return None

            # Extract creation code size from input data
            creation_code_size = len(tx.get('input', '0x')) // 2 - 1  # Hex string to bytes

            # Create contract event
            event = ContractCreationEvent(
                chain_id=settings.chain_id,
                contract_address=contract_address,
                creator_address=tx['from'],
                bytecode=bytecode_hex,
                transaction_hash=tx['hash'].hex(),
                block_number=block['number'],
                block_timestamp=block['timestamp'],
                gas_used=receipt['gasUsed'],
                gas_price=tx.get('gasPrice', 0),
                value=tx.get('value', 0),
                creation_code_size=creation_code_size,
                runtime_code_size=bytecode_size,
                metadata={
                    'source': 'blockchain_monitor',
                    'chain_name': settings.chain_name,
                    'block_hash': block['hash'].hex(),
                    'transaction_index': tx['transactionIndex'],
                    'cumulative_gas_used': receipt['cumulativeGasUsed'],
                    'status': receipt.get('status', 1),
                    'logs_count': len(receipt.get('logs', [])),
                    'retrieval_timestamp': datetime.utcnow().isoformat()
                }
            )

            logger.info(
                f"Found contract: {contract_address} "
                f"(Block: {block['number']}, Size: {bytecode_size} bytes)"
            )
            metrics.increment("contracts.found")

            return event

        except Exception as e:
            logger.error(f"Error extracting contract data: {e}")
            metrics.increment("contracts.extraction_error")
            return None

    def _process_block(self, block_number: int) -> List[ContractCreationEvent]:
        """Process a single block and extract contract creation events"""
        try:
            logger.debug(f"Processing block {block_number}")
            block = self._get_block_with_retry(block_number)

            if not block:
                logger.warning(f"Block {block_number} not found")
                return []

            contracts = []

            # Process all transactions in the block
            for tx in block.get('transactions', []):
                if self._is_contract_creation(tx):
                    try:
                        receipt = self._get_transaction_receipt_with_retry(tx['hash'])

                        if receipt and receipt.get('status') == 1:  # Successful transaction
                            event = self._extract_contract_creation_data(tx, receipt, block)
                            if event:
                                contracts.append(event)

                                # Check if high-value contract
                                value_in_eth = Web3.from_wei(event.value, 'ether')
                                if value_in_eth >= settings.high_value_threshold_eth:
                                    logger.warning(
                                        f"HIGH VALUE CONTRACT: {event.contract_address} "
                                        f"({value_in_eth:.2f} ETH)"
                                    )
                                    metrics.increment("contracts.high_value")

                    except Exception as e:
                        logger.error(f"Error processing transaction {tx['hash'].hex()}: {e}")
                        continue

            metrics.gauge("blocks.processed", block_number)
            return contracts

        except Exception as e:
            logger.error(f"Error processing block {block_number}: {e}")
            metrics.increment("blocks.processing_error")
            raise

    def _process_block_range(self, start_block: int, end_block: int) -> List[ContractCreationEvent]:
        """Process a range of blocks in parallel"""
        contracts = []

        # Use thread pool for parallel block processing
        futures = []
        for block_num in range(start_block, end_block + 1):
            future = self.executor.submit(self._process_block, block_num)
            futures.append((block_num, future))

        # Collect results
        for block_num, future in futures:
            try:
                block_contracts = future.result(timeout=settings.worker_timeout)
                contracts.extend(block_contracts)
                self.blocks_processed += 1

                # Update last processed block
                self._save_last_processed_block(block_num)

            except Exception as e:
                logger.error(f"Failed to process block {block_num}: {e}")
                self.consecutive_errors += 1

                if self.consecutive_errors >= settings.max_consecutive_errors:
                    logger.critical("Maximum consecutive errors reached, stopping monitor")
                    raise RuntimeError("Too many consecutive errors")

        if contracts:
            self.consecutive_errors = 0  # Reset error counter on success

        return contracts

    def _queue_contracts(self, contracts: List[ContractCreationEvent]):
        """Queue contracts for analysis"""
        for contract in contracts:
            try:
                # Prepare message payload
                message = {
                    'chain_id': contract.chain_id,
                    'contract_address': contract.contract_address,
                    'bytecode': contract.bytecode,
                    'block_number': contract.block_number,
                    'transaction_hash': contract.transaction_hash,
                    'creation_timestamp': contract.block_timestamp,
                    'gas_used': contract.gas_used,
                    'value': contract.value,
                    'metadata': contract.metadata
                }

                # Determine queue based on value
                queue_name = settings.contract_queue
                if contract.value >= Web3.to_wei(settings.contract_value_threshold, 'ether'):
                    queue_name = settings.priority_queue

                # Publish to message queue
                self.message_publisher.publish(
                    queue_name=queue_name,
                    message=message,
                    priority=1 if queue_name == settings.priority_queue else 0
                )

                self.contracts_found += 1
                metrics.increment("contracts.queued")

                # Cache contract data
                if self.redis_client:
                    cache_key = f"contract:{contract.chain_id}:{contract.contract_address}"
                    self.redis_client.setex(
                        cache_key,
                        settings.cache_ttl_contract,
                        json.dumps(asdict(contract), default=str)
                    )

            except Exception as e:
                logger.error(f"Failed to queue contract {contract.contract_address}: {e}")
                metrics.increment("contracts.queue_error")

    async def monitor_realtime(self):
        """Monitor blockchain in real-time for new contracts"""
        logger.info("Starting real-time blockchain monitoring")
        self.is_running = True
        self.start_time = time.time()

        while self.is_running:
            try:
                # Get current blockchain height
                current_block = self.web3.eth.block_number

                # Calculate blocks to process
                if self.last_processed_block >= current_block:
                    logger.debug(f"Waiting for new blocks (current: {current_block})")
                    await asyncio.sleep(settings.scan_interval_seconds)
                    continue

                # Determine batch size
                blocks_behind = current_block - self.last_processed_block
                batch_size = min(settings.blocks_per_batch, blocks_behind, settings.max_block_range)

                start_block = self.last_processed_block + 1
                end_block = min(start_block + batch_size - 1, current_block)

                logger.info(
                    f"Processing blocks {start_block} to {end_block} "
                    f"({blocks_behind} blocks behind)"
                )

                # Process block range
                contracts = self._process_block_range(start_block, end_block)

                # Queue discovered contracts
                if contracts:
                    self._queue_contracts(contracts)
                    logger.info(f"Queued {len(contracts)} contracts from blocks {start_block}-{end_block}")

                # Update state
                self.last_processed_block = end_block

                # Rate limiting
                if blocks_behind <= settings.blocks_per_batch:
                    await asyncio.sleep(settings.scan_interval_seconds)
                else:
                    await asyncio.sleep(0.1)  # Process quickly when catching up

                # Log statistics periodically
                if self.blocks_processed % 100 == 0:
                    self._log_statistics()

            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                logger.debug(traceback.format_exc())
                self.consecutive_errors += 1

                # Exponential backoff on errors
                backoff = min(
                    settings.error_backoff_base ** self.consecutive_errors,
                    settings.error_backoff_max
                )
                logger.warning(f"Backing off for {backoff} seconds")
                await asyncio.sleep(backoff)

                # Try rotating provider on persistent errors
                if self.consecutive_errors >= 3:
                    self.connection_manager.rotate_provider()

    async def scan_historical(self, start_block: int, end_block: int):
        """Scan historical block range for contracts"""
        logger.info(f"Starting historical scan from block {start_block} to {end_block}")

        total_blocks = end_block - start_block + 1
        processed = 0

        for batch_start in range(start_block, end_block + 1, settings.blocks_per_batch):
            batch_end = min(batch_start + settings.blocks_per_batch - 1, end_block)

            contracts = self._process_block_range(batch_start, batch_end)

            if contracts:
                self._queue_contracts(contracts)

            processed += (batch_end - batch_start + 1)
            progress = (processed / total_blocks) * 100

            logger.info(
                f"Historical scan progress: {progress:.1f}% "
                f"({processed}/{total_blocks} blocks)"
            )

            # Brief pause between batches
            await asyncio.sleep(0.5)

        logger.info(f"Historical scan complete. Found {self.contracts_found} contracts")

    def _log_statistics(self):
        """Log monitoring statistics"""
        if not self.start_time:
            return

        runtime = time.time() - self.start_time
        blocks_per_second = self.blocks_processed / runtime if runtime > 0 else 0
        contracts_per_block = self.contracts_found / self.blocks_processed if self.blocks_processed > 0 else 0

        logger.info(
            f"Statistics - Blocks: {self.blocks_processed}, "
            f"Contracts: {self.contracts_found}, "
            f"Rate: {blocks_per_second:.2f} blocks/s, "
            f"Density: {contracts_per_block:.4f} contracts/block"
        )

        metrics.gauge("monitor.blocks_processed", self.blocks_processed)
        metrics.gauge("monitor.contracts_found", self.contracts_found)
        metrics.gauge("monitor.blocks_per_second", blocks_per_second)

    def stop(self):
        """Stop the monitoring service"""
        logger.info("Stopping blockchain monitor")
        self.is_running = False
        self.executor.shutdown(wait=True)
        self.message_publisher.close()
        if self.redis_client:
            self.redis_client.close()
        self._log_statistics()


async def main():
    """Main entry point for blockchain monitor"""
    monitor = BlockchainMonitor()

    try:
        # Check if historical scan is requested
        if settings.enable_historical_scanning:
            # Example: scan last 1000 blocks
            current_block = monitor.web3.eth.block_number
            await monitor.scan_historical(
                current_block - 1000,
                current_block
            )

        # Start real-time monitoring
        if settings.enable_real_time_monitoring:
            await monitor.monitor_realtime()

    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
    except Exception as e:
        logger.critical(f"Fatal error: {e}")
        logger.debug(traceback.format_exc())
    finally:
        monitor.stop()


if __name__ == "__main__":
    asyncio.run(main())
