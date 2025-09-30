"""
Logger utility module for Project Sentinel
Provides structured logging with console and file output
"""

import os
import sys
import logging
import logging.handlers
from typing import Optional, Dict, Any
from datetime import datetime
from pathlib import Path
import json
import traceback
from functools import wraps
import threading
from contextlib import contextmanager

from loguru import logger as loguru_logger
from pythonjsonlogger import jsonlogger


class ColoredFormatter(logging.Formatter):
    """
    Custom colored formatter for console output
    Adds color codes for different log levels
    """

    # Color codes
    COLORS = {
        'DEBUG': '\033[36m',     # Cyan
        'INFO': '\033[32m',      # Green
        'WARNING': '\033[33m',   # Yellow
        'ERROR': '\033[31m',     # Red
        'CRITICAL': '\033[35m',  # Magenta
        'RESET': '\033[0m'       # Reset
    }

    def format(self, record):
        """Format log record with colors"""
        # Add color to level name
        levelname = record.levelname
        if levelname in self.COLORS:
            record.levelname = f"{self.COLORS[levelname]}{levelname}{self.COLORS['RESET']}"

        # Add color to message based on level
        if levelname in self.COLORS:
            record.msg = f"{self.COLORS[levelname]}{record.msg}{self.COLORS['RESET']}"

        return super().format(record)


class ContextFilter(logging.Filter):
    """
    Filter that adds contextual information to log records
    """

    def __init__(self):
        super().__init__()
        self.context = threading.local()

    def filter(self, record):
        """Add context to log record"""
        # Add any context variables
        if hasattr(self.context, 'request_id'):
            record.request_id = self.context.request_id
        else:
            record.request_id = 'N/A'

        if hasattr(self.context, 'contract_address'):
            record.contract_address = self.context.contract_address
        else:
            record.contract_address = 'N/A'

        if hasattr(self.context, 'block_number'):
            record.block_number = self.context.block_number
        else:
            record.block_number = 'N/A'

        return True

    def set_context(self, **kwargs):
        """Set context variables"""
        for key, value in kwargs.items():
            setattr(self.context, key, value)

    def clear_context(self):
        """Clear all context variables"""
        self.context = threading.local()


class StructuredLogger:
    """
    Structured logger with support for JSON output and context management
    """

    def __init__(self, name: str, log_level: str = 'INFO'):
        self.name = name
        self.log_level = log_level
        self.logger = logging.getLogger(name)
        self.context_filter = ContextFilter()
        self._setup_logger()

    def _setup_logger(self):
        """Configure the logger with handlers and formatters"""
        # Set log level
        level = getattr(logging, self.log_level.upper(), logging.INFO)
        self.logger.setLevel(level)

        # Remove existing handlers
        self.logger.handlers.clear()

        # Add context filter
        self.logger.addFilter(self.context_filter)

        # Console handler with color
        self._add_console_handler()

        # File handler with rotation
        self._add_file_handler()

        # JSON handler for production
        if os.getenv('ENVIRONMENT', 'development').lower() == 'production':
            self._add_json_handler()

    def _add_console_handler(self):
        """Add colored console handler"""
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, self.log_level.upper()))

        # Use colored formatter for non-production
        if os.getenv('ENVIRONMENT', 'development').lower() != 'production':
            formatter = ColoredFormatter(
                '[%(asctime)s] %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
        else:
            formatter = logging.Formatter(
                '[%(asctime)s] %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )

        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)

    def _add_file_handler(self):
        """Add rotating file handler"""
        # Create logs directory
        log_dir = Path('logs')
        log_dir.mkdir(exist_ok=True)

        # Create service-specific log file
        service_name = self.name.split('.')[0] if '.' in self.name else 'app'
        log_file = log_dir / f'{service_name}.log'

        # Rotating file handler (10MB per file, keep 10 files)
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=10,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)  # Log everything to file

        formatter = logging.Formatter(
            '[%(asctime)s] %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)

    def _add_json_handler(self):
        """Add JSON file handler for structured logging"""
        log_dir = Path('logs')
        log_dir.mkdir(exist_ok=True)

        service_name = self.name.split('.')[0] if '.' in self.name else 'app'
        json_log_file = log_dir / f'{service_name}.json'

        json_handler = logging.handlers.RotatingFileHandler(
            json_log_file,
            maxBytes=10 * 1024 * 1024,
            backupCount=10,
            encoding='utf-8'
        )
        json_handler.setLevel(logging.DEBUG)

        # JSON formatter
        json_formatter = jsonlogger.JsonFormatter(
            '%(timestamp)s %(name)s %(levelname)s %(message)s',
            timestamp=True
        )
        json_handler.setFormatter(json_formatter)
        self.logger.addHandler(json_handler)

    def set_context(self, **kwargs):
        """Set logging context"""
        self.context_filter.set_context(**kwargs)

    def clear_context(self):
        """Clear logging context"""
        self.context_filter.clear_context()

    def get_logger(self) -> logging.Logger:
        """Get the underlying logger instance"""
        return self.logger


def setup_logger(
    name: str,
    log_level: Optional[str] = None,
    log_to_file: bool = True,
    log_to_console: bool = True,
    json_logs: bool = False
) -> logging.Logger:
    """
    Setup and configure a logger instance

    Args:
        name: Logger name (usually __name__)
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_to_file: Enable file logging
        log_to_console: Enable console logging
        json_logs: Enable JSON structured logging

    Returns:
        Configured logger instance
    """
    # Get log level from environment or use default
    if log_level is None:
        log_level = os.getenv('LOG_LEVEL', 'INFO')

    # Check if logger already exists
    if name in logging.Logger.manager.loggerDict:
        return logging.getLogger(name)

    # Create structured logger
    structured_logger = StructuredLogger(name, log_level)
    return structured_logger.get_logger()


def setup_loguru_logger():
    """
    Setup loguru logger as alternative
    Provides more features and better formatting
    """
    # Remove default handler
    loguru_logger.remove()

    # Console handler
    log_level = os.getenv('LOG_LEVEL', 'INFO')
    loguru_logger.add(
        sys.stdout,
        level=log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        colorize=True
    )

    # File handler with rotation
    log_dir = Path('logs')
    log_dir.mkdir(exist_ok=True)

    loguru_logger.add(
        log_dir / "sentinel_{time}.log",
        level="DEBUG",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation="10 MB",
        retention="10 days",
        compression="zip"
    )

    # JSON handler for production
    if os.getenv('ENVIRONMENT', 'development').lower() == 'production':
        loguru_logger.add(
            log_dir / "sentinel_{time}.json",
            level="DEBUG",
            format="{message}",
            rotation="10 MB",
            retention="10 days",
            serialize=True
        )

    return loguru_logger


def log_execution_time(logger: Optional[logging.Logger] = None):
    """
    Decorator to log function execution time

    Args:
        logger: Logger instance to use
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            nonlocal logger
            if logger is None:
                logger = logging.getLogger(func.__module__)

            start_time = datetime.now()
            logger.debug(f"Starting execution of {func.__name__}")

            try:
                result = func(*args, **kwargs)
                execution_time = (datetime.now() - start_time).total_seconds()
                logger.debug(f"Completed {func.__name__} in {execution_time:.3f} seconds")
                return result

            except Exception as e:
                execution_time = (datetime.now() - start_time).total_seconds()
                logger.error(f"Error in {func.__name__} after {execution_time:.3f} seconds: {str(e)}")
                raise

        return wrapper
    return decorator


def log_exceptions(logger: Optional[logging.Logger] = None):
    """
    Decorator to log exceptions with full traceback

    Args:
        logger: Logger instance to use
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            nonlocal logger
            if logger is None:
                logger = logging.getLogger(func.__module__)

            try:
                return func(*args, **kwargs)
            except Exception as e:
                logger.error(
                    f"Exception in {func.__name__}: {str(e)}\n"
                    f"Traceback:\n{traceback.format_exc()}"
                )
                raise

        return wrapper
    return decorator


class LogContext:
    """Context manager for temporary logging context"""

    def __init__(self, logger: logging.Logger, **context):
        self.logger = logger
        self.context = context
        self.original_context = {}

    def __enter__(self):
        # Save original context if logger has context filter
        for handler in self.logger.handlers:
            for filter in handler.filters:
                if isinstance(filter, ContextFilter):
                    # Save current context
                    for key in self.context:
                        if hasattr(filter.context, key):
                            self.original_context[key] = getattr(filter.context, key)
                    # Set new context
                    filter.set_context(**self.context)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        # Restore original context
        for handler in self.logger.handlers:
            for filter in handler.filters:
                if isinstance(filter, ContextFilter):
                    # Clear current context
                    for key in self.context:
                        if hasattr(filter.context, key):
                            delattr(filter.context, key)
                    # Restore original context
                    if self.original_context:
                        filter.set_context(**self.original_context)


@contextmanager
def log_context(logger: logging.Logger, **context):
    """
    Context manager for adding temporary context to logs

    Usage:
        with log_context(logger, request_id='123', user='john'):
            logger.info('Processing request')
    """
    ctx = LogContext(logger, **context)
    try:
        yield ctx
    finally:
        pass  # Cleanup handled in __exit__


def format_exception(exc: Exception) -> str:
    """
    Format exception with full traceback for logging

    Args:
        exc: Exception to format

    Returns:
        Formatted exception string
    """
    return ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__))


def sanitize_sensitive_data(data: Dict[str, Any], sensitive_keys: Optional[list] = None) -> Dict[str, Any]:
    """
    Sanitize sensitive data before logging

    Args:
        data: Data dictionary to sanitize
        sensitive_keys: List of keys to sanitize

    Returns:
        Sanitized data dictionary
    """
    if sensitive_keys is None:
        sensitive_keys = ['password', 'secret', 'token', 'api_key', 'private_key']

    sanitized = {}
    for key, value in data.items():
        if any(sensitive in key.lower() for sensitive in sensitive_keys):
            sanitized[key] = '***REDACTED***'
        elif isinstance(value, dict):
            sanitized[key] = sanitize_sensitive_data(value, sensitive_keys)
        else:
            sanitized[key] = value

    return sanitized


# Create module-level logger
module_logger = setup_logger(__name__)
