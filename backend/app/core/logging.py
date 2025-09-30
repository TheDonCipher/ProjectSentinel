"""
Logging configuration for Project Sentinel Backend
Structured logging with JSON output for production
"""

import logging
import logging.config
import sys
from typing import Dict, Any
from pathlib import Path
import json
from datetime import datetime

from core.config import settings


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON"""
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields
        if hasattr(record, 'user_id'):
            log_entry["user_id"] = record.user_id
        if hasattr(record, 'scan_id'):
            log_entry["scan_id"] = record.scan_id
        if hasattr(record, 'contract_address'):
            log_entry["contract_address"] = record.contract_address
        
        return json.dumps(log_entry)


def get_logging_config() -> Dict[str, Any]:
    """Get logging configuration based on environment"""
    
    # Create logs directory
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    if settings.is_production:
        # Production: JSON format to stdout and file
        return {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "json": {
                    "()": JSONFormatter,
                },
                "simple": {
                    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "level": settings.LOG_LEVEL,
                    "formatter": "json",
                    "stream": sys.stdout,
                },
                "file": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "level": settings.LOG_LEVEL,
                    "formatter": "json",
                    "filename": log_dir / "sentinel-backend.log",
                    "maxBytes": 10485760,  # 10MB
                    "backupCount": 5,
                },
                "error_file": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "level": "ERROR",
                    "formatter": "json",
                    "filename": log_dir / "sentinel-backend-errors.log",
                    "maxBytes": 10485760,  # 10MB
                    "backupCount": 5,
                }
            },
            "loggers": {
                "": {  # Root logger
                    "level": settings.LOG_LEVEL,
                    "handlers": ["console", "file", "error_file"],
                },
                "uvicorn": {
                    "level": "INFO",
                    "handlers": ["console", "file"],
                    "propagate": False,
                },
                "sqlalchemy.engine": {
                    "level": "WARNING",
                    "handlers": ["console", "file"],
                    "propagate": False,
                }
            }
        }
    else:
        # Development: Simple format to console
        return {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "simple": {
                    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
                },
                "detailed": {
                    "format": "%(asctime)s - %(name)s - %(levelname)s - %(module)s:%(funcName)s:%(lineno)d - %(message)s"
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "level": settings.LOG_LEVEL,
                    "formatter": "detailed",
                    "stream": sys.stdout,
                },
                "file": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "level": "DEBUG",
                    "formatter": "detailed",
                    "filename": log_dir / "sentinel-backend-dev.log",
                    "maxBytes": 5242880,  # 5MB
                    "backupCount": 3,
                }
            },
            "loggers": {
                "": {  # Root logger
                    "level": settings.LOG_LEVEL,
                    "handlers": ["console", "file"],
                },
                "uvicorn": {
                    "level": "INFO",
                    "handlers": ["console"],
                    "propagate": False,
                },
                "sqlalchemy.engine": {
                    "level": "INFO" if settings.DATABASE_ECHO else "WARNING",
                    "handlers": ["console"],
                    "propagate": False,
                }
            }
        }


def setup_logging(name: str = None) -> logging.Logger:
    """
    Setup logging configuration
    
    Args:
        name: Logger name (usually __name__)
        
    Returns:
        logging.Logger: Configured logger
    """
    config = get_logging_config()
    logging.config.dictConfig(config)
    
    logger = logging.getLogger(name)
    logger.info(f"Logging initialized for {name or 'root'}")
    
    return logger


# Context logging helpers
class LogContext:
    """Context manager for adding context to log records"""
    
    def __init__(self, **context):
        self.context = context
        self.old_factory = logging.getLogRecordFactory()
    
    def __enter__(self):
        def record_factory(*args, **kwargs):
            record = self.old_factory(*args, **kwargs)
            for key, value in self.context.items():
                setattr(record, key, value)
            return record
        
        logging.setLogRecordFactory(record_factory)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        logging.setLogRecordFactory(self.old_factory)


def log_with_context(**context):
    """Decorator to add context to all log messages in a function"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            with LogContext(**context):
                return func(*args, **kwargs)
        return wrapper
    return decorator


# Performance logging
class PerformanceLogger:
    """Helper for logging performance metrics"""
    
    def __init__(self, logger: logging.Logger):
        self.logger = logger
    
    def log_request_time(self, endpoint: str, method: str, duration: float, status_code: int):
        """Log API request performance"""
        self.logger.info(
            f"API Request: {method} {endpoint} - {status_code} - {duration:.3f}s",
            extra={
                "endpoint": endpoint,
                "method": method,
                "duration": duration,
                "status_code": status_code,
                "type": "api_request"
            }
        )
    
    def log_database_query(self, query_type: str, duration: float, record_count: int = None):
        """Log database query performance"""
        extra = {
            "query_type": query_type,
            "duration": duration,
            "type": "database_query"
        }
        if record_count is not None:
            extra["record_count"] = record_count
        
        self.logger.info(
            f"Database Query: {query_type} - {duration:.3f}s" + 
            (f" - {record_count} records" if record_count else ""),
            extra=extra
        )
    
    def log_analysis_time(self, scan_id: str, contract_address: str, duration: float, finding_count: int):
        """Log analysis performance"""
        self.logger.info(
            f"Analysis Complete: {contract_address} - {duration:.3f}s - {finding_count} findings",
            extra={
                "scan_id": scan_id,
                "contract_address": contract_address,
                "duration": duration,
                "finding_count": finding_count,
                "type": "analysis_performance"
            }
        )