# Mac Setup Guide - Saigent Backend

This guide will help you set up the Saigent backend on a MacBook with minimal effort.

## Prerequisites

Before starting, ensure you have the following installed:

1. **Python 3.12+** - Check with: `python3 --version`
2. **PostgreSQL** - Database server
3. **Redis** - For Celery task queue
4. **Ollama** - For local LLM inference
5. **ngrok** (optional) - For webhook testing

---

## Step 1: Install Prerequisites

### Install Homebrew (if not already installed)
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

### Install Python 3.12
```bash
brew install python@3.12
```

### Install PostgreSQL
```bash
brew install postgresql@15
brew services start postgresql@15
```

### Install Redis
```bash
brew install redis
brew services start redis
```

### Install Ollama
```bash
# Download and install from https://ollama.ai/download
# Or use Homebrew:
brew install ollama
```

### Install ngrok (for webhook testing)
```bash
brew install ngrok/ngrok/ngrok
```

---

## Step 2: Clone/Download the Project

1. **If using Git:**
   ```bash
   git clone <repository-url>
   cd saigent-backend
   ```

2. **If sharing via ZIP/USB:**
   - Extract the project folder
   - Open Terminal and navigate to the project:
   ```bash
   cd /path/to/saigent-backend
   ```

---

## Step 3: Set Up Python Virtual Environment

```bash
# Create virtual environment
python3.12 -m venv sai_venv

# Activate virtual environment
source sai_venv/bin/activate

# Upgrade pip
pip install --upgrade pip
```

---

## Step 4: Install Python Dependencies

```bash
# Make sure you're in the project directory and virtual environment is activated
pip install -r requirements.txt
```

**Note:** If you encounter issues with `python-magic` on Mac, you may need:
```bash
brew install libmagic
```

---

## Step 5: Set Up PostgreSQL Database

### Create Database and User

1. **Connect to PostgreSQL:**
   ```bash
   psql postgres
   ```

2. **Run the setup script:**
   ```sql
   -- Create database
   CREATE DATABASE saigent_db;
   
   -- Create user
   CREATE USER saigent_user WITH PASSWORD 'saigent_password';
   
   -- Grant privileges
   GRANT ALL PRIVILEGES ON DATABASE saigent_db TO saigent_user;
   
   -- Connect to the database
   \c saigent_db
   
   -- Enable extensions
   CREATE EXTENSION IF NOT EXISTS vector;
   CREATE EXTENSION IF NOT EXISTS pg_trgm;
   
   -- Exit psql
   \q
   ```

   **Or use the provided SQL file:**
   ```bash
   # Edit setup_database.sql with your password, then:
   psql -U postgres -f setup_database.sql
   ```

---

## Step 6: Configure Environment Variables

Create a `.env` file in the `saigent-backend` directory:

```bash
cd saigent-backend
touch .env
```

Add the following to `.env`:

```env
# Django Settings
SECRET_KEY=your-secret-key-here-generate-a-new-one
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database
DB_NAME=saigent_db
DB_USER=saigent_user
DB_PASSWORD=saigent_password
DB_HOST=localhost
DB_PORT=5432

# Encryption Key (generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
ENCRYPTION_KEY=your-encryption-key-here

# Facebook/Instagram API
FB_APP_ID=your-facebook-app-id
FB_APP_SECRET=your-facebook-app-secret
FB_REDIRECT_URI=http://localhost:8000/connectors/instagram/callback/

# Frontend URL
FRONTEND_URL=http://localhost:3000

# Webhook Verification Token
WEBHOOK_VERIFY_TOKEN=my_secret_verify_token_12345

# Ollama Settings
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=saigent:latest

# Embedding Model
EMBEDDING_MODEL=all-MiniLM-L6-v2

# Celery & Redis
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# AI Auto-Send (optional)
AI_AUTO_SEND_ENABLED=False
AI_AUTO_SEND_CONFIDENCE_THRESHOLD=0.90
```

**Generate Secret Key:**
```bash
python3 -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

**Generate Encryption Key:**
```bash
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

---

## Step 7: Set Up Ollama Model

1. **Start Ollama:**
   ```bash
   ollama serve
   ```

2. **In a new terminal, pull the model:**
   ```bash
   ollama pull saigent:latest
   ```
   
   **Note:** If `saigent:latest` doesn't exist, use a compatible model:
   ```bash
   ollama pull llama3.2:3b  # Smaller model, less memory required
   # Then update OLLAMA_MODEL in .env to: llama3.2:3b
   ```

---

## Step 8: Run Database Migrations

```bash
# Make sure virtual environment is activated
source sai_venv/bin/activate

# Run migrations
python manage.py migrate
```

---

## Step 9: Start Services

You'll need **4 terminal windows** running simultaneously:

### Terminal 1: Django Development Server
```bash
cd saigent-backend
source sai_venv/bin/activate
python manage.py runserver
```

### Terminal 2: Celery Worker
```bash
cd saigent-backend
source sai_venv/bin/activate
celery -A saigent_core worker --loglevel=info
```

### Terminal 3: Redis (if not running as service)
```bash
redis-server
```

### Terminal 4: Ollama (if not running as service)
```bash
ollama serve
```

### Terminal 5: ngrok (for webhook testing - optional)
```bash
ngrok http 8000
```

---

## Step 10: Verify Installation

1. **Check Django server:**
   - Open browser: `http://localhost:8000`
   - Should see API root response

2. **Check Celery:**
   - Look for "celery@hostname ready" in Celery terminal

3. **Check Redis:**
   ```bash
   redis-cli ping
   # Should return: PONG
   ```

4. **Check Ollama:**
   ```bash
   curl http://localhost:11434/api/tags
   # Should return list of models
   ```

---

## Troubleshooting

### PostgreSQL Connection Issues
```bash
# Check if PostgreSQL is running
brew services list | grep postgresql

# Start PostgreSQL if not running
brew services start postgresql@15

# Check connection
psql -U saigent_user -d saigent_db
```

### Redis Connection Issues
```bash
# Check if Redis is running
brew services list | grep redis

# Start Redis if not running
brew services start redis

# Test connection
redis-cli ping
```

### Python-magic Issues
```bash
# Install libmagic
brew install libmagic

# Reinstall python-magic
pip uninstall python-magic
pip install python-magic
```

### Ollama Memory Issues
If you get "model requires more system memory" error:
- Use a smaller model: `ollama pull llama3.2:3b`
- Update `OLLAMA_MODEL` in `.env` to `llama3.2:3b`

### Port Already in Use
```bash
# Find process using port 8000
lsof -ti:8000

# Kill process
kill -9 $(lsof -ti:8000)
```

---

## Quick Start Script

Create a `start_all.sh` script for convenience:

```bash
#!/bin/bash

# Start all services
echo "Starting Saigent Backend Services..."

# Start Redis (if not running)
brew services start redis 2>/dev/null || redis-server &

# Start Ollama (if not running)
ollama serve &

# Wait a moment
sleep 2

# Start Django
echo "Starting Django server..."
python manage.py runserver &

# Start Celery
echo "Starting Celery worker..."
celery -A saigent_core worker --loglevel=info &

echo "All services started!"
echo "Django: http://localhost:8000"
echo "Celery: Running in background"
```

Make it executable:
```bash
chmod +x start_all.sh
```

---

## Next Steps

1. **Configure Facebook App:**
   - Get `FB_APP_ID` and `FB_APP_SECRET` from Facebook Developer Portal
   - Update `.env` file

2. **Set up Webhooks:**
   - Use ngrok to expose local server
   - Configure webhook URLs in Facebook Developer Portal
   - See `plans/NGROK_SETUP.md` for details

3. **Test the API:**
   - See `plans/CURL_TESTING_GUIDE.md` for API testing examples

---

## Important Notes

- **Virtual Environment:** Always activate the virtual environment before running commands:
  ```bash
  source sai_venv/bin/activate
  ```

- **Database:** Make sure PostgreSQL is running before starting Django

- **Redis:** Required for Celery task queue

- **Ollama:** Required for AI responses. Make sure the model is pulled and running

- **Environment Variables:** Never commit `.env` file to version control

---

## Getting Help

If you encounter issues:
1. Check the logs in `logs/django.log`
2. Check Celery worker output
3. Verify all services are running
4. Check `.env` file configuration
5. Review error messages in terminal output

---

## Summary Checklist

- [ ] Python 3.12+ installed
- [ ] PostgreSQL installed and running
- [ ] Redis installed and running
- [ ] Ollama installed and model pulled
- [ ] Virtual environment created and activated
- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] Database created and migrations run
- [ ] `.env` file configured
- [ ] Django server running
- [ ] Celery worker running
- [ ] All services verified

---

**You're all set!** 🎉

