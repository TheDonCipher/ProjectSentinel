# Project Sentinel - Deployment Guide

This guide covers the deployment of Project Sentinel for development, staging, and production environments.

## 🚀 Quick Start

### Prerequisites

- **Docker & Docker Compose** (for Docker deployment)
- **Kubernetes cluster** (for K8s deployment)
- **Domain name** (for production)
- **SSL certificates** (for HTTPS)
- **Blockchain RPC endpoint** (Alchemy, Infura, etc.)

### Environment Setup

1. **Copy environment template:**
```bash
cp .env.production .env
```

2. **Configure environment variables:**
```bash
# Required: Update these values
SECRET_KEY=your-super-secure-secret-key-min-32-chars
POSTGRES_PASSWORD=your-secure-postgres-password
REDIS_PASSWORD=your-secure-redis-password
RABBITMQ_PASSWORD=your-secure-rabbitmq-password
RPC_URL=https://eth-mainnet.g.alchemy.com/v2/your-api-key

# Optional: Domain configuration
DOMAIN=sentinel.yourdomain.com
FRONTEND_API_URL=https://api.sentinel.yourdomain.com/api/v1
```

### Deployment Options

#### Option 1: Docker Compose (Recommended for Single Server)

```bash
# Production deployment
./scripts/deploy.sh -t docker-compose -e production

# Development deployment
./scripts/deploy.sh -t docker-compose -e development
```

#### Option 2: Kubernetes (Recommended for Scale)

```bash
# Production deployment to K8s
./scripts/deploy.sh -t kubernetes -e production
```

## 📋 Deployment Architecture

### Docker Compose Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Nginx Proxy   │    │   Frontend      │    │   Backend API   │
│   (Port 80/443) │────│   (React App)   │────│   (FastAPI)     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         │              ┌─────────────────┐    ┌─────────────────┐
         │              │ Data Acquisition│    │ Analysis Engine │
         │              │   (Monitor)     │    │  (Vulnerability)│
         │              └─────────────────┘    └─────────────────┘
         │                       │                       │
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   PostgreSQL    │    │     Redis       │    │    RabbitMQ     │
│   (Database)    │    │    (Cache)      │    │ (Message Queue) │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

### Service Responsibilities

| Service | Purpose | Ports | Dependencies |
|---------|---------|-------|--------------|
| **Nginx** | Reverse proxy, SSL termination, load balancing | 80, 443 | Frontend, Backend |
| **Frontend** | React dashboard UI | 3000 | Backend API |
| **Backend** | FastAPI REST API, authentication | 8000 | PostgreSQL, Redis, RabbitMQ |
| **Data Acquisition** | Blockchain monitoring, contract discovery | - | RabbitMQ, Redis |
| **Analysis Engine** | Vulnerability analysis (SAST/DAST/Pattern) | - | PostgreSQL, RabbitMQ, Backend |
| **PostgreSQL** | Primary database | 5432 | - |
| **Redis** | Caching, session storage | 6379 | - |
| **RabbitMQ** | Message queue for analysis jobs | 5672, 15672 | - |

## 🔧 Configuration

### Environment Variables

#### Security (Required)
```bash
SECRET_KEY=                    # JWT signing key (32+ chars)
POSTGRES_PASSWORD=             # Database password
REDIS_PASSWORD=               # Redis password
RABBITMQ_PASSWORD=            # RabbitMQ password
```

#### Blockchain (Required)
```bash
RPC_URL=                      # Ethereum RPC endpoint
CHAIN_ID=1                    # Chain to monitor (1=Mainnet, 11155111=Sepolia)
START_BLOCK=latest            # Starting block for monitoring
```

#### Scaling
```bash
MAX_WORKERS=4                 # Backend worker processes
MAX_ANALYSIS_WORKERS=2        # Analysis engine workers
ANALYSIS_TIMEOUT=600          # Analysis timeout (seconds)
```

#### Monitoring
```bash
GRAFANA_PASSWORD=             # Grafana admin password
PROMETHEUS_RETENTION=30d      # Metrics retention period
```

### SSL/HTTPS Configuration

1. **Obtain SSL certificates:**
```bash
# Using Certbot (Let's Encrypt)
certbot certonly --standalone -d sentinel.yourdomain.com
```

2. **Copy certificates:**
```bash
mkdir -p nginx/ssl
cp /etc/letsencrypt/live/sentinel.yourdomain.com/fullchain.pem nginx/ssl/
cp /etc/letsencrypt/live/sentinel.yourdomain.com/privkey.pem nginx/ssl/
```

3. **Update nginx configuration:**
```nginx
# Uncomment SSL sections in nginx/nginx.conf
ssl_certificate /etc/nginx/ssl/fullchain.pem;
ssl_certificate_key /etc/nginx/ssl/privkey.pem;
```

## 🏗️ Production Deployment

### 1. Server Requirements

**Minimum Requirements:**
- CPU: 4 cores
- RAM: 16GB
- Storage: 100GB SSD
- Network: 1Gbps

**Recommended for Production:**
- CPU: 8 cores
- RAM: 32GB
- Storage: 500GB SSD
- Network: 1Gbps+

### 2. Pre-deployment Checklist

- [ ] Server provisioned with Docker/K8s
- [ ] Domain name configured
- [ ] SSL certificates obtained
- [ ] Environment variables configured
- [ ] Blockchain RPC endpoint ready
- [ ] Monitoring/alerting configured

### 3. Deployment Steps

```bash
# 1. Clone repository
git clone https://github.com/yourorg/project-sentinel.git
cd project-sentinel

# 2. Configure environment
cp .env.production .env
vim .env  # Update all required variables

# 3. Deploy
./scripts/deploy.sh -t docker-compose -e production

# 4. Verify deployment
./scripts/integration-test.sh

# 5. Setup monitoring
# Access Grafana at https://monitoring.yourdomain.com
```

### 4. Post-deployment Tasks

```bash
# Create first admin user
docker-compose exec backend python -c "
from app.core.auth import create_user
from app.core.database import SessionLocal
db = SessionLocal()
user, api_key = create_user(db, 'admin@yourdomain.com')
print(f'API Key: {api_key}')
db.close()
"

# Setup automated backups
crontab -e
# Add: 0 2 * * * /path/to/project-sentinel/scripts/backup.sh
```

## 🔄 Maintenance

### Daily Operations

```bash
# Check service status
docker-compose ps

# View logs
docker-compose logs -f backend
docker-compose logs -f analysis_engine

# Monitor resources
docker stats
```

### Backup & Recovery

```bash
# Create backup
./scripts/backup.sh

# Restore from backup
gunzip backups/postgres_backup_YYYYMMDD_HHMMSS.sql.gz
docker-compose exec -T postgres psql -U sentinel_user -d sentinel_db < backups/postgres_backup_YYYYMMDD_HHMMSS.sql
```

### Updates

```bash
# Pull latest images
docker-compose pull

# Update services
docker-compose up -d

# Run migrations
docker-compose exec backend alembic upgrade head
```

## 📊 Monitoring

### Health Checks

- **API Health**: `https://yourdomain.com/health`
- **Database**: PostgreSQL connection monitoring
- **Queue**: RabbitMQ queue length monitoring
- **Analysis**: Scan completion rates

### Grafana Dashboards

Access Grafana at `https://monitoring.yourdomain.com`:

1. **System Overview**: CPU, memory, disk usage
2. **API Metrics**: Request rates, response times, error rates
3. **Analysis Performance**: Scan times, vulnerability detection rates
4. **Infrastructure**: Database connections, queue depths

### Alerts

Configure alerts for:

- Service downtime
- High error rates
- Long analysis times
- Resource exhaustion
- Queue backlog

## 🐛 Troubleshooting

### Common Issues

#### Services Not Starting

```bash
# Check logs
docker-compose logs [service_name]

# Check resource usage
docker stats

# Restart services
docker-compose restart [service_name]
```

#### Database Connection Issues

```bash
# Check PostgreSQL logs
docker-compose logs postgres

# Test connection
docker-compose exec postgres psql -U sentinel_user -d sentinel_db -c "SELECT 1;"
```

#### Analysis Engine Not Processing

```bash
# Check queue status
docker-compose exec rabbitmq rabbitmqctl list_queues

# Check analysis engine logs
docker-compose logs analysis_engine

# Restart analysis engine
docker-compose restart analysis_engine
```

#### Frontend Not Loading

```bash
# Check nginx logs
docker-compose logs nginx

# Check backend API
curl http://localhost:8000/health

# Rebuild frontend
docker-compose build frontend
docker-compose up -d frontend
```

### Performance Tuning

#### Database Optimization

```sql
-- Monitor slow queries
SELECT query, mean_time, calls 
FROM pg_stat_statements 
ORDER BY mean_time DESC LIMIT 10;

-- Index optimization
CREATE INDEX CONCURRENTLY idx_findings_severity ON findings(severity);
CREATE INDEX CONCURRENTLY idx_scans_status ON scans(status);
```

#### Analysis Engine Scaling

```bash
# Scale analysis workers
docker-compose up -d --scale analysis_engine=4

# Monitor resource usage
docker stats sentinel_analysis_engine*
```

## 🔒 Security

### Security Checklist

- [ ] All default passwords changed
- [ ] SSL/TLS enabled with strong ciphers
- [ ] Network access restricted (firewall)
- [ ] Regular security updates applied
- [ ] Backup encryption enabled
- [ ] Access logs monitored

### Security Headers

Nginx automatically adds security headers:

```
X-Frame-Options: SAMEORIGIN
X-Content-Type-Options: nosniff
X-XSS-Protection: 1; mode=block
Strict-Transport-Security: max-age=31536000
```

### Access Control

- API access via bearer tokens only
- Rate limiting on API endpoints
- Network isolation via Docker networks
- Database access restricted to application

## 📞 Support

### Getting Help

1. **Documentation**: Check this guide and API docs
2. **Logs**: Review service logs for errors
3. **Monitoring**: Check Grafana dashboards
4. **Integration Test**: Run `./scripts/integration-test.sh`

### Useful Commands

```bash
# View all services
docker-compose ps

# Follow logs
docker-compose logs -f --tail=100

# Execute commands in containers
docker-compose exec backend bash
docker-compose exec postgres psql -U sentinel_user -d sentinel_db

# Clean up resources
docker-compose down -v  # WARNING: Removes data volumes
docker system prune -a  # Clean unused images/containers
```