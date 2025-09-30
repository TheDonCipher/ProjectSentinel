"""
Metrics Collector Module
Handles metrics collection and reporting for monitoring and observability
"""

import time
import threading
from typing import Dict, Any, Optional, List, Callable
from collections import defaultdict, deque
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import json
import statistics
from contextlib import contextmanager
import functools
import logging
import os

try:
    from prometheus_client import Counter, Gauge, Histogram, Summary, CollectorRegistry, generate_latest
    from prometheus_client import start_http_server
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False


logger = logging.getLogger(__name__)


class MetricType(Enum):
    """Types of metrics"""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"
    TIMER = "timer"


@dataclass
class MetricValue:
    """Container for metric values with metadata"""
    value: float
    timestamp: float = field(default_factory=time.time)
    labels: Dict[str, str] = field(default_factory=dict)

    def age_seconds(self) -> float:
        """Get age of metric in seconds"""
        return time.time() - self.timestamp


@dataclass
class MetricDefinition:
    """Definition of a metric"""
    name: str
    type: MetricType
    description: str
    labels: List[str] = field(default_factory=list)
    buckets: Optional[List[float]] = None  # For histograms
    max_age: Optional[float] = None  # Max age in seconds before expiry


class InMemoryMetricsStore:
    """In-memory storage for metrics when Prometheus is not available"""

    def __init__(self, max_history: int = 1000):
        self.max_history = max_history
        self.metrics: Dict[str, deque] = defaultdict(lambda: deque(maxlen=max_history))
        self.current_values: Dict[str, float] = {}
        self.lock = threading.RLock()

    def add_metric(self, name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Add a metric value"""
        with self.lock:
            metric_key = self._get_metric_key(name, labels)
            metric_value = MetricValue(value=value, labels=labels or {})
            self.metrics[metric_key].append(metric_value)
            self.current_values[metric_key] = value

    def get_current(self, name: str, labels: Optional[Dict[str, str]] = None) -> Optional[float]:
        """Get current value of a metric"""
        with self.lock:
            metric_key = self._get_metric_key(name, labels)
            return self.current_values.get(metric_key)

    def get_history(self, name: str, labels: Optional[Dict[str, str]] = None,
                    max_age: Optional[float] = None) -> List[MetricValue]:
        """Get history of metric values"""
        with self.lock:
            metric_key = self._get_metric_key(name, labels)
            values = list(self.metrics.get(metric_key, []))

            if max_age:
                cutoff_time = time.time() - max_age
                values = [v for v in values if v.timestamp >= cutoff_time]

            return values

    def get_statistics(self, name: str, labels: Optional[Dict[str, str]] = None,
                       window_seconds: float = 300) -> Dict[str, float]:
        """Get statistics for a metric over a time window"""
        values = self.get_history(name, labels, max_age=window_seconds)

        if not values:
            return {}

        numeric_values = [v.value for v in values]

        return {
            'count': len(numeric_values),
            'sum': sum(numeric_values),
            'mean': statistics.mean(numeric_values) if numeric_values else 0,
            'min': min(numeric_values) if numeric_values else 0,
            'max': max(numeric_values) if numeric_values else 0,
            'stddev': statistics.stdev(numeric_values) if len(numeric_values) > 1 else 0
        }

    def clear(self):
        """Clear all metrics"""
        with self.lock:
            self.metrics.clear()
            self.current_values.clear()

    def _get_metric_key(self, name: str, labels: Optional[Dict[str, str]] = None) -> str:
        """Generate unique key for metric with labels"""
        if not labels:
            return name

        label_str = ','.join(f"{k}={v}" for k, v in sorted(labels.items()))
        return f"{name}{{{label_str}}}"


class MetricsCollector:
    """
    Main metrics collector class
    Supports both Prometheus and in-memory metrics
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        """Singleton pattern"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self._initialized = True
        self.enabled = os.getenv('METRICS_ENABLED', 'true').lower() == 'true'
        self.prometheus_enabled = PROMETHEUS_AVAILABLE and self.enabled
        self.metrics_port = int(os.getenv('METRICS_PORT', '9090'))

        # Metric definitions
        self.definitions: Dict[str, MetricDefinition] = {}

        # Prometheus metrics
        if self.prometheus_enabled:
            self.registry = CollectorRegistry()
            self.prometheus_metrics: Dict[str, Any] = {}
            self._start_prometheus_server()

        # In-memory metrics (always enabled for local stats)
        self.in_memory = InMemoryMetricsStore()

        # Timing contexts
        self.timers: Dict[str, float] = {}

        # Register default metrics
        self._register_default_metrics()

        logger.info(f"Metrics collector initialized (Prometheus: {self.prometheus_enabled})")

    def _register_default_metrics(self):
        """Register default system metrics"""
        # Service health metrics
        self.register('service.up', MetricType.GAUGE, 'Service status (1=up, 0=down)')
        self.register('service.start_time', MetricType.GAUGE, 'Service start timestamp')

        # Error metrics
        self.register('errors.total', MetricType.COUNTER, 'Total number of errors')

        # Performance metrics
        self.register('processing.duration', MetricType.HISTOGRAM,
                     'Processing duration in seconds',
                     buckets=[0.1, 0.5, 1.0, 2.5, 5.0, 10.0])

    def _start_prometheus_server(self):
        """Start Prometheus metrics server"""
        if not self.prometheus_enabled:
            return

        try:
            start_http_server(self.metrics_port, registry=self.registry)
            logger.info(f"Prometheus metrics server started on port {self.metrics_port}")
        except Exception as e:
            logger.error(f"Failed to start Prometheus server: {e}")
            self.prometheus_enabled = False

    def register(self, name: str, metric_type: MetricType, description: str,
                 labels: Optional[List[str]] = None,
                 buckets: Optional[List[float]] = None):
        """Register a new metric"""
        if not self.enabled:
            return

        # Store definition
        self.definitions[name] = MetricDefinition(
            name=name,
            type=metric_type,
            description=description,
            labels=labels or [],
            buckets=buckets
        )

        # Create Prometheus metric
        if self.prometheus_enabled:
            try:
                if metric_type == MetricType.COUNTER:
                    metric = Counter(name.replace('.', '_'), description,
                                   labels or [], registry=self.registry)
                elif metric_type == MetricType.GAUGE:
                    metric = Gauge(name.replace('.', '_'), description,
                                 labels or [], registry=self.registry)
                elif metric_type == MetricType.HISTOGRAM:
                    metric = Histogram(name.replace('.', '_'), description,
                                     labels or [], buckets=buckets or [0.1, 0.5, 1.0, 5.0],
                                     registry=self.registry)
                elif metric_type == MetricType.SUMMARY:
                    metric = Summary(name.replace('.', '_'), description,
                                   labels or [], registry=self.registry)
                else:
                    logger.warning(f"Unknown metric type: {metric_type}")
                    return

                self.prometheus_metrics[name] = metric

            except Exception as e:
                logger.error(f"Failed to register Prometheus metric {name}: {e}")

    def increment(self, name: str, value: float = 1, labels: Optional[Dict[str, str]] = None):
        """Increment a counter metric"""
        if not self.enabled:
            return

        # Update in-memory
        current = self.in_memory.get_current(name, labels) or 0
        self.in_memory.add_metric(name, current + value, labels)

        # Update Prometheus
        if self.prometheus_enabled and name in self.prometheus_metrics:
            try:
                metric = self.prometheus_metrics[name]
                if labels:
                    metric.labels(**labels).inc(value)
                else:
                    metric.inc(value)
            except Exception as e:
                logger.error(f"Failed to increment Prometheus metric {name}: {e}")

    def gauge(self, name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Set a gauge metric"""
        if not self.enabled:
            return

        # Update in-memory
        self.in_memory.add_metric(name, value, labels)

        # Update Prometheus
        if self.prometheus_enabled and name in self.prometheus_metrics:
            try:
                metric = self.prometheus_metrics[name]
                if labels:
                    metric.labels(**labels).set(value)
                else:
                    metric.set(value)
            except Exception as e:
                logger.error(f"Failed to set Prometheus gauge {name}: {e}")

    def observe(self, name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Observe a value for histogram/summary metric"""
        if not self.enabled:
            return

        # Update in-memory
        self.in_memory.add_metric(name, value, labels)

        # Update Prometheus
        if self.prometheus_enabled and name in self.prometheus_metrics:
            try:
                metric = self.prometheus_metrics[name]
                if labels:
                    metric.labels(**labels).observe(value)
                else:
                    metric.observe(value)
            except Exception as e:
                logger.error(f"Failed to observe Prometheus metric {name}: {e}")

    @contextmanager
    def timer(self, name: str, labels: Optional[Dict[str, str]] = None):
        """Context manager for timing operations"""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            self.observe(name, duration, labels)

    def time(self, name: str):
        """Decorator for timing functions"""
        def decorator(func):
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                with self.timer(name):
                    return func(*args, **kwargs)
            return wrapper
        return decorator

    def get_statistics(self, name: str, window_seconds: float = 300) -> Dict[str, Any]:
        """Get statistics for a metric"""
        stats = self.in_memory.get_statistics(name, window_seconds=window_seconds)

        # Add metric definition info
        if name in self.definitions:
            stats['type'] = self.definitions[name].type.value
            stats['description'] = self.definitions[name].description

        return stats

    def get_all_metrics(self) -> Dict[str, Any]:
        """Get all current metric values"""
        metrics = {}

        for name in self.definitions:
            current = self.in_memory.get_current(name)
            if current is not None:
                metrics[name] = {
                    'value': current,
                    'type': self.definitions[name].type.value,
                    'description': self.definitions[name].description
                }

        return metrics

    def export_prometheus(self) -> bytes:
        """Export metrics in Prometheus format"""
        if self.prometheus_enabled:
            return generate_latest(self.registry)
        return b""

    def export_json(self) -> str:
        """Export metrics as JSON"""
        metrics = self.get_all_metrics()

        # Add metadata
        export_data = {
            'timestamp': datetime.utcnow().isoformat(),
            'service': 'data_acquisition',
            'metrics': metrics,
            'statistics': {
                name: self.get_statistics(name)
                for name in self.definitions
            }
        }

        return json.dumps(export_data, indent=2)

    def health_check(self) -> bool:
        """Check if metrics collector is healthy"""
        try:
            # Test in-memory store
            test_name = '_health_check_test'
            self.increment(test_name)
            value = self.in_memory.get_current(test_name)

            return value is not None

        except Exception as e:
            logger.error(f"Metrics health check failed: {e}")
            return False

    def reset(self):
        """Reset all metrics (use with caution)"""
        self.in_memory.clear()

        if self.prometheus_enabled:
            # Note: Prometheus metrics don't support reset generally
            # This would require recreating the registry
            logger.warning("Prometheus metrics reset not implemented")


# Global metrics instance
_metrics = None


def get_metrics() -> MetricsCollector:
    """Get or create the global metrics collector instance"""
    global _metrics
    if _metrics is None:
        _metrics = MetricsCollector()
    return _metrics


# Convenience functions for direct metric operations
def increment(name: str, value: float = 1, labels: Optional[Dict[str, str]] = None):
    """Increment a counter metric"""
    get_metrics().increment(name, value, labels)


def gauge(name: str, value: float, labels: Optional[Dict[str, str]] = None):
    """Set a gauge metric"""
    get_metrics().gauge(name, value, labels)


def observe(name: str, value: float, labels: Optional[Dict[str, str]] = None):
    """Observe a value for histogram/summary"""
    get_metrics().observe(name, value, labels)


def timer(name: str, labels: Optional[Dict[str, str]] = None):
    """Timer context manager"""
    return get_metrics().timer(name, labels)


def timed(name: str):
    """Decorator for timing functions"""
    return get_metrics().time(name)
