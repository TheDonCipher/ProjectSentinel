"""
Configuration module for Analysis Engine Service
Handles environment variables and service configuration for vulnerability analysis
"""

import os
from typing import Optional, List, Dict, Any
from pydantic import BaseSettings, Field, validator
from functools import lru_cache
from enum import Enum


class AnalysisMode(Enum):
    """Analysis execution modes"""
    FAST = "fast"          # SAST only
    BALANCED = "balanced"  # SAST + selective DAST
    DEEP = "deep"          # Full SAST + DAST
    CUSTOM = "custom"      # Custom configuration


class SeverityLevel(Enum):
    """Vulnerability severity levels"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class Settings(BaseSettings):
    """
    Analysis Engine Service configuration settings
    Loads from environment variables with validation
    """

    # ==========================================
    # Service Identification
    # ==========================================
    service_name: str = Field(default="analysis_engine", description="Service identifier")
    environment: str = Field(default="development", description="Environment (development/staging/production)")
    debug: bool = Field(default=False, description="Debug mode flag")
    log_level: str = Field(default="INFO", description="Logging level")

    # ==========================================
    # Database Configuration
    # ==========================================
    database_url: str = Field(
        default="postgresql://sentinel_user:sentinel_pass_dev@localhost:5432/sentinel_db",
        env="DATABASE_URL",
        description="PostgreSQL connection URL"
    )
    db_pool_size: int = Field(default=20, env="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=40, env="DB_MAX_OVERFLOW")
    db_pool_timeout: int = Field(default=30, env="DB_POOL_TIMEOUT")
    db_echo: bool = Field(default=False, description="Echo SQL queries")

    # ==========================================
    # Message Queue Configuration (RabbitMQ)
    # ==========================================
    rabbitmq_url: str = Field(
        default="amqp://guest:guest@localhost:5672/",
        env="RABBITMQ_URL",
        description="RabbitMQ connection URL"
    )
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
    findings_queue: str = Field(
        default="vulnerability_findings",
        env="FINDINGS_QUEUE",
        description="Queue name for analysis results"
    )
    dead_letter_queue: str = Field(
        default="failed_analysis",
        description="Dead letter queue for failed analysis"
    )

    # Queue consumption settings
    queue_prefetch_count: int = Field(default=1, env="QUEUE_PREFETCH_COUNT")
    consumer_timeout: int = Field(default=300, description="Consumer timeout in seconds")

    # ==========================================
    # Redis Cache Configuration
    # ==========================================
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        env="REDIS_URL",
        description="Redis connection URL"
    )
    cache_ttl_analysis: int = Field(
        default=3600,
        description="Analysis results cache TTL in seconds"
    )
    cache_ttl_bytecode: int = Field(
        default=86400,
        description="Bytecode cache TTL in seconds"
    )
    enable_result_caching: bool = Field(
        default=True,
        description="Enable caching of analysis results"
    )

    # ==========================================
    # Backend API Configuration
    # ==========================================
    backend_api_url: str = Field(
        default="http://localhost:8000",
        env="BACKEND_API_URL",
        description="Backend API base URL"
    )
    api_timeout: int = Field(default=30, description="API request timeout in seconds")
    api_retry_attempts: int = Field(default=3, description="API retry attempts")

    # ==========================================
    # Analysis Engine Core Settings
    # ==========================================
    analysis_mode: AnalysisMode = Field(
        default=AnalysisMode.BALANCED,
        description="Analysis mode (fast/balanced/deep/custom)"
    )
    analysis_timeout: int = Field(
        default=300,
        env="ANALYSIS_TIMEOUT",
        description="Overall timeout per contract in seconds"
    )
    max_analysis_workers: int = Field(
        default=4,
        env="MAX_ANALYSIS_WORKERS",
        description="Maximum concurrent analysis workers"
    )
    analysis_retry_attempts: int = Field(
        default=2,
        env="ANALYSIS_RETRY_ATTEMPTS",
        description="Retry attempts for failed analysis"
    )

    # Resource limits
    max_memory_per_analysis_mb: int = Field(
        default=2048,
        description="Maximum memory per analysis in MB"
    )
    max_cpu_percent: int = Field(
        default=80,
        description="Maximum CPU usage percentage"
    )

    # ==========================================
    # SAST Configuration (Slither)
    # ==========================================
    slither_enabled: bool = Field(default=True, description="Enable Slither static analysis")
    slither_timeout: int = Field(
        default=120,
        env="SLITHER_TIMEOUT",
        description="Slither analysis timeout in seconds"
    )
    slither_max_depth: int = Field(
        default=10,
        env="SLITHER_MAX_DEPTH",
        description="Maximum analysis depth for Slither"
    )
    slither_detectors: List[str] = Field(
        default_factory=lambda: [
            "reentrancy-eth",
            "reentrancy-no-eth",
            "unchecked-transfer",
            "unchecked-lowlevel",
            "integer-overflow",
            "suicidal",
            "arbitrary-send",
            "uninitialized-state",
            "uninitialized-storage",
            "uninitialized-local"
        ],
        description="Enabled Slither detectors"
    )
    slither_filter_paths: List[str] = Field(
        default_factory=lambda: ["node_modules", "test"],
        description="Paths to filter from Slither analysis"
    )
    slither_solc_version: Optional[str] = Field(
        default=None,
        description="Solidity compiler version for Slither"
    )

    # ==========================================
    # DAST Configuration (Mythril)
    # ==========================================
    mythril_enabled: bool = Field(default=True, description="Enable Mythril dynamic analysis")
    mythril_timeout: int = Field(
        default=180,
        env="MYTHRIL_TIMEOUT",
        description="Mythril analysis timeout in seconds"
    )
    mythril_max_depth: int = Field(
        default=22,
        env="MYTHRIL_MAX_DEPTH",
        description="Maximum execution depth for Mythril"
    )
    mythril_solver_timeout: int = Field(
        default=10000,
        env="MYTHRIL_SOLVER_TIMEOUT",
        description="SMT solver timeout in milliseconds"
    )
    mythril_execution_timeout: int = Field(
        default=86400,
        env="MYTHRIL_EXECUTION_TIMEOUT",
        description="Symbolic execution timeout in seconds"
    )
    mythril_create_timeout: int = Field(
        default=60,
        env="MYTHRIL_CREATE_TIMEOUT",
        description="Contract creation timeout in seconds"
    )
    mythril_max_transaction_count: int = Field(
        default=3,
        env="MYTHRIL_MAX_TRANSACTION_COUNT",
        description="Maximum transaction count for analysis"
    )
    mythril_strategy: str = Field(
        default="dfs",
        description="Mythril search strategy (dfs/bfs/naive-random/weighted-random)"
    )
    mythril_enable_iprof: bool = Field(
        default=False,
        description="Enable Mythril instruction profiler"
    )

    # ==========================================
    # Pattern Matching Configuration
    # ==========================================
    pattern_matching_enabled: bool = Field(
        default=True,
        env="PATTERN_MATCHING_ENABLED",
        description="Enable pattern-based vulnerability detection"
    )
    custom_patterns_path: Optional[str] = Field(
        default=None,
        description="Path to custom vulnerability patterns"
    )
    pattern_confidence_threshold: float = Field(
        default=0.7,
        description="Minimum confidence for pattern matches"
    )

    # ==========================================
    # Vulnerability Detection Settings
    # ==========================================
    min_severity_to_report: SeverityLevel = Field(
        default=SeverityLevel.LOW,
        description="Minimum severity level to report"
    )
    severity_weights: Dict[str, float] = Field(
        default_factory=lambda: {
            "critical": 10.0,
            "high": 7.0,
            "medium": 4.0,
            "low": 1.0,
            "info": 0.1
        },
        description="Severity score weights"
    )

    # Specific vulnerability settings
    detect_reentrancy: bool = Field(default=True)
    detect_integer_overflow: bool = Field(default=True)
    detect_unchecked_calls: bool = Field(default=True)
    detect_access_control: bool = Field(default=True)
    detect_dos: bool = Field(default=True)
    detect_bad_randomness: bool = Field(default=True)
    detect_front_running: bool = Field(default=True)
    detect_time_manipulation: bool = Field(default=True)

    # ==========================================
    # Decompilation Settings
    # ==========================================
    enable_decompilation: bool = Field(
        default=False,
        description="Enable bytecode decompilation"
    )
    decompiler: str = Field(
        default="heimdall",
        description="Decompiler to use (heimdall/panoramix/ethervm)"
    )
    decompilation_timeout: int = Field(
        default=60,
        description="Decompilation timeout in seconds"
    )

    # ==========================================
    # Contract Filtering
    # ==========================================
    min_contract_size: int = Field(
        default=10,
        description="Minimum contract size in bytes to analyze"
    )
    max_contract_size: int = Field(
        default=50000,
        description="Maximum contract size in bytes to analyze"
    )
    skip_verified_contracts: bool = Field(
        default=False,
        description="Skip analysis of verified contracts"
    )
    analyze_only_valuable: bool = Field(
        default=False,
        description="Analyze only contracts with significant value"
    )
    min_contract_value_eth: float = Field(
        default=0.1,
        description="Minimum contract value in ETH for priority analysis"
    )

    # ==========================================
    # Results Processing
    # ==========================================
    deduplicate_findings: bool = Field(
        default=True,
        description="Deduplicate similar findings"
    )
    group_similar_findings: bool = Field(
        default=True,
        description="Group similar vulnerabilities"
    )
    max_findings_per_contract: int = Field(
        default=100,
        description="Maximum findings to report per contract"
    )
    include_info_findings: bool = Field(
        default=False,
        description="Include informational findings"
    )

    # ==========================================
    # Performance Optimization
    # ==========================================
    enable_parallel_analysis: bool = Field(
        default=True,
        description="Enable parallel analysis of contracts"
    )
    batch_size: int = Field(
        default=10,
        description="Batch size for processing contracts"
    )
    enable_incremental_analysis: bool = Field(
        default=True,
        description="Enable incremental analysis for modified contracts"
    )

    # ==========================================
    # Monitoring & Metrics
    # ==========================================
    metrics_enabled: bool = Field(
        default=True,
        env="METRICS_ENABLED",
        description="Enable metrics collection"
    )
    metrics_port: int = Field(
        default=9091,
        env="METRICS_PORT",
        description="Port for metrics endpoint"
    )
    health_check_interval: int = Field(
        default=60,
        description="Health check interval in seconds"
    )

    # ==========================================
    # Error Handling
    # ==========================================
    max_consecutive_errors: int = Field(
        default=10,
        description="Maximum consecutive errors before restart"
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
    # Feature Flags
    # ==========================================
    enable_experimental_detectors: bool = Field(
        default=False,
        description="Enable experimental vulnerability detectors"
    )
    enable_ai_analysis: bool = Field(
        default=False,
        description="Enable AI-powered vulnerability detection"
    )
    enable_cross_contract_analysis: bool = Field(
        default=False,
        description="Enable cross-contract dependency analysis"
    )
    enable_upgrade_analysis: bool = Field(
        default=False,
        description="Enable upgradeable contract analysis"
    )

    class Config:
        """Pydantic configuration"""
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        use_enum_values = True

    @validator("log_level")
    def validate_log_level(cls, v):
        """Validate log level is valid"""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Invalid log level: {v}. Must be one of {valid_levels}")
        return v.upper()

    @validator("analysis_timeout")
    def validate_analysis_timeout(cls, v):
        """Validate analysis timeout is reasonable"""
        if v < 10 or v > 3600:
            raise ValueError("Analysis timeout must be between 10 and 3600 seconds")
        return v

    @validator("max_analysis_workers")
    def validate_max_workers(cls, v):
        """Validate worker count is reasonable"""
        if v < 1 or v > 32:
            raise ValueError("Max workers must be between 1 and 32")
        return v

    @property
    def is_production(self) -> bool:
        """Check if running in production environment"""
        return self.environment.lower() == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development environment"""
        return self.environment.lower() == "development"

    def get_slither_args(self) -> List[str]:
        """Get Slither command line arguments"""
        args = []

        if self.slither_filter_paths:
            args.extend(["--filter-paths", ",".join(self.slither_filter_paths)])

        if self.slither_solc_version:
            args.extend(["--solc", self.slither_solc_version])

        if not self.include_info_findings:
            args.append("--exclude-informational")

        return args

    def get_mythril_args(self) -> Dict[str, Any]:
        """Get Mythril configuration arguments"""
        return {
            "max_depth": self.mythril_max_depth,
            "solver_timeout": self.mythril_solver_timeout,
            "execution_timeout": self.mythril_execution_timeout,
            "create_timeout": self.mythril_create_timeout,
            "strategy": self.mythril_strategy,
            "transaction_count": self.mythril_max_transaction_count,
            "enable_iprof": self.mythril_enable_iprof
        }

    def should_analyze_contract(self, contract_size: int, contract_value: float = 0) -> bool:
        """Determine if a contract should be analyzed based on filters"""
        # Check size constraints
        if contract_size < self.min_contract_size or contract_size > self.max_contract_size:
            return False

        # Check value constraints if enabled
        if self.analyze_only_valuable and contract_value < self.min_contract_value_eth:
            return False

        return True


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance
    Uses lru_cache to ensure single instance
    """
    return Settings()


# Create a global settings instance
settings = get_settings()
