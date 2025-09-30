# Data Acquisition Service Dockerfile
# Python 3.10 base image for blockchain monitoring service

FROM python:3.10-slim-bullseye

# Set build arguments
ARG BUILD_DATE
ARG VERSION=1.0.0
ARG ENVIRONMENT=production

# Set labels
LABEL maintainer="Project Sentinel Team"
LABEL version="${VERSION}"
LABEL build_date="${BUILD_DATE}"
LABEL description="Project Sentinel - Data Acquisition Service for blockchain monitoring"

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DEBIAN_FRONTEND=noninteractive \
    ENVIRONMENT=${ENVIRONMENT} \
    SERVICE_NAME=data_acquisition

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    curl \
    ca-certificates \
    libssl-dev \
    libffi-dev \
    libpq-dev \
    gcc \
    g++ \
    make \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN groupadd -r sentinel && \
    useradd -r -g sentinel -d /app -s /sbin/nologin sentinel

# Copy requirements first for better caching
COPY requirements.txt /app/

# Install Python dependencies
RUN pip install --upgrade pip setuptools wheel && \
    pip install -r requirements.txt

# Create necessary directories
RUN mkdir -p /app/logs /app/data /app/failed_messages && \
    chown -R sentinel:sentinel /app

# Copy application code
COPY --chown=sentinel:sentinel . /app/

# Create volume mount points
VOLUME ["/app/logs", "/app/data"]

# Health check configuration
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import sys; sys.path.insert(0, '/app'); from blockchain_monitor import BlockchainMonitor; from config import settings; import asyncio; monitor = BlockchainMonitor(); sys.exit(0 if monitor.web3.is_connected() else 1)" || exit 1

# Switch to non-root user
USER sentinel

# Expose metrics port
EXPOSE 9090

# Default command
ENTRYPOINT ["python", "-u"]
CMD ["main.py"]

# Build arguments for runtime configuration
# These can be overridden at runtime using environment variables
ENV LOG_LEVEL=INFO \
    RPC_URL="" \
    CHAIN_ID=1 \
    START_BLOCK="latest" \
    RABBITMQ_URL="amqp://guest:guest@rabbitmq:5672/" \
    REDIS_URL="redis://redis:6379/0" \
    METRICS_ENABLED="true" \
    METRICS_PORT=9090 \
    ENABLE_REAL_TIME_MONITORING="true" \
    ENABLE_HISTORICAL_SCANNING="false"
