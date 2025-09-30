#!/bin/bash
# Deployment Script for Project Sentinel
# Supports Docker Compose and Kubernetes deployments

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
DEPLOYMENT_TYPE="${DEPLOYMENT_TYPE:-docker-compose}"
ENVIRONMENT="${ENVIRONMENT:-production}"
PROJECT_NAME="project-sentinel"

echo -e "${BLUE}🛡️  Project Sentinel Deployment Script${NC}"
echo "========================================"
echo "Deployment Type: $DEPLOYMENT_TYPE"
echo "Environment: $ENVIRONMENT"
echo ""

# Function to check prerequisites
check_prerequisites() {
    echo -e "${BLUE}Checking prerequisites...${NC}"
    
    case $DEPLOYMENT_TYPE in
        "docker-compose")
            if ! command -v docker &> /dev/null; then
                echo -e "${RED}Error: Docker is required but not installed${NC}"
                exit 1
            fi
            
            if ! command -v docker-compose &> /dev/null; then
                echo -e "${RED}Error: Docker Compose is required but not installed${NC}"
                exit 1
            fi
            echo -e "${GREEN}✓ Docker and Docker Compose are available${NC}"
            ;;
            
        "kubernetes")
            if ! command -v kubectl &> /dev/null; then
                echo -e "${RED}Error: kubectl is required but not installed${NC}"
                exit 1
            fi
            
            if ! kubectl cluster-info &> /dev/null; then
                echo -e "${RED}Error: Cannot connect to Kubernetes cluster${NC}"
                exit 1
            fi
            echo -e "${GREEN}✓ Kubernetes cluster is accessible${NC}"
            ;;
            
        *)
            echo -e "${RED}Error: Unsupported deployment type: $DEPLOYMENT_TYPE${NC}"
            exit 1
            ;;
    esac
}

# Function to validate environment variables
validate_environment() {
    echo -e "${BLUE}Validating environment configuration...${NC}"
    
    # Check for .env file
    if [ "$ENVIRONMENT" = "production" ]; then
        env_file=".env"
        if [ ! -f "$env_file" ]; then
            echo -e "${RED}Error: Production environment file not found${NC}"
            echo "Please copy .env.production to .env and configure it"
            exit 1
        fi
    else
        env_file=".env.template"
    fi
    
    # Validate required variables for production
    if [ "$ENVIRONMENT" = "production" ]; then
        required_vars=(
            "SECRET_KEY"
            "POSTGRES_PASSWORD"
            "REDIS_PASSWORD"
            "RABBITMQ_PASSWORD"
            "RPC_URL"
        )
        
        missing_vars=()
        
        for var in "${required_vars[@]}"; do
            if ! grep -q "^$var=" "$env_file" || grep -q "^$var=your-" "$env_file"; then
                missing_vars+=("$var")
            fi
        done
        
        if [ ${#missing_vars[@]} -gt 0 ]; then
            echo -e "${RED}Error: Missing or placeholder values for required variables:${NC}"
            printf '%s\n' "${missing_vars[@]}"
            exit 1
        fi
    fi
    
    echo -e "${GREEN}✓ Environment configuration is valid${NC}"
}

# Function to build Docker images
build_images() {
    echo -e "${BLUE}Building Docker images...${NC}"
    
    services=("backend" "frontend" "data_acquisition" "analysis_engine")
    
    for service in "${services[@]}"; do
        echo -e "${YELLOW}Building $service...${NC}"
        
        case $service in
            "backend")
                docker build -t sentinel/backend:latest -f backend/Dockerfile backend/
                ;;
            "frontend")
                docker build -t sentinel/frontend:latest \
                    --build-arg VITE_API_URL="${FRONTEND_API_URL:-http://localhost:8000/api/v1}" \
                    -f frontend/Dockerfile frontend/
                ;;
            "data_acquisition")
                docker build -t sentinel/data-acquisition:latest \
                    -f services/data_acquisition/Dockerfile services/data_acquisition/
                ;;
            "analysis_engine")
                docker build -t sentinel/analysis-engine:latest \
                    -f services/analysis_engine/Dockerfile services/analysis_engine/
                ;;
        esac
        
        if [ $? -eq 0 ]; then
            echo -e "${GREEN}✓ $service image built successfully${NC}"
        else
            echo -e "${RED}✗ Failed to build $service image${NC}"
            exit 1
        fi
    done
    
    # Build nginx if needed
    if [ -f "nginx/Dockerfile" ]; then
        echo -e "${YELLOW}Building nginx...${NC}"
        docker build -t sentinel/nginx:latest -f nginx/Dockerfile nginx/
        echo -e "${GREEN}✓ nginx image built successfully${NC}"
    fi
}

# Function to deploy with Docker Compose
deploy_docker_compose() {
    echo -e "${BLUE}Deploying with Docker Compose...${NC}"
    
    compose_file="docker-compose.yml"
    if [ "$ENVIRONMENT" = "production" ]; then
        compose_file="docker-compose.prod.yml"
    fi
    
    if [ ! -f "$compose_file" ]; then
        echo -e "${RED}Error: Compose file $compose_file not found${NC}"
        exit 1
    fi
    
    # Stop existing services
    echo -e "${YELLOW}Stopping existing services...${NC}"
    docker-compose -f "$compose_file" down --remove-orphans
    
    # Start services
    echo -e "${YELLOW}Starting services...${NC}"
    docker-compose -f "$compose_file" up -d
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Services started successfully${NC}"
    else
        echo -e "${RED}✗ Failed to start services${NC}"
        exit 1
    fi
    
    # Wait for services to be ready
    echo -e "${YELLOW}Waiting for services to be ready...${NC}"
    sleep 30
    
    # Check service health
    check_docker_services
}

# Function to deploy to Kubernetes
deploy_kubernetes() {
    echo -e "${BLUE}Deploying to Kubernetes...${NC}"
    
    # Create namespace
    echo -e "${YELLOW}Creating namespace...${NC}"
    kubectl apply -f k8s/namespace.yaml
    
    # Create secrets
    create_kubernetes_secrets
    
    # Deploy services
    k8s_files=(
        "k8s/backend-deployment.yaml"
        "k8s/analysis-engine-deployment.yaml"
        # Add more deployment files as needed
    )
    
    for file in "${k8s_files[@]}"; do
        if [ -f "$file" ]; then
            echo -e "${YELLOW}Applying $file...${NC}"
            kubectl apply -f "$file"
        fi
    done
    
    # Wait for deployments
    echo -e "${YELLOW}Waiting for deployments to be ready...${NC}"
    kubectl wait --for=condition=available --timeout=300s deployment/sentinel-backend -n sentinel
    kubectl wait --for=condition=available --timeout=300s deployment/sentinel-analysis-engine -n sentinel
    
    echo -e "${GREEN}✓ Kubernetes deployment completed${NC}"
}

# Function to create Kubernetes secrets
create_kubernetes_secrets() {
    echo -e "${YELLOW}Creating Kubernetes secrets...${NC}"
    
    if [ ! -f ".env" ]; then
        echo -e "${RED}Error: .env file required for Kubernetes deployment${NC}"
        exit 1
    fi
    
    # Source environment variables
    set -a
    source .env
    set +a
    
    # Create secret
    kubectl create secret generic sentinel-secrets \
        --from-literal=database-url="$DATABASE_URL" \
        --from-literal=redis-url="$REDIS_URL" \
        --from-literal=rabbitmq-url="$RABBITMQ_URL" \
        --from-literal=secret-key="$SECRET_KEY" \
        --from-literal=rpc-url="$RPC_URL" \
        -n sentinel \
        --dry-run=client -o yaml | kubectl apply -f -
    
    echo -e "${GREEN}✓ Secrets created${NC}"
}

# Function to check Docker services
check_docker_services() {
    echo -e "${BLUE}Checking service health...${NC}"
    
    services=("backend" "postgres" "redis" "rabbitmq")
    
    for service in "${services[@]}"; do
        container_name="sentinel_${service}"
        if [ "$ENVIRONMENT" = "production" ]; then
            container_name="${container_name}_prod"
        fi
        
        if docker ps --format "table {{.Names}}" | grep -q "$container_name"; then
            echo -e "${GREEN}✓ $service is running${NC}"
        else
            echo -e "${RED}✗ $service is not running${NC}"
        fi
    done
    
    # Test API endpoint
    echo -e "${YELLOW}Testing API endpoint...${NC}"
    sleep 10
    
    api_url="http://localhost:8000/health"
    if curl -f -s "$api_url" > /dev/null; then
        echo -e "${GREEN}✓ API is responding${NC}"
    else
        echo -e "${RED}✗ API is not responding${NC}"
        echo "Check logs: docker-compose logs backend"
    fi
}

# Function to show deployment information
show_deployment_info() {
    echo -e "\n${BLUE}🎉 Deployment Information${NC}"
    echo "========================="
    
    case $DEPLOYMENT_TYPE in
        "docker-compose")
            echo "Frontend URL: http://localhost:3000"
            echo "Backend API: http://localhost:8000"
            echo "API Docs: http://localhost:8000/docs"
            
            if [ "$ENVIRONMENT" = "development" ]; then
                echo "RabbitMQ Management: http://localhost:15672 (guest/guest)"
                echo "Flower (Celery): http://localhost:5555 (admin/admin)"
            fi
            
            echo ""
            echo "Useful commands:"
            echo "  View logs: docker-compose logs -f [service_name]"
            echo "  Stop services: docker-compose down"
            echo "  Update services: docker-compose pull && docker-compose up -d"
            ;;
            
        "kubernetes")
            echo "Services deployed to 'sentinel' namespace"
            echo ""
            echo "Useful commands:"
            echo "  View pods: kubectl get pods -n sentinel"
            echo "  View logs: kubectl logs -f deployment/sentinel-backend -n sentinel"
            echo "  Port forward API: kubectl port-forward svc/sentinel-backend-service 8000:8000 -n sentinel"
            echo "  Scale deployment: kubectl scale deployment sentinel-backend --replicas=5 -n sentinel"
            ;;
    esac
    
    echo ""
    echo "Integration test: ./scripts/integration-test.sh"
}

# Function to run post-deployment tasks
post_deployment_tasks() {
    echo -e "${BLUE}Running post-deployment tasks...${NC}"
    
    case $DEPLOYMENT_TYPE in
        "docker-compose")
            # Run database migrations
            echo -e "${YELLOW}Running database migrations...${NC}"
            if [ "$ENVIRONMENT" = "production" ]; then
                docker-compose -f docker-compose.prod.yml exec -T backend alembic upgrade head
            else
                docker-compose exec -T backend alembic upgrade head
            fi
            ;;
            
        "kubernetes")
            # Run migrations as a job
            echo -e "${YELLOW}Running database migrations...${NC}"
            kubectl create job --from=deployment/sentinel-backend migration-$(date +%s) -n sentinel
            ;;
    esac
    
    echo -e "${GREEN}✓ Post-deployment tasks completed${NC}"
}

# Main deployment function
main() {
    echo -e "${BLUE}Starting deployment process...${NC}"
    
    check_prerequisites
    validate_environment
    build_images
    
    case $DEPLOYMENT_TYPE in
        "docker-compose")
            deploy_docker_compose
            ;;
        "kubernetes")
            deploy_kubernetes
            ;;
    esac
    
    post_deployment_tasks
    show_deployment_info
    
    echo -e "\n${GREEN}🚀 Deployment completed successfully!${NC}"
}

# Function to show usage
usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -t, --type TYPE       Deployment type: docker-compose or kubernetes (default: docker-compose)"
    echo "  -e, --env ENV         Environment: development or production (default: production)"
    echo "  -h, --help           Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0                                    # Deploy with Docker Compose (production)"
    echo "  $0 -t kubernetes -e production       # Deploy to Kubernetes (production)"
    echo "  $0 -t docker-compose -e development  # Deploy with Docker Compose (development)"
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -t|--type)
            DEPLOYMENT_TYPE="$2"
            shift 2
            ;;
        -e|--env)
            ENVIRONMENT="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            usage
            exit 1
            ;;
    esac
done

# Validate arguments
if [[ ! "$DEPLOYMENT_TYPE" =~ ^(docker-compose|kubernetes)$ ]]; then
    echo -e "${RED}Error: Invalid deployment type. Must be 'docker-compose' or 'kubernetes'${NC}"
    exit 1
fi

if [[ ! "$ENVIRONMENT" =~ ^(development|production)$ ]]; then
    echo -e "${RED}Error: Invalid environment. Must be 'development' or 'production'${NC}"
    exit 1
fi

# Run main function
main "$@"