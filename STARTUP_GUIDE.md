# 🚀 PROJECT SENTINEL - STARTUP GUIDE

## **Complete Automated Startup Scripts**

Project Sentinel now includes comprehensive startup scripts to automatically set up and run the entire platform with a single command.

---

## 📋 **AVAILABLE STARTUP SCRIPTS**

### **1. 🎯 Full Production Startup** (Recommended)
```bash
./start_project_sentinel.sh
```
**What it does:**
- ✅ Checks all prerequisites and dependencies
- ✅ Starts all Docker services (Redis, PostgreSQL, RabbitMQ)
- ✅ Installs Python and Node.js dependencies
- ✅ Sets up environment variables
- ✅ Initializes database schema
- ✅ Starts Backend API (FastAPI)
- ✅ Starts Analysis Engine (vulnerability detection)
- ✅ Starts Data Acquisition Service (blockchain monitoring)
- ✅ Starts Frontend UI (React dashboard)
- ✅ Provides complete status summary

### **2. ⚡ Quick Start** (Development/Testing)
```bash
./quick_start.sh
```
**What it does:**
- ✅ Minimal dependency check
- ✅ Starts essential Docker services only
- ✅ Installs core Python dependencies
- ✅ Starts Backend API and Analysis Engine
- ⚠️ **Note**: Skips frontend and data acquisition for faster startup

### **3. 📊 Check Status**
```bash
./status_project_sentinel.sh
```
**What it shows:**
- ✅ Docker services status
- ✅ Application services status
- ✅ Connectivity tests
- ✅ Resource usage
- ✅ Recent logs
- ✅ Access points and credentials

### **4. 🛑 Stop All Services**
```bash
./stop_project_sentinel.sh
```
**What it does:**
- ✅ Stops all application processes
- ✅ Stops and removes Docker containers
- ✅ Cleans up temporary files
- ✅ Optional: Removes Docker volumes and networks

---

## 🎯 **RECOMMENDED STARTUP PROCESS**

### **Step 1: Full Startup**
```bash
# Make scripts executable (if not already)
chmod +x *.sh

# Start complete Project Sentinel platform
./start_project_sentinel.sh
```

### **Step 2: Verify Everything is Running**
```bash
# Check status of all services
./status_project_sentinel.sh
```

### **Step 3: Access the Platform**
- **🌐 Frontend Dashboard**: http://localhost:5173
- **🔗 Backend API**: http://localhost:8000
- **📚 API Documentation**: http://localhost:8000/docs
- **🐰 RabbitMQ Management**: http://localhost:15672

---

## 🌐 **ACCESS POINTS AFTER STARTUP**

### **Primary User Interface**
| Service | URL | Purpose |
|---------|-----|---------|
| **🎯 Main Dashboard** | http://localhost:5173 | **Start here! Complete UI** |
| **📊 API Documentation** | http://localhost:8000/docs | Interactive API explorer |
| **🔗 REST API** | http://localhost:8000 | Backend API endpoints |
| **🐰 Queue Management** | http://localhost:15672 | RabbitMQ monitoring |

### **Login Credentials**
- **RabbitMQ Management**: `sentinel_user` / `sentinel_pass`
- **Database**: `sentinel_user` / `sentinel_pass`

---

## 🎛️ **STARTUP SCRIPT FEATURES**

### **🔍 Comprehensive Checks**
- ✅ **Prerequisites**: Docker, Node.js, Python3, npm, pip3
- ✅ **Port Availability**: Checks all required ports (5173, 8000, 5432, 6379, 5672, 15672)
- ✅ **Service Health**: Waits for each service to be ready before proceeding
- ✅ **Connectivity**: Tests all service connections

### **🐳 Docker Infrastructure**
- ✅ **Redis**: Cache and state management
- ✅ **PostgreSQL**: Primary database with proper credentials
- ✅ **RabbitMQ**: Message queue with management interface
- ✅ **Networking**: Isolated Docker network for services
- ✅ **Persistence**: Data volumes for database and queue

### **📦 Dependency Management**
- ✅ **Python Dependencies**: Automatically installs required packages
- ✅ **Node.js Dependencies**: Installs frontend packages
- ✅ **Environment Setup**: Creates .env files with proper configuration
- ✅ **Database Schema**: Initializes database tables

### **🚀 Application Services**
- ✅ **Backend API**: FastAPI server with health checks
- ✅ **Analysis Engine**: 5 vulnerability detectors ready
- ✅ **Data Acquisition**: Blockchain monitoring service
- ✅ **Frontend UI**: React development server
- ✅ **Process Management**: Background processes with PID tracking

---

## 🔧 **CUSTOMIZATION OPTIONS**

### **Environment Variables**
The startup script creates `.env` file with defaults:
```bash
DATABASE_URL=postgresql://sentinel_user:sentinel_pass@localhost:5432/sentinel_db
REDIS_URL=redis://localhost:6379/0
RABBITMQ_URL=amqp://sentinel_user:sentinel_pass@localhost:5672/sentinel_vhost
BACKEND_URL=http://localhost:8000
FRONTEND_URL=http://localhost:5173
ETHEREUM_RPC_URL=https://eth-mainnet.public.blastapi.io
```

### **Add Your Own RPC Endpoint**
Edit `.env` file and add your Infura/Alchemy key:
```bash
ETHEREUM_RPC_URL=https://mainnet.infura.io/v3/YOUR_INFURA_KEY
```

---

## 🧪 **TESTING THE COMPLETE PLATFORM**

### **After Startup, Test End-to-End Flow:**

1. **📱 Access Frontend**: http://localhost:5173
2. **🔍 Submit Test Contract**: 
   - Address: `0x1234567890123456789012345678901234567890`
   - Chain ID: `1`
3. **⚡ Watch Real-time Analysis**: Monitor vulnerability detection
4. **📊 View Results**: See detected vulnerabilities in dashboard
5. **🔧 Monitor Backend**: Check http://localhost:15672 for message processing

---

## 🛠️ **TROUBLESHOOTING**

### **Common Issues & Solutions**

#### **Port Conflicts**
```bash
# Check what's using ports
lsof -i :5173  # Frontend
lsof -i :8000  # Backend  
lsof -i :5672  # RabbitMQ

# Kill conflicting processes
sudo kill -9 $(lsof -t -i:PORT_NUMBER)
```

#### **Docker Issues**
```bash
# Restart Docker service
sudo systemctl restart docker

# Clean up Docker resources
docker system prune -f

# Check Docker status
docker ps -a
```

#### **Service Not Starting**
```bash
# Check logs
tail -f logs/*.log

# Check individual service logs
docker logs sentinel-postgres
docker logs sentinel-redis
docker logs sentinel-rabbitmq
```

#### **Permission Issues**
```bash
# Make sure scripts are executable
chmod +x *.sh

# Fix pip permissions
pip3 install --user package_name
```

---

## 📊 **MONITORING & LOGS**

### **Log Files Location**
```bash
logs/
├── backend.log           # FastAPI backend logs
├── analysis_engine.log   # Vulnerability detection logs
├── data_acquisition.log  # Blockchain monitoring logs
└── frontend.log         # React development server logs
```

### **Real-time Log Monitoring**
```bash
# Watch all logs
tail -f logs/*.log

# Watch specific service
tail -f logs/backend.log
tail -f logs/analysis_engine.log
```

### **Service Monitoring**
```bash
# Quick status check
./status_project_sentinel.sh

# Docker container status
docker ps

# Process status
ps aux | grep sentinel
```

---

## 🎉 **SUCCESS INDICATORS**

### **✅ Startup Complete When You See:**
- **Frontend**: "Local: http://localhost:5173"
- **Backend**: "Uvicorn running on http://0.0.0.0:8000"
- **Analysis Engine**: "✓ Initialized 5 detectors"
- **Docker Services**: All containers showing "Up" status

### **🌟 Ready for Use When:**
- ✅ http://localhost:5173 shows Project Sentinel dashboard
- ✅ http://localhost:8000/docs shows API documentation
- ✅ http://localhost:15672 shows RabbitMQ management (login: sentinel_user/sentinel_pass)
- ✅ Status script shows all services as "✅ Running"

---

## 🚀 **PRODUCTION DEPLOYMENT**

### **For Production Use:**
1. **Security**: Change default passwords in environment files
2. **Scaling**: Use Docker Compose or Kubernetes for orchestration
3. **Monitoring**: Set up proper logging and monitoring
4. **Backup**: Configure database backups
5. **SSL**: Add HTTPS certificates for public access

### **Docker Compose Alternative**
```bash
# Use Docker Compose for production
docker-compose -f docker-compose.prod.yml up -d
```

---

## 📋 **QUICK REFERENCE**

### **Essential Commands**
```bash
# Start everything
./start_project_sentinel.sh

# Check status
./status_project_sentinel.sh

# Stop everything
./stop_project_sentinel.sh

# Quick development start
./quick_start.sh
```

### **Key URLs**
- **Main UI**: http://localhost:5173
- **API**: http://localhost:8000
- **Docs**: http://localhost:8000/docs
- **Queue**: http://localhost:15672

### **Credentials**
- **RabbitMQ**: sentinel_user / sentinel_pass
- **Database**: sentinel_user / sentinel_pass

---

## 🎯 **CONCLUSION**

**With these automated startup scripts, Project Sentinel can be launched with a single command!**

**🚀 Just run `./start_project_sentinel.sh` and visit http://localhost:5173 to start analyzing smart contracts for vulnerabilities.**

**The complete platform - from blockchain monitoring to vulnerability detection to web dashboard - is now fully automated and ready for immediate use!** 🎉