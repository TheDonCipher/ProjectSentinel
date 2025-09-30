"""
Configuration module for Data Acquisition Service
Handles environment variables and service configuration
"""

import os
from typing import Optional, List
from pydantic import BaseSettings, Field, validator
from functools import lru_cache


class Settings(BaseSettings):
    """
    Data Acquisition Service configuration settings
    Loads from environment variables with validation
    """

    # ==========================================
    # Service Identification
    # ==========================================
    service_name: str = Field(default="data_acquisition", description="Service identifier")
    environment: str = Field(default="development", description="Environment (development/staging/production)")
    debug: bool = Field(default=False, description="Debug mode flag")
    log_level: str = Field(default="INFO", description="Logging level")

    # ==========================================
    # Blockchain RPC Configuration
    # ==========================================
    rpc_url: str = Field(
        default="https://eth-mainnet.g.alchemy.com/v2/demo",
        env="RPC_URL",
        description="Primary Ethereum RPC endpoint"
    )
    fallback_rpc_urls: List[str] = Field(
        default_factory=lambda: [],
        description="Fallback RPC endpoints for failover"
    )
    chain_id: int = Field(default=1, env="CHAIN_ID", description="Blockchain chain ID")
    chain_name: str = Field(default="ethereum-mainnet", env="CHAIN_NAME", description="Blockchain name")

    # ==========================================
    # Block Scanning Configuration
    # ==========================================
    start_block: str = Field(
        default="latest",
        env="START_BLOCK",
        description="Starting block for scanning (number or 'latest')"
    )
    blocks_per_batch: int = Field(
        default=10,
        env="BLOCKS_PER_BATCH",
        description="Number of blocks to process in each batch"
    )
    block_confirmation_required: int = Field(
        default=12,
        env="BLOCK_CONFIRMATION_REQUIRED",
        description="Number of confirmations required before processing"
    )
    scan_interval_seconds: int = Field(
        default=15,
        env="SCAN_INTERVAL_SECONDS",
        description="Interval between blockchain scans"
    )
    max_block_range: int = Field(
        default=1000,
        description="Maximum block range to scan in one operation"
    )

    # ==========================================
    # RPC Rate Limiting & Retry
    # ==========================================
    rpc_rate_limit: int = Field(
        default=100,
        env="RPC_RATE_LIMIT",
        description="Maximum RPC requests per second"
    )
    rpc_retry_attempts: int = Field(
        default=3,
        env="RPC_RETRY_ATTEMPTS",
        description="Number of retry attempts for failed RPC calls"
    )
    rpc_retry_delay: float = Field(
        default=5.0,
        env="RPC_RETRY_DELAY",
        description="Delay between retry attempts in seconds"
    )
    rpc_timeout: float = Field(
        default=30.0,
        description="RPC request timeout in seconds"
    )
    rpc_connection_pool_size: int = Field(
        default=20,
        description="Size of the RPC connection pool"
    )

    # ==========================================
    # Message Queue Configuration (RabbitMQ)
    # ==========================================
    rabbitmq_url: str = Field(
        default="amqp://guest:guest@localhost:5672/",
        env="RABBITMQ_URL",
        description="RabbitMQ connection URL"
    )
    rabbitmq_host: str = Field(default="localhost", env="RABBITMQ_HOST")
    rabbitmq_port: int = Field(default=5672, env="RABBITMQ_PORT")
    rabbitmq_user: str = Field(default="guest", env="RABBITMQ_USER")
    rabbitmq_password: str = Field(default="guest", env="RABBITMQ_PASSWORD")
    rabbitmq_vhost: str = Field(default="/", env="RABBITMQ_VHOST")

    # Queue Names
    contract_queue: str = Field(
        default="contract_analysis",
        env="CONTRACT_QUEUE",
        description="Queue name for contract analysis jobs"
    )
    priority_queue: str = Field(
        default="priority_analysis",
        env="PRIORITY_QUEUE",
        description="Queue name for high-priority contracts"
    )
    dead_letter_queue: str = Field(
        default="failed_contracts",
        description="Dead letter queue for failed messages"
    )

    # Queue Settings
    queue_durable: bool = Field(default=True, env="QUEUE_DURABLE")
    queue_prefetch_count: int = Field(default=10, env="QUEUE_PREFETCH_COUNT")
    queue_message_ttl: int = Field(default=3600000, env="QUEUE_MESSAGE_TTL")  # 1 hour
    message_batch_size: int = Field(default=50, description="Batch size for queue messages")

    # ==========================================
    # Redis Cache Configuration
    # ==========================================
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        env="REDIS_URL",
        description="Redis connection URL"
    )
    redis_host: str = Field(default="localhost", env="REDIS_HOST")
    redis_port: int = Field(default=6379, env="REDIS_PORT")
    redis_password: Optional[str] = Field(default=None, env="REDIS_PASSWORD")
    redis_db: int = Field(default=0, env="REDIS_DB")

    # Cache TTL Settings
    cache_ttl_block: int = Field(default=300, description="Block data cache TTL in seconds")
    cache_ttl_contract: int = Field(default=86400, description="Contract data cache TTL in seconds")
    cache_ttl_transaction: int = Field(default=3600, description="Transaction cache TTL in seconds")

    # ==========================================
    # Contract Filtering
    # ==========================================
    min_contract_size: int = Field(
        default=10,
        description="Minimum contract bytecode size to process (bytes)"
    )
    max_contract_size: int = Field(
        default=50000,
        description="Maximum contract bytecode size to process (bytes)"
    )
    skip_empty_contracts: bool = Field(
        default=True,
        description="Skip contracts with no bytecode"
    )
    contract_value_threshold: float = Field(
        default=0.0,
        description="Minimum ETH value for priority processing"
    )

    # ==========================================
    # Performance & Resource Management
    # ==========================================
    max_workers: int = Field(
        default=4,
        description="Maximum number of worker threads"
    )
    max_memory_mb: int = Field(
        default=2048,
        description="Maximum memory usage in MB"
    )
    worker_timeout: int = Field(
        default=300,
        description="Worker timeout in seconds"
    )

    # ==========================================
    # Monitoring & Health Checks
    # ==========================================
    health_check_interval: int = Field(
        default=60,
        description="Health check interval in seconds"
    )
    metrics_enabled: bool = Field(
        default=True,
        env="METRICS_ENABLED",
        description="Enable metrics collection"
    )
    metrics_port: int = Field(
        default=9090,
        env="METRICS_PORT",
        description="Port for metrics endpoint"
    )

    # ==========================================
    # Error Handling
    # ==========================================
    max_consecutive_errors: int = Field(
        default=10,
        description="Maximum consecutive errors before service restart"
    )
    error_backoff_base: float = Field(
        default=2.0,
        description="Base for exponential backoff on errors"
    )
    error_backoff_max: float = Field(
        default=300.0,
        description="Maximum backoff time in seconds"
    )

    # ==========================================
    # Data Storage
    # ==========================================
    data_retention_days: int = Field(
        default=30,
        description="Days to retain processed contract data"
    )
    enable_raw_data_storage: bool = Field(
        default=False,
        description="Store raw blockchain data for debugging"
    )
    storage_path: str = Field(
        default="/tmp/sentinel/data",
        description="Path for local data storage"
    )

    # ==========================================
    # Feature Flags
    # ==========================================
    enable_real_time_monitoring: bool = Field(
        default=True,
        description="Enable real-time blockchain monitoring"
    )
    enable_historical_scanning: bool = Field(
        default=True,
        description="Enable historical block scanning"
    )
    enable_contract_verification: bool = Field(
        default=False,
        description="Enable contract source code verification"
    )
    enable_priority_processing: bool = Field(
        default=True,
        description="Enable priority queue for high-value contracts"
    )

    # ==========================================
    # Notification Settings
    # ==========================================
    alert_on_high_value_contract: bool = Field(
        default=True,
        description="Alert when high-value contract is detected"
    )
    high_value_threshold_eth: float = Field(
        default=100.0,
        description="ETH threshold for high-value contract alerts"
    )

    class Config:
        """Pydantic configuration"""
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

    @validator("log_level")
    def validate_log_level(cls, v):
        """Validate log level is valid"""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Invalid log level: {v}. Must be one of {valid_levels}")
        return v.upper()

    @validator("rpc_url")
    def validate_rpc_url(cls, v):
        """Validate RPC URL format"""
        if not v.startswith(("http://", "https://", "ws://", "wss://")):
            raise ValueError("RPC URL must start with http://, https://, ws://, or wss://")
        return v

    @validator("chain_id")
    def validate_chain_id(cls, v):
        """Validate chain ID is positive"""
        if v <= 0:
            raise ValueError("Chain ID must be positive")
        return v

    @validator("blocks_per_batch")
    def validate_blocks_per_batch(cls, v):
        """Validate blocks per batch is reasonable"""
        if v < 1 or v > 1000:
            raise ValueError("Blocks per batch must be between 1 and 1000")
        return v

    @property
    def rabbitmq_connection_url(self) -> str:
        """Build RabbitMQ connection URL from components if not provided"""
        if self.rabbitmq_url != "amqp://guest:guest@localhost:5672/":
            return self.rabbitmq_url
        return f"amqp://{self.rabbitmq_user}:{self.rabbitmq_password}@{self.rabbitmq_host}:{self.rabbitmq_port}{self.rabbitmq_vhost}"

    @property
    def redis_connection_url(self) -> str:
        """Build Redis connection URL from components if not provided"""
        if self.redis_url != "redis://localhost:6379/0":
            return self.redis_url

        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    def get_fallback_rpc_urls(self) -> List[str]:
        """Get list of fallback RPC URLs"""
        # Parse from environment variable if provided
        fallback_env = os.getenv("FALLBACK_RPC_URLS", "")
        if fallback_env:
            return [url.strip() for url in fallback_env.split(",") if url.strip()]
        return self.fallback_rpc_urls

    def is_production(self) -> bool:
        """Check if running in production environment"""
        return self.environment.lower() == "production"

    def is_development(self) -> bool:
        """Check if running in development environment"""
        return self.environment.lower() == "development"


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance
    Uses lru_cache to ensure single instance
    """
    return Settings()


# Create a global settings instance
settings = get_settings()
