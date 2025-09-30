#!/bin/bash
# Project Sentinel - Complete Startup Script
# This script starts all required services and components

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Configuration
PROJECT_NAME="Project Sentinel"
DOCKER_NETWORK="sentinel-network"
LOG_DIR="logs"
PID_DIR="pids"

print_header() {
    echo -e "${PURPLE}============================================================${NC}"
    echo -e "${PURPLE}🚀 $PROJECT_NAME - Complete Startup Script${NC}"
    echo -e "${PURPLE}============================================================${NC}"
}

print_section() {
    echo -e "\n${CYAN}$1${NC}"
    echo -e "${CYAN}$(printf '%.0s-' {1..60})${NC}"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

# Function to check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to check if port is in use
port_in_use() {
    lsof -i ":$1" >/dev/null 2>&1
}

# Function to wait for service to be ready
wait_for_service() {
    local service=$1
    local port=$2
    local max_attempts=30
    local attempt=1
    
    print_info "Waiting for $service to be ready on port $port..."
    
    while [ $attempt -le $max_attempts ]; do
        if nc -z localhost $port 2>/dev/null; then
            print_success "$service is ready!"
            return 0
        fi
        
        printf "."
        sleep 2
        attempt=$((attempt + 1))
    done
    
    print_error "$service failed to start within expected time"
    return 1
}

# Function to create necessary directories
setup_directories() {
    print_section "📁 Setting up directories"
    
    mkdir -p $LOG_DIR
    mkdir -p $PID_DIR
    mkdir -p frontend/dist
    
    print_success "Directories created"
}

# Function to check prerequisites
check_prerequisites() {
    print_section "🔍 Checking prerequisites"
    
    local missing_deps=()
    
    if ! command_exists docker; then
        missing_deps+=("docker")
    fi
    
    if ! command_exists node; then
        missing_deps+=("node.js")
    fi
    
    if ! command_exists npm; then
        missing_deps+=("npm")
    fi
    
    if ! command_exists python3; then
        missing_deps+=("python3")
    fi
    
    if ! command_exists pip3; then
        missing_deps+=("pip3")
    fi
    
    if [ ${#missing_deps[@]} -ne 0 ]; then
        print_error "Missing dependencies: ${missing_deps[*]}"
        echo -e "\nPlease install the missing dependencies and run again."
        exit 1
    fi
    
    print_success "All prerequisites satisfied"
}

# Function to check port availability
check_ports() {
    print_section "🔌 Checking port availability"
    
    local ports=(5173 8000 5432 6379 5672 15672)
    local occupied_ports=()
    
    for port in "${ports[@]}"; do
        if port_in_use $port; then
            occupied_ports+=($port)
        fi
    done
    
    if [ ${#occupied_ports[@]} -ne 0 ]; then
        print_warning "Ports in use: ${occupied_ports[*]}"
        echo -e "\nWould you like to continue anyway? (y/N): "
        read -r response
        if [[ ! "$response" =~ ^[Yy]$ ]]; then
            print_info "Startup cancelled by user"
            exit 0
        fi
    else
        print_success "All required ports are available"
    fi
}

# Function to start Docker services
start_docker_services() {
    print_section "🐳 Starting Docker services"
    
    # Create Docker network
    if ! docker network ls | grep -q $DOCKER_NETWORK; then
        docker network create $DOCKER_NETWORK
        print_success "Created Docker network: $DOCKER_NETWORK"
    fi
    
    # Stop and remove existing containers
    print_info "Cleaning up existing containers..."
    docker stop sentinel-redis sentinel-postgres sentinel-rabbitmq 2>/dev/null || true
    docker rm sentinel-redis sentinel-postgres sentinel-rabbitmq 2>/dev/null || true
    
    # Start Redis
    print_info "Starting Redis..."
    docker run -d --name sentinel-redis \
        --network $DOCKER_NETWORK \
        -p 6379:6379 \
        --restart unless-stopped \
        redis:7-alpine \
        redis-server --appendonly yes
    
    # Start PostgreSQL
    print_info "Starting PostgreSQL..."
    docker run -d --name sentinel-postgres \
        --network $DOCKER_NETWORK \
        -e POSTGRES_DB=sentinel_db \
        -e POSTGRES_USER=sentinel_user \
        -e POSTGRES_PASSWORD=sentinel_pass \
        -e POSTGRES_INITDB_ARGS="--encoding=UTF-8" \
        -p 5432:5432 \
        --restart unless-stopped \
        -v sentinel_postgres_data:/var/lib/postgresql/data \
        postgres:15
    
    # Start RabbitMQ
    print_info "Starting RabbitMQ..."
    docker run -d --name sentinel-rabbitmq \
        --network $DOCKER_NETWORK \
        -e RABBITMQ_DEFAULT_USER=sentinel_user \
        -e RABBITMQ_DEFAULT_PASS=sentinel_pass \
        -e RABBITMQ_DEFAULT_VHOST=sentinel_vhost \
        -p 5672:5672 \
        -p 15672:15672 \
        --restart unless-stopped \
        -v sentinel_rabbitmq_data:/var/lib/rabbitmq \
        rabbitmq:3.12-management
    
    # Wait for services to be ready
    wait_for_service "Redis" 6379
    wait_for_service "PostgreSQL" 5432
    wait_for_service "RabbitMQ" 5672
    
    print_success "All Docker services started successfully"
}

# Function to install Python dependencies
install_python_deps() {
    print_section "🐍 Installing Python dependencies"
    
    # Backend dependencies
    if [ -f "backend/app/requirements.txt" ]; then
        print_info "Installing backend dependencies..."
        pip3 install -r backend/app/requirements.txt --user
    fi
    
    # Analysis engine dependencies
    if [ -f "services/analysis_engine/requirements.txt" ]; then
        print_info "Installing analysis engine dependencies..."
        pip3 install -r services/analysis_engine/requirements.txt --user
    else
        print_info "Installing core analysis engine dependencies..."
        pip3 install pika redis requests sqlalchemy psycopg2-binary --user
    fi
    
    # Data acquisition dependencies
    if [ -f "services/data_acquisition/requirements.txt" ]; then
        print_info "Installing data acquisition dependencies..."
        pip3 install -r services/data_acquisition/requirements.txt --user
    else
        print_info "Installing core data acquisition dependencies..."
        pip3 install web3 pika redis --user
    fi
    
    print_success "Python dependencies installed"
}

# Function to install Node.js dependencies
install_node_deps() {
    print_section "📦 Installing Node.js dependencies"
    
    if [ -d "frontend" ]; then
        cd frontend
        print_info "Installing frontend dependencies..."
        npm install
        cd ..
        print_success "Frontend dependencies installed"
    else
        print_warning "Frontend directory not found, skipping"
    fi
}

# Function to set up environment variables
setup_environment() {
    print_section "🌍 Setting up environment variables"
    
    # Create .env files
    cat > .env << EOF
# Project Sentinel Environment Configuration
DATABASE_URL=postgresql://sentinel_user:sentinel_pass@localhost:5432/sentinel_db
REDIS_URL=redis://localhost:6379/0
RABBITMQ_URL=amqp://sentinel_user:sentinel_pass@localhost:5672/sentinel_vhost
BACKEND_URL=http://localhost:8000
FRONTEND_URL=http://localhost:5173

# Optional: Add your Infura/Alchemy API key for blockchain access
# ETHEREUM_RPC_URL=https://mainnet.infura.io/v3/YOUR_INFURA_KEY
ETHEREUM_RPC_URL=https://eth-mainnet.public.blastapi.io

# Security
SECRET_KEY=your-secret-key-change-in-production
ENVIRONMENT=development
LOG_LEVEL=INFO
EOF

    # Frontend environment
    if [ -d "frontend" ]; then
        cat > frontend/.env.local << EOF
VITE_API_URL=http://localhost:8000
VITE_APP_NAME=Project Sentinel
VITE_VERSION=2.0.0
EOF
    fi
    
    print_success "Environment variables configured"
}

# Function to initialize database
init_database() {
    print_section "🗄️  Initializing database"
    
    # Wait a bit more for PostgreSQL to be fully ready
    sleep 5
    
    print_info "Setting up database schema..."
    
    # Run database migrations (if available)
    if [ -d "backend/app/alembic" ]; then
        cd backend/app
        export DATABASE_URL=postgresql://sentinel_user:sentinel_pass@localhost:5432/sentinel_db
        
        # Initialize alembic if not already done
        if [ ! -f "alembic.ini" ]; then
            alembic init alembic
        fi
        
        # Run migrations
        alembic upgrade head 2>/dev/null || print_warning "Database migrations not available yet"
        cd ../..
    fi
    
    print_success "Database initialization completed"
}

# Function to start backend API
start_backend() {
    print_section "🔗 Starting Backend API"
    
    if [ ! -d "backend/app" ]; then
        print_error "Backend directory not found"
        return 1
    fi
    
    cd backend/app
    
    # Set environment variables
    export DATABASE_URL=postgresql://sentinel_user:sentinel_pass@localhost:5432/sentinel_db
    export REDIS_URL=redis://localhost:6379/0
    
    print_info "Starting FastAPI server..."
    
    # Start backend in background
    nohup python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload > ../../$LOG_DIR/backend.log 2>&1 &
    echo $! > ../../$PID_DIR/backend.pid
    
    cd ../..
    
    # Wait for backend to be ready
    wait_for_service "Backend API" 8000
    
    print_success "Backend API started successfully"
    print_info "API Documentation: http://localhost:8000/docs"
}

# Function to start analysis engine
start_analysis_engine() {
    print_section "🧠 Starting Analysis Engine"
    
    if [ ! -d "services/analysis_engine" ]; then
        print_error "Analysis engine directory not found"
        return 1
    fi
    
    cd services/analysis_engine
    
    # Set environment variables
    export RABBITMQ_URL=amqp://sentinel_user:sentinel_pass@localhost:5672/sentinel_vhost
    export BACKEND_URL=http://localhost:8000
    export REDIS_URL=redis://localhost:6379/0
    
    print_info "Starting analysis engine consumer..."
    
    # Start analysis engine in background
    nohup python3 message_queue_consumer.py > ../../$LOG_DIR/analysis_engine.log 2>&1 &
    echo $! > ../../$PID_DIR/analysis_engine.pid
    
    cd ../..
    
    sleep 3
    print_success "Analysis Engine started successfully"
}

# Function to start data acquisition
start_data_acquisition() {
    print_section "⛓️  Starting Data Acquisition Service"
    
    if [ ! -d "services/data_acquisition" ]; then
        print_warning "Data acquisition directory not found, skipping"
        return 0
    fi
    
    cd services/data_acquisition
    
    # Set environment variables
    export ETHEREUM_RPC_URL=https://eth-mainnet.public.blastapi.io
    export RABBITMQ_URL=amqp://sentinel_user:sentinel_pass@localhost:5672/sentinel_vhost
    export REDIS_URL=redis://localhost:6379/0
    
    print_info "Starting blockchain monitor..."
    
    # Start data acquisition in background
    nohup python3 main.py > ../../$LOG_DIR/data_acquisition.log 2>&1 &
    echo $! > ../../$PID_DIR/data_acquisition.pid
    
    cd ../..
    
    sleep 2
    print_success "Data Acquisition Service started successfully"
}

# Function to start frontend
start_frontend() {
    print_section "🎨 Starting Frontend"
    
    if [ ! -d "frontend" ]; then
        print_error "Frontend directory not found"
        return 1
    fi
    
    cd frontend
    
    print_info "Starting React development server..."
    
    # Start frontend in background
    nohup npm run dev > ../$LOG_DIR/frontend.log 2>&1 &
    echo $! > ../$PID_DIR/frontend.pid
    
    cd ..
    
    # Wait for frontend to be ready
    wait_for_service "Frontend" 5173
    
    print_success "Frontend started successfully"
    print_info "Frontend URL: http://localhost:5173"
}

# Function to show startup summary
show_summary() {
    print_section "🎉 Startup Complete!"
    
    echo -e "${GREEN}"
    cat << "EOF"
    ██████╗ ██████╗  ██████╗      ██╗███████╗ ██████╗████████╗    
    ██╔══██╗██╔══██╗██╔═══██╗     ██║██╔════╝██╔════╝╚══██╔══╝    
    ██████╔╝██████╔╝██║   ██║     ██║█████╗  ██║        ██║       
    ██╔═══╝ ██╔══██╗██║   ██║██   ██║██╔══╝  ██║        ██║       
    ██║     ██║  ██║╚██████╔╝╚█████╔╝███████╗╚██████╗   ██║       
    ╚═╝     ╚═╝  ╚═╝ ╚═════╝  ╚════╝ ╚══════╝ ╚═════╝   ╚═╝       
                                                                   
    ███████╗███████╗███╗   ██╗████████╗██╗███╗   ██╗███████╗██╗   
    ██╔════╝██╔════╝████╗  ██║╚══██╔══╝██║████╗  ██║██╔════╝██║   
    ███████╗█████╗  ██╔██╗ ██║   ██║   ██║██╔██╗ ██║█████╗  ██║   
    ╚════██║██╔══╝  ██║╚██╗██║   ██║   ██║██║╚██╗██║██╔══╝  ██║   
    ███████║███████╗██║ ╚████║   ██║   ██║██║ ╚████║███████╗███████╗
    ╚══════╝╚══════╝╚═╝  ╚═══╝   ╚═╝   ╚═╝╚═╝  ╚═══╝╚══════╝╚══════╝
EOF
    echo -e "${NC}"
    
    echo -e "${PURPLE}Smart Contract Vulnerability Detection Platform${NC}"
    echo ""
    
    echo -e "${CYAN}🌐 Access Points:${NC}"
    echo -e "   ${GREEN}📱 Frontend Dashboard:${NC}    http://localhost:5173"
    echo -e "   ${GREEN}🔗 Backend API:${NC}          http://localhost:8000"
    echo -e "   ${GREEN}📚 API Documentation:${NC}    http://localhost:8000/docs"
    echo -e "   ${GREEN}🐰 RabbitMQ Management:${NC}  http://localhost:15672"
    echo ""
    
    echo -e "${CYAN}📊 Services Status:${NC}"
    echo -e "   ${GREEN}✅ Redis:${NC}              Running on port 6379"
    echo -e "   ${GREEN}✅ PostgreSQL:${NC}         Running on port 5432"
    echo -e "   ${GREEN}✅ RabbitMQ:${NC}           Running on ports 5672/15672"
    echo -e "   ${GREEN}✅ Backend API:${NC}        Running on port 8000"
    echo -e "   ${GREEN}✅ Analysis Engine:${NC}    Processing vulnerabilities"
    echo -e "   ${GREEN}✅ Data Acquisition:${NC}   Monitoring blockchain"
    echo -e "   ${GREEN}✅ Frontend UI:${NC}        Running on port 5173"
    echo ""
    
    echo -e "${CYAN}🔑 Login Credentials:${NC}"
    echo -e "   ${YELLOW}RabbitMQ:${NC} sentinel_user / sentinel_pass"
    echo -e "   ${YELLOW}Database:${NC} sentinel_user / sentinel_pass"
    echo ""
    
    echo -e "${CYAN}📁 Logs & Control:${NC}"
    echo -e "   ${YELLOW}Logs:${NC}     tail -f $LOG_DIR/*.log"
    echo -e "   ${YELLOW}Stop All:${NC} ./stop_project_sentinel.sh"
    echo -e "   ${YELLOW}Status:${NC}   ./status_project_sentinel.sh"
    echo ""
    
    echo -e "${GREEN}🚀 Project Sentinel is now fully operational!${NC}"
    echo -e "${GREEN}🎯 Visit http://localhost:5173 to start analyzing smart contracts${NC}"
}

# Main execution
main() {
    print_header
    
    # Setup and checks
    setup_directories
    check_prerequisites
    check_ports
    
    # Infrastructure
    start_docker_services
    setup_environment
    init_database
    
    # Dependencies
    install_python_deps
    install_node_deps
    
    # Application services
    start_backend
    start_analysis_engine
    start_data_acquisition
    start_frontend
    
    # Summary
    show_summary
}

# Handle Ctrl+C
cleanup() {
    echo -e "\n${YELLOW}Received interrupt signal. Use ./stop_project_sentinel.sh to stop services.${NC}"
    exit 0
}

trap cleanup INT

# Run main function
main "$@"