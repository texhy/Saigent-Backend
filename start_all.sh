#!/bin/bash

# Saigent Backend - Start All Services Script
# This script starts all required services for the backend

echo "🚀 Starting Saigent Backend Services..."
echo ""

# Check if virtual environment is activated
if [ -z "$VIRTUAL_ENV" ]; then
    echo "⚠️  Virtual environment not activated!"
    echo "   Please run: source sai_venv/bin/activate"
    exit 1
fi

# Check if we're in the right directory
if [ ! -f "manage.py" ]; then
    echo "⚠️  Not in saigent-backend directory!"
    echo "   Please cd to saigent-backend first"
    exit 1
fi

# Function to check if a service is running
check_service() {
    if pgrep -f "$1" > /dev/null; then
        return 0
    else
        return 1
    fi
}

# Start Redis
echo "📦 Checking Redis..."
if check_service "redis-server"; then
    echo "   ✅ Redis is already running"
else
    echo "   🟡 Starting Redis..."
    if command -v brew &> /dev/null; then
        brew services start redis 2>/dev/null || redis-server &
    else
        redis-server &
    fi
    sleep 1
    echo "   ✅ Redis started"
fi

# Start Django
echo "🌐 Starting Django server..."
if check_service "manage.py runserver"; then
    echo "   ⚠️  Django server is already running"
else
    python manage.py runserver > /dev/null 2>&1 &
    sleep 2
    echo "   ✅ Django server started on http://localhost:8000"
fi

# Start Celery
echo "⚙️  Starting Celery worker..."
if check_service "celery.*worker"; then
    echo "   ⚠️  Celery worker is already running"
else
    celery -A saigent_core worker --loglevel=info > /tmp/celery.log 2>&1 &
    sleep 2
    echo "   ✅ Celery worker started"
fi

echo ""
echo "✅ All services started!"
echo ""
echo "📋 Service Status:"
echo "   - Django:    http://localhost:8000"
echo "   - Celery:    Running (logs: /tmp/celery.log)"
echo "   - Redis:     Running"
echo "   - Qwen LLM:  Via DashScope API (cloud)"
echo ""
echo "💡 To view logs:"
echo "   - Django:    Check terminal output"
echo "   - Celery:    tail -f /tmp/celery.log"
echo ""
echo "🛑 To stop all services:"
echo "   ./stop_all.sh"
echo ""


