"""
Utility modules for Data Acquisition Service
Provides logging, metrics, and helper functions
"""

from .logger import (
    setup_logger,
    setup_loguru_logger,
    log_execution_time,
    log_exceptions,
    log_context,
    format_exception,
    sanitize_sensitive_data,
    ColoredFormatter,
    ContextFilter,
    StructuredLogger,
    LogContext
)

from .metrics import (
    MetricsCollector,
    MetricType,
    MetricValue,
    MetricDefinition,
    get_metrics,
    increment,
    gauge,
    observe,
    timer,
    timed
)

__all__ = [
    # Logger exports
    "setup_logger",
    "setup_loguru_logger",
    "log_execution_time",
    "log_exceptions",
    "log_context",
    "format_exception",
    "sanitize_sensitive_data",
    "ColoredFormatter",
    "ContextFilter",
    "StructuredLogger",
    "LogContext",

    # Metrics exports
    "MetricsCollector",
    "MetricType",
    "MetricValue",
    "MetricDefinition",
    "get_metrics",
    "increment",
    "gauge",
    "observe",
    "timer",
    "timed"
]

# Version info
__version__ = "1.0.0"
