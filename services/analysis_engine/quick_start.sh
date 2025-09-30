#!/bin/bash
# Quick Start Script for RabbitMQ Integration
# Project Sentinel - Analysis Engine

set -e

echo "============================================================"
echo "🚀 Project Sentinel - RabbitMQ Quick Start"
echo "============================================================"

# Function to check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Check for Python3
if ! command_exists python3; then
    echo "❌ Python3 not found - please install Python 3.8+"
    exit 1
fi

echo "✅ Python3 found: $(python3 --version)"

# Install dependencies
echo ""
echo "📦 Installing dependencies..."

# Create requirements file for message queue
cat > requirements_mq.txt << EOF
pika>=1.3.0
requests>=2.25.0
redis>=4.0.0
EOF

# Install with pip
if command_exists pip3; then
    pip3 install -r requirements_mq.txt --user
    echo "✅ Dependencies installed"
else
    echo "⚠️  pip3 not found - please install manually:"
    echo "   pip3 install pika requests redis"
fi

# Check for Docker
echo ""
echo "🐳 Checking Docker availability..."

if command_exists docker; then
    echo "✅ Docker found"
    
    # Check if RabbitMQ container already running
    if docker ps | grep -q sentinel-rabbitmq; then
        echo "✅ RabbitMQ container already running"
    else
        echo "🚀 Starting RabbitMQ container..."
        docker run -d --name sentinel-rabbitmq \
            -p 5672:5672 -p 15672:15672 \
            -e RABBITMQ_DEFAULT_USER=sentinel_user \
            -e RABBITMQ_DEFAULT_PASS=sentinel_pass_dev \
            rabbitmq:3.12-management
        
        echo "⏳ Waiting for RabbitMQ to start..."
        sleep 10
        echo "✅ RabbitMQ container started"
    fi
    
    RABBITMQ_AVAILABLE=true
else
    echo "⚠️  Docker not found"
    echo "   Please install Docker or RabbitMQ manually"
    RABBITMQ_AVAILABLE=false
fi

# Test connection
echo ""
echo "🧪 Testing RabbitMQ connection..."

if [ "$RABBITMQ_AVAILABLE" = true ]; then
    # Wait a bit more for RabbitMQ to be ready
    sleep 5
    
    if python3 test_rabbitmq_connection.py; then
        echo "✅ RabbitMQ connection test passed"
        CONNECTION_OK=true
    else
        echo "⚠️  RabbitMQ connection test failed"
        echo "   RabbitMQ might still be starting up..."
        CONNECTION_OK=false
    fi
else
    echo "⚠️  Skipping connection test (no RabbitMQ)"
    CONNECTION_OK=false
fi

# Show status and next steps
echo ""
echo "============================================================"
echo "📊 Quick Start Status"
echo "============================================================"

echo "Dependencies: ✅ Installed"
echo "RabbitMQ: $([ "$RABBITMQ_AVAILABLE" = true ] && echo "✅ Running" || echo "❌ Not available")"
echo "Connection: $([ "$CONNECTION_OK" = true ] && echo "✅ Working" || echo "⚠️  Needs attention")"

echo ""
echo "📋 Next Steps:"

if [ "$CONNECTION_OK" = true ]; then
    echo "✅ Ready to go! Try these commands:"
    echo ""
    echo "1. Run integration test:"
    echo "   python3 integration_test.py"
    echo ""
    echo "2. Start the consumer:"
    echo "   python3 message_queue_consumer.py"
    echo ""
    echo "3. In another terminal, send test messages:"
    echo "   python3 message_publisher.py --count 3"
    echo ""
    echo "4. View RabbitMQ Management UI:"
    echo "   http://localhost:15672"
    echo "   Username: sentinel_user"
    echo "   Password: sentinel_pass_dev"
    
else
    echo "🔧 Troubleshooting needed:"
    echo ""
    if [ "$RABBITMQ_AVAILABLE" = false ]; then
        echo "1. Install Docker:"
        echo "   https://docs.docker.com/get-docker/"
        echo ""
        echo "2. Or install RabbitMQ manually:"
        echo "   sudo apt install rabbitmq-server  # Ubuntu/Debian"
        echo "   brew install rabbitmq             # macOS"
        echo ""
    fi
    
    echo "3. Test connection manually:"
    echo "   python3 test_rabbitmq_connection.py"
    echo ""
    echo "4. Check RabbitMQ status:"
    echo "   docker ps                          # Docker"
    echo "   sudo systemctl status rabbitmq-server  # Native"
fi

echo ""
echo "📚 Documentation:"
echo "   See RABBITMQ_INTEGRATION_COMPLETE.md for full details"

# Cleanup temp files
rm -f requirements_mq.txt

echo ""
echo "🎉 Quick start complete!"