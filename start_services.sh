#!/bin/bash

# Saigent Backend - Start All Services
# This script starts Redis, Celery, and Django/Gunicorn

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}🚀 Starting Saigent Backend Services...${NC}\n"

# Check if virtual environment exists
if [ ! -d "sai_venv" ]; then
    echo -e "${RED}❌ Virtual environment not found!${NC}"
    echo "Please create it first: python -m venv sai_venv"
    exit 1
fi

# Activate virtual environment
source sai_venv/bin/activate

# 1. Check/Start Redis
echo -e "${YELLOW}📦 Checking Redis...${NC}"
if redis-cli ping > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Redis is already running${NC}"
else
    echo -e "${YELLOW}⚠️  Redis is not running. Please start it manually:${NC}"
    echo "   redis-server"
    echo "   OR"
    echo "   sudo systemctl start redis"
    echo ""
    read -p "Press Enter after starting Redis, or Ctrl+C to exit..."
fi

# 2. Start Celery Worker (in background)
echo -e "${YELLOW}⚙️  Starting Celery worker...${NC}"
if [ -f "celery.pid" ]; then
    echo -e "${YELLOW}⚠️  Celery PID file exists. Stopping old worker...${NC}"
    kill $(cat celery.pid) 2>/dev/null || true
    rm celery.pid
fi

celery -A saigent_core worker --loglevel=info --detach --logfile=celery.log --pidfile=celery.pid
echo -e "${GREEN}✅ Celery worker started (PID: $(cat celery.pid))${NC}"
echo -e "   Logs: tail -f celery.log"

# 3. Start Django/Gunicorn
echo -e "\n${YELLOW}🌐 Starting Django server...${NC}"
echo -e "${YELLOW}Choose server type:${NC}"
echo "1) Development (python manage.py runserver) - Auto-reload, easier debugging"
echo "2) Production (gunicorn) - Better performance, production-ready"
read -p "Enter choice [1 or 2] (default: 1): " choice
choice=${choice:-1}

if [ "$choice" == "2" ]; then
    echo -e "${GREEN}🚀 Starting Gunicorn (Production)...${NC}"
    echo -e "${YELLOW}Access: http://localhost:8000${NC}"
    echo -e "${YELLOW}Press Ctrl+C to stop${NC}\n"
    gunicorn saigent_core.wsgi:application \
        --bind 0.0.0.0:8000 \
        --workers 4 \
        --timeout 120 \
        --access-logfile - \
        --error-logfile - \
        --reload
else
    echo -e "${GREEN}🚀 Starting Django development server...${NC}"
    echo -e "${YELLOW}Access: http://localhost:8000${NC}"
    echo -e "${YELLOW}Press Ctrl+C to stop${NC}\n"
    python manage.py runserver
fi

