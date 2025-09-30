#!/bin/bash
# Project Sentinel - Status Check Script
# This script checks the status of all Project Sentinel services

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
LOG_DIR="logs"

print_header() {
    echo -e "${BLUE}============================================================${NC}"
    echo -e "${BLUE}📊 Project Sentinel - Status Check${NC}"
    echo -e "${BLUE}============================================================${NC}"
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

# Function to check if port is in use
port_in_use() {
    lsof -i ":$1" >/dev/null 2>&1
}

# Function to check service status
check_service_status() {
    local service_name=$1
    local port=$2
    local pid_file="$PID_DIR/${service_name}.pid"
    
    if [ -f "$pid_file" ]; then
        local pid=$(cat "$pid_file")
        if kill -0 "$pid" 2>/dev/null; then
            if port_in_use $port; then
                print_success "$service_name is running (PID: $pid, Port: $port)"
                return 0
            else
                print_warning "$service_name process exists but port $port not listening"
                return 1
            fi
        else
            print_error "$service_name is not running (stale PID file)"
            return 1
        fi
    else
        if port_in_use $port; then
            print_warning "$service_name port $port is in use (no PID file)"
            return 1
        else
            print_error "$service_name is not running"
            return 1
        fi
    fi
}

# Function to check Docker services
check_docker_services() {
    print_section "🐳 Docker Services Status"
    
    local docker_services=("sentinel-redis:6379" "sentinel-postgres:5432" "sentinel-rabbitmq:5672")
    local docker_status=0
    
    for service_port in "${docker_services[@]}"; do
        IFS=':' read -r service port <<< "$service_port"
        
        if docker ps --filter "name=$service" --filter "status=running" | grep -q "$service"; then
            if port_in_use $port; then
                print_success "$service is running and accessible on port $port"
            else
                print_warning "$service container running but port $port not accessible"
                docker_status=1
            fi
        else
            print_error "$service container is not running"
            docker_status=1
        fi
    done
    
    return $docker_status
}

# Function to check application services
check_application_services() {
    print_section "🚀 Application Services Status"
    
    local app_status=0
    
    # Check Frontend
    if ! check_service_status "frontend" 5173; then
        app_status=1
    fi
    
    # Check Backend
    if ! check_service_status "backend" 8000; then
        app_status=1
    fi
    
    # Check Analysis Engine
    if [ -f "$PID_DIR/analysis_engine.pid" ]; then
        local pid=$(cat "$PID_DIR/analysis_engine.pid")
        if kill -0 "$pid" 2>/dev/null; then
            print_success "Analysis Engine is running (PID: $pid)"
        else
            print_error "Analysis Engine is not running"
            app_status=1
        fi
    else
        print_error "Analysis Engine is not running"
        app_status=1
    fi
    
    # Check Data Acquisition
    if [ -f "$PID_DIR/data_acquisition.pid" ]; then
        local pid=$(cat "$PID_DIR/data_acquisition.pid")
        if kill -0 "$pid" 2>/dev/null; then
            print_success "Data Acquisition is running (PID: $pid)"
        else
            print_warning "Data Acquisition is not running"
        fi
    else
        print_warning "Data Acquisition is not running (optional service)"
    fi
    
    return $app_status
}

# Function to test service connectivity
test_connectivity() {
    print_section "🔌 Connectivity Tests"
    
    # Test Redis
    if command -v redis-cli >/dev/null 2>&1; then
        if redis-cli -h localhost -p 6379 ping | grep -q "PONG"; then
            print_success "Redis connectivity test passed"
        else
            print_error "Redis connectivity test failed"
        fi
    else
        print_info "redis-cli not available, skipping Redis test"
    fi
    
    # Test PostgreSQL
    if command -v psql >/dev/null 2>&1; then
        if PGPASSWORD=sentinel_pass psql -h localhost -p 5432 -U sentinel_user -d sentinel_db -c '\q' 2>/dev/null; then
            print_success "PostgreSQL connectivity test passed"
        else
            print_error "PostgreSQL connectivity test failed"
        fi
    else
        print_info "psql not available, skipping PostgreSQL test"
    fi
    
    # Test RabbitMQ Management
    if command -v curl >/dev/null 2>&1; then
        if curl -s -u sentinel_user:sentinel_pass http://localhost:15672/api/overview >/dev/null 2>&1; then
            print_success "RabbitMQ Management API test passed"
        else
            print_error "RabbitMQ Management API test failed"
        fi
    else
        print_info "curl not available, skipping RabbitMQ Management test"
    fi
    
    # Test Backend API
    if command -v curl >/dev/null 2>&1; then
        if curl -s http://localhost:8000/health >/dev/null 2>&1; then
            print_success "Backend API health check passed"
        else
            print_error "Backend API health check failed"
        fi
    else
        print_info "curl not available, skipping Backend API test"
    fi
    
    # Test Frontend
    if command -v curl >/dev/null 2>&1; then
        if curl -s http://localhost:5173 >/dev/null 2>&1; then
            print_success "Frontend accessibility test passed"
        else
            print_error "Frontend accessibility test failed"
        fi
    else
        print_info "curl not available, skipping Frontend test"
    fi
}

# Function to show access points
show_access_points() {
    print_section "🌐 Access Points"
    
    echo -e "   ${GREEN}📱 Frontend Dashboard:${NC}    http://localhost:5173"
    echo -e "   ${GREEN}🔗 Backend API:${NC}          http://localhost:8000"
    echo -e "   ${GREEN}📚 API Documentation:${NC}    http://localhost:8000/docs"
    echo -e "   ${GREEN}🐰 RabbitMQ Management:${NC}  http://localhost:15672"
    echo ""
    echo -e "   ${YELLOW}Credentials:${NC}"
    echo -e "   ${YELLOW}RabbitMQ:${NC} sentinel_user / sentinel_pass"
    echo -e "   ${YELLOW}Database:${NC} sentinel_user / sentinel_pass"
}

# Function to show resource usage
show_resource_usage() {
    print_section "💻 Resource Usage"
    
    # Docker containers resource usage
    if command -v docker >/dev/null 2>&1; then
        echo -e "${CYAN}Docker Containers:${NC}"
        docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}" \
            $(docker ps --filter "name=sentinel-" --format "{{.Names}}") 2>/dev/null || \
            print_info "No running Docker containers found"
    fi
    
    # System resources
    if command -v free >/dev/null 2>&1; then
        echo -e "\n${CYAN}System Memory:${NC}"
        free -h
    fi
    
    if command -v df >/dev/null 2>&1; then
        echo -e "\n${CYAN}Disk Usage:${NC}"
        df -h / 2>/dev/null || df -h
    fi
}

# Function to show recent logs
show_recent_logs() {
    print_section "📄 Recent Logs (Last 5 lines each)"
    
    if [ -d "$LOG_DIR" ]; then
        for log_file in "$LOG_DIR"/*.log; do
            if [ -f "$log_file" ]; then
                echo -e "\n${CYAN}$(basename "$log_file"):${NC}"
                tail -n 5 "$log_file" 2>/dev/null || print_info "Log file is empty or unreadable"
            fi
        done
    else
        print_info "No log directory found"
    fi
}

# Function to show summary
show_summary() {
    print_section "📋 Summary"
    
    local docker_ok=0
    local app_ok=0
    
    # Quick checks
    check_docker_services >/dev/null 2>&1 && docker_ok=1
    check_application_services >/dev/null 2>&1 && app_ok=1
    
    if [ $docker_ok -eq 1 ] && [ $app_ok -eq 1 ]; then
        echo -e "${GREEN}🎉 Project Sentinel is fully operational!${NC}"
        echo -e "${GREEN}🌐 Frontend: http://localhost:5173${NC}"
    elif [ $docker_ok -eq 1 ]; then
        echo -e "${YELLOW}⚠️  Infrastructure is running, but some application services need attention${NC}"
        echo -e "${BLUE}💡 Try: ./start_project_sentinel.sh${NC}"
    else
        echo -e "${RED}❌ Project Sentinel is not running${NC}"
        echo -e "${BLUE}💡 Start with: ./start_project_sentinel.sh${NC}"
    fi
}

# Main execution
main() {
    print_header
    
    local docker_status app_status
    
    check_docker_services
    docker_status=$?
    
    check_application_services
    app_status=$?
    
    test_connectivity
    show_access_points
    show_resource_usage
    show_recent_logs
    show_summary
    
    # Exit code reflects overall status
    if [ $docker_status -eq 0 ] && [ $app_status -eq 0 ]; then
        exit 0
    else
        exit 1
    fi
}

# Run main function
main "$@"