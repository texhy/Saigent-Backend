#!/bin/bash

# Saigent Backend - Stop All Services Script

echo "🛑 Stopping Saigent Backend Services..."
echo ""

# Stop Django
echo "🌐 Stopping Django server..."
pkill -f "manage.py runserver" && echo "   ✅ Django stopped" || echo "   ⚠️  Django was not running"

# Stop Celery
echo "⚙️  Stopping Celery worker..."
pkill -f "celery.*worker" && echo "   ✅ Celery stopped" || echo "   ⚠️  Celery was not running"

# Stop Redis (optional - comment out if you want to keep it running)
# echo "📦 Stopping Redis..."
# brew services stop redis 2>/dev/null || pkill -f "redis-server" && echo "   ✅ Redis stopped" || echo "   ⚠️  Redis was not running"

echo ""
echo "✅ All services stopped!"
echo ""


