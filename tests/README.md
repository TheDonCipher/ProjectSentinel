# Project Sentinel - Comprehensive Test Suite

## Overview

This directory contains comprehensive testing for Project Sentinel, including unit tests, integration tests, and end-to-end automation.

## Test Structure

```
tests/
├── unit/                   # Unit tests for individual components
│   ├── analysis_engine/    # Analysis engine unit tests
│   ├── backend/           # Backend API unit tests
│   └── frontend/          # Frontend component tests
├── integration/           # Integration tests between components
│   ├── queue_integration/ # Message queue integration tests
│   ├── api_integration/   # Backend API integration tests
│   └── database/          # Database integration tests
├── e2e/                   # End-to-end automation tests
│   ├── full_pipeline/     # Complete pipeline tests
│   ├── performance/       # Performance and load tests
│   └── security/          # Security testing
├── fixtures/              # Test data and fixtures
├── utils/                 # Test utilities and helpers
└── conftest.py           # Pytest configuration
```

## Test Categories

### 1. Unit Tests
- **Analysis Engine**: Individual detector testing
- **Backend API**: Endpoint and service testing
- **Database**: Model and query testing
- **Message Queue**: Publisher and consumer testing

### 2. Integration Tests
- **Queue Integration**: RabbitMQ message flow
- **API Integration**: Backend API with database
- **Cross-Service**: Service-to-service communication

### 3. End-to-End Tests
- **Full Pipeline**: Complete vulnerability detection flow
- **Performance**: Load testing and benchmarks
- **Security**: Authentication and authorization
- **Regression**: Automated regression testing

## Running Tests

### Quick Test Run
```bash
# Run all tests
pytest

# Run specific category
pytest tests/unit/
pytest tests/integration/
pytest tests/e2e/

# Run with coverage
pytest --cov=. --cov-report=html
```

### Detailed Test Configuration
```bash
# Run with verbose output
pytest -v

# Run specific test file
pytest tests/unit/analysis_engine/test_detectors.py

# Run with specific markers
pytest -m "not slow"  # Skip slow tests
pytest -m "e2e"       # Only E2E tests
```

## Test Environment Setup

### Dependencies
```bash
pip install pytest pytest-asyncio pytest-cov pytest-mock requests-mock
```

### Configuration
Tests use environment-specific configurations and mock external dependencies when needed.

## Continuous Integration

This test suite is designed to work with CI/CD pipelines:
- GitHub Actions
- GitLab CI
- Jenkins
- Docker-based testing

## Test Data

Test fixtures include:
- Sample smart contract bytecode
- Vulnerability test cases
- API request/response examples
- Database test data