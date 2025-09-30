#!/bin/bash
# Setup script for RabbitMQ integration
# Project Sentinel - Analysis Engine

set -e

echo "============================================================"
echo "🚀 Project Sentinel - RabbitMQ Setup"
echo "============================================================"

# Check if running on Linux/MacOS
if [[ "$OSTYPE" == "linux-gnu"* ]] || [[ "$OSTYPE" == "darwin"* ]]; then
    echo "✅ Compatible OS detected: $OSTYPE"
else
    echo "⚠️  This setup script is designed for Linux/MacOS"
    echo "   For Windows, please use Docker Desktop or WSL2"
fi

# Function to check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Check for Docker
if command_exists docker; then
    echo "✅ Docker found"
    DOCKER_AVAILABLE=true
else
    echo "❌ Docker not found"
    DOCKER_AVAILABLE=false
fi

# Check for Python3
if command_exists python3; then
    echo "✅ Python3 found: $(python3 --version)"
else
    echo "❌ Python3 not found - please install Python 3.8+"
    exit 1
fi

# Check for pip
if command_exists pip3; then
    echo "✅ pip3 found"
else
    echo "❌ pip3 not found - please install pip"
    exit 1
fi

echo ""
echo "📦 Installing Python dependencies..."

# Install pika for RabbitMQ
echo "Installing pika (RabbitMQ client)..."
pip3 install pika --user

# Install redis for caching
echo "Installing redis client..."
pip3 install redis --user

# Install requests for HTTP API calls
echo "Installing requests..."
pip3 install requests --user

echo "✅ Python dependencies installed"

echo ""
echo "🐰 Setting up RabbitMQ..."

if [ "$DOCKER_AVAILABLE" = true ]; then
    echo "Option 1: Using Docker (Recommended)"
    echo "Run: docker run -d --name sentinel-rabbitmq \\"
    echo "  -p 5672:5672 -p 15672:15672 \\"
    echo "  -e RABBITMQ_DEFAULT_USER=sentinel_user \\"
    echo "  -e RABBITMQ_DEFAULT_PASS=sentinel_pass_dev \\"
    echo "  rabbitmq:3.12-management"
    echo ""
else
    echo "Option 2: Native Installation"
    
    if [[ "$OSTYPE" == "linux-gnu"* ]]; then
        echo "Ubuntu/Debian:"
        echo "  sudo apt update"
        echo "  sudo apt install rabbitmq-server"
        echo "  sudo systemctl enable rabbitmq-server"
        echo "  sudo systemctl start rabbitmq-server"
        echo ""
        echo "CentOS/RHEL:"
        echo "  sudo yum install rabbitmq-server"
        echo "  sudo systemctl enable rabbitmq-server" 
        echo "  sudo systemctl start rabbitmq-server"
        
    elif [[ "$OSTYPE" == "darwin"* ]]; then
        echo "macOS (using Homebrew):"
        echo "  brew install rabbitmq"
        echo "  brew services start rabbitmq"
    fi
    
    echo ""
    echo "After installation, configure RabbitMQ:"
    echo "  sudo rabbitmq-plugins enable rabbitmq_management"
    echo "  sudo rabbitmqctl add_user sentinel_user sentinel_pass_dev"
    echo "  sudo rabbitmqctl set_user_tags sentinel_user administrator"
    echo "  sudo rabbitmqctl set_permissions -p / sentinel_user '.*' '.*' '.*'"
fi

echo ""
echo "🔧 Configuration files created:"
echo "  - docker-compose.rabbitmq.yml (Docker setup)"
echo "  - rabbitmq/rabbitmq.conf (RabbitMQ config)"
echo "  - rabbitmq/definitions.json (Queue definitions)"

echo ""
echo "📋 Next Steps:"
echo "1. Start RabbitMQ using one of the methods above"
echo "2. Test the connection:"
echo "   cd services/analysis_engine"
echo "   python3 test_rabbitmq_connection.py"
echo ""
echo "3. Start the consumer:"
echo "   python3 message_queue_consumer.py"
echo ""
echo "4. In another terminal, send test messages:"
echo "   python3 message_publisher.py --count 5"
echo ""
echo "5. View RabbitMQ Management UI:"
echo "   http://localhost:15672"
echo "   Username: sentinel_user"
echo "   Password: sentinel_pass_dev"

echo ""
echo "🎉 Setup complete! RabbitMQ integration ready."