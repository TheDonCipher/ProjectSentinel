#!/bin/bash
# Project Sentinel - Quick Start (Minimal Setup)
# Fast startup for development/testing

set -e

echo "🚀 Project Sentinel - Quick Start"
echo "=================================="

# Quick dependency check
echo "📋 Checking dependencies..."
if ! command -v docker >/dev/null 2>&1; then
    echo "❌ Docker not found. Please install Docker first."
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "❌ Python3 not found. Please install Python 3.8+ first."
    exit 1
fi

echo "✅ Dependencies OK"

# Start only essential services
echo "🐳 Starting essential Docker services..."

# Stop any existing containers
docker stop sentinel-redis sentinel-postgres sentinel-rabbitmq 2>/dev/null || true
docker rm sentinel-redis sentinel-postgres sentinel-rabbitmq 2>/dev/null || true

# Start Redis
docker run -d --name sentinel-redis -p 6379:6379 redis:7-alpine

# Start PostgreSQL
docker run -d --name sentinel-postgres \
  -e POSTGRES_DB=sentinel_db \
  -e POSTGRES_USER=sentinel_user \
  -e POSTGRES_PASSWORD=sentinel_pass \
  -p 5432:5432 \
  postgres:15

# Start RabbitMQ
docker run -d --name sentinel-rabbitmq \
  -e RABBITMQ_DEFAULT_USER=sentinel_user \
  -e RABBITMQ_DEFAULT_PASS=sentinel_pass \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:3.12-management

echo "⏳ Waiting for services to start..."
sleep 10

# Install minimal Python dependencies
echo "🐍 Installing Python dependencies..."
pip3 install --user pika redis requests sqlalchemy psycopg2-binary uvicorn fastapi

# Start backend API
echo "🔗 Starting Backend API..."
cd backend/app
export DATABASE_URL=postgresql://sentinel_user:sentinel_pass@localhost:5432/sentinel_db
export REDIS_URL=redis://localhost:6379/0
nohup python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 > ../../backend.log 2>&1 &
cd ../..

# Start analysis engine
echo "🧠 Starting Analysis Engine..."
cd services/analysis_engine
export RABBITMQ_URL=amqp://sentinel_user:sentinel_pass@localhost:5672/
export BACKEND_URL=http://localhost:8000
nohup python3 message_queue_consumer.py > ../../analysis.log 2>&1 &
cd ../..

echo "⏳ Waiting for services to initialize..."
sleep 5

echo ""
echo "🎉 Quick start complete!"
echo ""
echo "🌐 Access Points:"
echo "   Backend API: http://localhost:8000"
echo "   API Docs:    http://localhost:8000/docs"
echo "   RabbitMQ:    http://localhost:15672 (sentinel_user/sentinel_pass)"
echo ""
echo "📊 Check status: ./status_project_sentinel.sh"
echo "🛑 Stop all:     ./stop_project_sentinel.sh"
echo ""
echo "⚠️  Note: This is a minimal setup. For full features run: ./start_project_sentinel.sh"