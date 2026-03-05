# 🚀 Running All Services

## Overview

You need to run **3 services** simultaneously:
1. **Redis** - Message broker for Celery
2. **Celery Worker** - Processes async tasks (webhooks, AI responses)
3. **Django Server** - Main API server (gunicorn or runserver)

---

## 📋 Quick Start (Development)

### Terminal 1: Redis
```bash
# Check if Redis is already running
redis-cli ping

# If not running, start Redis
redis-server

# Or if installed as service:
sudo systemctl start redis
```

### Terminal 2: Celery Worker
```bash
cd /home/hassan/Desktop/Semester\ 7/FYP/saigent-backend
source sai_venv/bin/activate
celery -A saigent_core worker --loglevel=info
```

### Terminal 3: Django Server (Development)
```bash
cd /home/hassan/Desktop/Semester\ 7/FYP/saigent-backend
source sai_venv/bin/activate
python manage.py runserver
```

**Access:** http://localhost:8000

---

## 🏭 Production Setup (Recommended)

### Terminal 1: Redis
```bash
# Start Redis (if not running as service)
redis-server

# Or use systemd:
sudo systemctl start redis
sudo systemctl enable redis  # Auto-start on boot
```

### Terminal 2: Celery Worker
```bash
cd /home/hassan/Desktop/Semester\ 7/FYP/saigent-backend
source sai_venv/bin/activate
celery -A saigent_core worker --loglevel=info --concurrency=4
```

**Options:**
- `--loglevel=info` - Logging level (debug, info, warning, error)
- `--concurrency=4` - Number of worker processes (adjust based on CPU)
- `--pool=prefork` - Process pool (default, good for CPU-bound tasks)
- `--pool=gevent` - Gevent pool (good for I/O-bound tasks)

### Terminal 3: Django Server (Gunicorn - Production)
```bash
cd /home/hassan/Desktop/Semester\ 7/FYP/saigent-backend
source sai_venv/bin/activate
gunicorn saigent_core.wsgi:application --bind 0.0.0.0:8000 --workers 4 --timeout 120 --access-logfile - --error-logfile -
```

**Gunicorn Options:**
- `--bind 0.0.0.0:8000` - Listen on all interfaces, port 8000
- `--workers 4` - Number of worker processes (2-4x CPU cores)
- `--timeout 120` - Request timeout in seconds
- `--access-logfile -` - Log to stdout
- `--error-logfile -` - Error log to stdout
- `--reload` - Auto-reload on code changes (development only)

---

## 🔧 Advanced Gunicorn Configuration

### Using Config File (Recommended)

Create `gunicorn_config.py`:
```python
# gunicorn_config.py
bind = "0.0.0.0:8000"
workers = 4
worker_class = "sync"
worker_connections = 1000
timeout = 120
keepalive = 5
max_requests = 1000
max_requests_jitter = 50
accesslog = "-"
errorlog = "-"
loglevel = "info"
```

**Run with config:**
```bash
gunicorn saigent_core.wsgi:application -c gunicorn_config.py
```

---

## 🎯 All-in-One Script (Development)

Create `start_dev.sh`:
```bash
#!/bin/bash

# Start Redis (if not running)
if ! redis-cli ping > /dev/null 2>&1; then
    echo "Starting Redis..."
    redis-server --daemonize yes
fi

# Start Celery Worker (background)
echo "Starting Celery worker..."
cd /home/hassan/Desktop/Semester\ 7/FYP/saigent-backend
source sai_venv/bin/activate
celery -A saigent_core worker --loglevel=info --detach --logfile=celery.log --pidfile=celery.pid

# Start Django server
echo "Starting Django server..."
python manage.py runserver
```

**Make executable:**
```bash
chmod +x start_dev.sh
./start_dev.sh
```

---

## 🛑 Stopping Services

### Stop Celery Worker
```bash
# If running in foreground: Ctrl+C

# If running in background:
pkill -f "celery.*saigent_core"

# Or using PID file:
kill $(cat celery.pid)
```

### Stop Gunicorn
```bash
# Find process
ps aux | grep gunicorn

# Kill process
pkill -f gunicorn

# Or gracefully:
kill -HUP $(cat gunicorn.pid)  # Reload
kill -TERM $(cat gunicorn.pid)  # Graceful shutdown
```

### Stop Redis
```bash
# If running as service:
sudo systemctl stop redis

# If running manually:
redis-cli shutdown
```

---

## ✅ Verification

### Check Redis
```bash
redis-cli ping
# Should return: PONG
```

### Check Celery
```bash
# Check if worker is running
ps aux | grep celery

# Check Celery status
celery -A saigent_core inspect active
```

### Check Django/Gunicorn
```bash
# Check if server is running
curl http://localhost:8000/admin/

# Or check process
ps aux | grep gunicorn
# or
ps aux | grep "manage.py runserver"
```

---

## 📊 Monitoring

### Celery Monitoring
```bash
# List active tasks
celery -A saigent_core inspect active

# List registered tasks
celery -A saigent_core inspect registered

# Check worker stats
celery -A saigent_core inspect stats
```

### Redis Monitoring
```bash
# Connect to Redis CLI
redis-cli

# Check info
INFO

# Monitor commands
MONITOR

# Check keys
KEYS *
```

---

## 🐛 Troubleshooting

### "Connection refused" to Redis
```bash
# Check Redis is running
redis-cli ping

# Start Redis
redis-server
# or
sudo systemctl start redis
```

### Celery not processing tasks
```bash
# Check Celery worker is running
ps aux | grep celery

# Check Celery logs
tail -f celery.log

# Restart Celery
pkill -f celery
celery -A saigent_core worker --loglevel=info
```

### Gunicorn not starting
```bash
# Check if port 8000 is in use
lsof -i :8000

# Kill process on port 8000
kill -9 $(lsof -t -i:8000)

# Try again
gunicorn saigent_core.wsgi:application --bind 0.0.0.0:8000
```

---

## 🚀 Production Deployment

### Using systemd (Recommended)

**Create `/etc/systemd/system/saigent-celery.service`:**
```ini
[Unit]
Description=Saigent Celery Worker
After=network.target redis.service

[Service]
Type=forking
User=hassan
Group=hassan
WorkingDirectory=/home/hassan/Desktop/Semester 7/FYP/saigent-backend
Environment="PATH=/home/hassan/Desktop/Semester 7/FYP/saigent-backend/sai_venv/bin"
ExecStart=/home/hassan/Desktop/Semester\ 7/FYP/saigent-backend/sai_venv/bin/celery -A saigent_core worker --loglevel=info --detach --logfile=/var/log/celery/worker.log --pidfile=/var/run/celery/worker.pid
ExecStop=/bin/kill -s TERM $MAINPID
Restart=always

[Install]
WantedBy=multi-user.target
```

**Create `/etc/systemd/system/saigent-gunicorn.service`:**
```ini
[Unit]
Description=Saigent Gunicorn
After=network.target postgresql.service redis.service

[Service]
Type=notify
User=hassan
Group=hassan
WorkingDirectory=/home/hassan/Desktop/Semester 7/FYP/saigent-backend
Environment="PATH=/home/hassan/Desktop/Semester 7/FYP/saigent-backend/sai_venv/bin"
ExecStart=/home/hassan/Desktop/Semester\ 7/FYP/saigent-backend/sai_venv/bin/gunicorn saigent_core.wsgi:application --bind 0.0.0.0:8000 --workers 4
Restart=always

[Install]
WantedBy=multi-user.target
```

**Enable and start:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable saigent-celery
sudo systemctl enable saigent-gunicorn
sudo systemctl start saigent-celery
sudo systemctl start saigent-gunicorn
```

---

## 📝 Summary

**Development (3 terminals):**
1. `redis-server`
2. `celery -A saigent_core worker --loglevel=info`
3. `python manage.py runserver` OR `gunicorn saigent_core.wsgi:application --bind 0.0.0.0:8000`

**Production:**
1. Redis as service
2. Celery as systemd service
3. Gunicorn as systemd service (or behind nginx)

**All services must be running for the system to work!** ✅

