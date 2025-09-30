# Project Sentinel 🛡️

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/docker-%230db7ed.svg?logo=docker&logoColor=white)](https://www.docker.com/)
[![TypeScript](https://img.shields.io/badge/typescript-%23007ACC.svg?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/react-%2320232a.svg?logo=react&logoColor=%2361DAFB)](https://reactjs.org/)

## 🎯 Project Mission

**Project Sentinel** is a comprehensive blockchain-wide smart contract vulnerability scanner that systematically identifies security vulnerabilities across entire blockchains. It provides actionable security insights to developers, auditors, and security teams, fostering a more secure Web3 ecosystem.

## 🌟 Key Features

- **🔍 Real-time Monitoring**: Continuously monitors blockchain for new smart contract deployments
- **📊 Hybrid Analysis Engine**: Combines Static (SAST) and Dynamic (DAST) analysis for comprehensive vulnerability detection
- **🚀 High Performance**: Scalable architecture capable of processing entire blockchains
- **📈 Interactive Dashboard**: Web-based UI for viewing scan results and vulnerability insights
- **🔌 REST API**: Programmatic access for CI/CD integration and automation
- **📚 Knowledge Base**: Built-in vulnerability documentation with remediation guidance

## 🏗️ System Architecture

Project Sentinel is built with a modular 4-layer pipeline architecture:

```
┌─────────────────────────────────────────────────────────┐
│                   Frontend Dashboard                     │
│                 (React + TypeScript + Vite)              │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│                   Backend API                           │
│              (FastAPI + PostgreSQL)                     │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│                 Analysis Engine                         │
│        (Slither + Mythril + Pattern Matching)           │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│              Data Acquisition Layer                     │
│            (Blockchain Monitor + RabbitMQ)              │
└─────────────────────────────────────────────────────────┘
```

### Components

1. **Data Acquisition Layer**: Monitors blockchain for new contracts and fetches bytecode
2. **Decompilation & IR Layer**: Converts bytecode to analyzable representations
3. **Analysis Engine**: Hybrid SAST/DAST vulnerability detection
4. **Reporting & UI Layer**: Stores findings and provides dashboard/API access

## 📋 Tech Stack

| Component | Technology |
|-----------|------------|
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS |
| **Backend** | Python 3.10+, FastAPI, SQLAlchemy |
| **Database** | PostgreSQL 15 |
| **Message Queue** | RabbitMQ |
| **Cache** | Redis |
| **Blockchain** | Web3.py, Ethers.js |
| **Analysis Tools** | Slither, Mythril |
| **Containerization** | Docker, Docker Compose |

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.10+
- Node.js 18+ & npm
- Git

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/your-org/ProjectSentinel.git
cd ProjectSentinel
```

2. **Set up environment variables**
```bash
cp .env.template .env
# Edit .env with your configuration (RPC URLs, API keys, etc.)
```

3. **Start services with Docker Compose**
```bash
docker-compose up -d
```

4. **Verify services are running**
```bash
docker-compose ps
```

The following services should be running:
- Backend API: http://localhost:8000
- Frontend Dashboard: http://localhost:5173
- RabbitMQ Management: http://localhost:15672
- pgAdmin: http://localhost:5050 (optional)

### Manual Setup (Development)

#### Backend Setup
```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run database migrations
cd backend
alembic upgrade head

# Start FastAPI server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

#### Data Acquisition Service
```bash
cd services/data_acquisition
python main.py --chain-id 1 --mode realtime
```

#### Analysis Engine
```bash
cd services/analysis_engine
python main.py
```

#### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

## 🔧 Configuration

### Environment Variables

Key environment variables to configure:

```env
# Blockchain RPC
RPC_URL=https://eth-mainnet.g.alchemy.com/v2/your-api-key
CHAIN_ID=1

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/sentinel_db

# Message Queue
RABBITMQ_URL=amqp://guest:guest@localhost:5672/

# Redis
REDIS_URL=redis://localhost:6379/0

# API Configuration
JWT_SECRET_KEY=your-secret-key
API_KEY_LENGTH=32
```

See `.env.template` for complete configuration options.

## 📖 API Documentation

### REST API Endpoints

Once the backend is running, access the interactive API documentation:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Key Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/scans` | Initiate new scan |
| GET | `/api/v1/scans/{scan_id}` | Get scan status/results |
| GET | `/api/v1/contracts/{chain_id}/{address}/report` | Get contract report |
| GET | `/api/v1/vulnerabilities/{vuln_id}` | Get vulnerability details |

### Authentication

All API endpoints require Bearer token authentication:
```http
Authorization: Bearer <your-api-key>
```

## 🧪 Vulnerability Detection

Project Sentinel detects the following vulnerability types:

### Core Vulnerabilities (Phase 1)
- **Re-entrancy (SWC-107)**: External calls before state updates
- **Integer Overflow/Underflow (SWC-101)**: Arithmetic without checks
- **Unchecked External Calls (SWC-104)**: Ignored call return values

### Additional Detections (Phase 2+)
- Access Control Issues
- Denial of Service patterns
- Bad Randomness
- Front-Running vulnerabilities
- Time Manipulation
- Uninitialized Storage Pointers

## 🧪 Testing

### Run Unit Tests
```bash
# Backend tests
cd backend
pytest tests/ -v --cov=app

# Data Acquisition tests
cd services/data_acquisition
pytest tests/ -v
```

### Run Integration Tests
```bash
docker-compose -f docker-compose.test.yml up --abort-on-container-exit
```

### Test Coverage Requirements
- Unit Tests: 80%+ coverage
- Integration Tests: End-to-end pipeline testing
- Performance Tests: 100+ contracts/hour throughput

## 📊 Monitoring & Metrics

### Prometheus Metrics
Access metrics at http://localhost:9090

Key metrics:
- `blockchain.blocks.processed`: Total blocks processed
- `blockchain.contracts.discovered`: Contracts found
- `analysis.vulnerabilities.detected`: Vulnerabilities detected
- `api.requests.total`: API request count

### Health Checks
- Backend: http://localhost:8000/health
- Data Acquisition: http://localhost:9090/health

## 🚢 Deployment

### Production Deployment with Docker

1. **Build production images**
```bash
docker-compose -f docker-compose.prod.yml build
```

2. **Deploy with orchestration**
```bash
# Using Docker Swarm
docker stack deploy -c docker-compose.prod.yml sentinel

# Or using Kubernetes
kubectl apply -f k8s/
```

### Scaling Considerations

- **Horizontal Scaling**: Analysis Engine workers can be scaled based on queue size
- **Database**: Consider read replicas for high query load
- **Caching**: Redis cluster for distributed caching
- **Load Balancing**: Nginx/HAProxy for API load distribution

## 🤝 Contributing

We welcome contributions! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

### Development Workflow

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Code Style

- **Python**: Black, isort, flake8
- **TypeScript**: ESLint, Prettier
- **Commits**: Conventional Commits specification

## 📚 Documentation

- [Architecture Overview](docs/ProjectSentinel_ProjectOverview.txt)
- [Requirements Specification](docs/ProjectSentinel_Requirements.txt)
- [Analysis Engine Spec](docs/ProjectSentinel_AnalysisEngineSpec.txt)
- [Data Acquisition Spec](docs/ProjectSentinel_DataAcquisitionSpecs.txt)
- [API Documentation](docs/ProjectSentinel_ReportingUISpec.txt)
- [Implementation Guide](docs/ProjectSentinel_ImplementationGuide.txt)

## 🔐 Security

### Security Considerations

- Never store private keys or sensitive data
- Rate limiting on all public endpoints
- Input validation against malicious bytecode
- Secure database connections
- Container security scanning

### Reporting Security Issues

Please report security vulnerabilities to security@projectsentinel.io

## 📄 License

This project is licensed under the MIT License - see [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- [Slither](https://github.com/crytic/slither) - Static analysis framework
- [Mythril](https://github.com/ConsenSys/mythril) - Security analysis tool
- [Web3.py](https://github.com/ethereum/web3.py) - Ethereum Python library
- [OpenZeppelin](https://www.openzeppelin.com/) - Security patterns reference

## 📬 Contact

- **Website**: https://projectsentinel.io
- **Email**: team@projectsentinel.io
- **Discord**: [Join our community](https://discord.gg/projectsentinel)
- **Twitter**: [@ProjectSentinel](https://twitter.com/projectsentinel)

## 🚦 Project Status

Current Phase: **Phase 1 - Foundation (Data Acquisition)** ✅

- [x] Data Acquisition Module
- [x] Message Queue Integration
- [x] Docker Configuration
- [ ] Analysis Engine (In Progress)
- [ ] Backend API
- [ ] Frontend Dashboard
- [ ] End-to-End Integration

---

<p align="center">
  Built with ❤️ for a more secure Web3 ecosystem
</p>