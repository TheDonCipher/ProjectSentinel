#!/bin/bash
# Project Sentinel - Stop Script
# This script stops all Project Sentinel services

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

PID_DIR="pids"

print_header() {
    echo -e "${RED}============================================================${NC}"
    echo -e "${RED}🛑 Project Sentinel - Stop All Services${NC}"
    echo -e "${RED}============================================================${NC}"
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

# Function to stop process by PID file
stop_process() {
    local service_name=$1
    local pid_file="$PID_DIR/${service_name}.pid"
    
    if [ -f "$pid_file" ]; then
        local pid=$(cat "$pid_file")
        if kill -0 "$pid" 2>/dev/null; then
            print_info "Stopping $service_name (PID: $pid)..."
            kill "$pid" 2>/dev/null || true
            sleep 2
            
            # Force kill if still running
            if kill -0 "$pid" 2>/dev/null; then
                print_warning "Force stopping $service_name..."
                kill -9 "$pid" 2>/dev/null || true
            fi
        fi
        rm -f "$pid_file"
        print_success "$service_name stopped"
    else
        print_warning "$service_name PID file not found"
    fi
}

# Function to stop application services
stop_application_services() {
    print_section "🔌 Stopping Application Services"
    
    stop_process "frontend"
    stop_process "backend"
    stop_process "analysis_engine"
    stop_process "data_acquisition"
    
    # Also kill any remaining processes
    print_info "Cleaning up any remaining processes..."
    
    # Kill uvicorn processes
    pkill -f "uvicorn.*main:app" 2>/dev/null || true
    
    # Kill npm/node processes
    pkill -f "npm run dev" 2>/dev/null || true
    pkill -f "vite" 2>/dev/null || true
    
    # Kill Python processes
    pkill -f "message_queue_consumer.py" 2>/dev/null || true
    pkill -f "data_acquisition.*main.py" 2>/dev/null || true
    
    print_success "Application services stopped"
}

# Function to stop Docker services
stop_docker_services() {
    print_section "🐳 Stopping Docker Services"
    
    # Stop containers
    print_info "Stopping Docker containers..."
    docker stop sentinel-redis sentinel-postgres sentinel-rabbitmq 2>/dev/null || true
    
    # Remove containers
    print_info "Removing Docker containers..."
    docker rm sentinel-redis sentinel-postgres sentinel-rabbitmq 2>/dev/null || true
    
    # Optionally remove network
    read -p "Remove Docker network 'sentinel-network'? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        docker network rm sentinel-network 2>/dev/null || true
        print_info "Docker network removed"
    fi
    
    # Optionally remove volumes
    read -p "Remove Docker volumes (this will delete all data)? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        docker volume rm sentinel_postgres_data sentinel_rabbitmq_data 2>/dev/null || true
        print_warning "Docker volumes removed - all data deleted"
    fi
    
    print_success "Docker services stopped"
}

# Function to cleanup temporary files
cleanup_files() {
    print_section "🧹 Cleaning up temporary files"
    
    # Remove PID directory
    rm -rf "$PID_DIR"
    
    # Optionally remove logs
    read -p "Remove log files? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -rf logs
        print_info "Log files removed"
    fi
    
    # Remove environment files
    read -p "Remove environment files (.env)? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -f .env
        rm -f frontend/.env.local
        print_info "Environment files removed"
    fi
    
    print_success "Cleanup completed"
}

# Function to show final status
show_final_status() {
    print_section "📊 Final Status"
    
    echo -e "${GREEN}"
    cat << "EOF"
    ███████╗████████╗ ██████╗ ██████╗ ██████╗ ███████╗██████╗ 
    ██╔════╝╚══██╔══╝██╔═══██╗██╔══██╗██╔══██╗██╔════╝██╔══██╗
    ███████╗   ██║   ██║   ██║██████╔╝██████╔╝█████╗  ██║  ██║
    ╚════██║   ██║   ██║   ██║██╔═══╝ ██╔═══╝ ██╔══╝  ██║  ██║
    ███████║   ██║   ╚██████╔╝██║     ██║     ███████╗██████╔╝
    ╚══════╝   ╚═╝    ╚═════╝ ╚═╝     ╚═╝     ╚══════╝╚═════╝ 
EOF
    echo -e "${NC}"
    
    echo -e "${GREEN}🛑 All Project Sentinel services have been stopped${NC}"
    echo ""
    
    # Check if any processes are still running
    if pgrep -f "uvicorn.*main:app" >/dev/null 2>&1 || \
       pgrep -f "npm run dev" >/dev/null 2>&1 || \
       pgrep -f "message_queue_consumer.py" >/dev/null 2>&1; then
        print_warning "Some processes may still be running. Check with 'ps aux | grep sentinel'"
    else
        print_success "All processes stopped successfully"
    fi
    
    # Check Docker containers
    if docker ps | grep -q "sentinel-"; then
        print_warning "Some Docker containers are still running"
        docker ps --filter "name=sentinel-" --format "table {{.Names}}\t{{.Status}}"
    else
        print_success "All Docker containers stopped"
    fi
    
    echo ""
    echo -e "${BLUE}ℹ️  To restart Project Sentinel, run: ./start_project_sentinel.sh${NC}"
}

# Main execution
main() {
    print_header
    
    stop_application_services
    stop_docker_services
    cleanup_files
    
    show_final_status
}

# Run main function
main "$@"