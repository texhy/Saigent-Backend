# 🚀 Quick Start Guide

## Prerequisites Checklist

Before starting, ensure you have:
- [x] Python 3.12+ installed
- [ ] PostgreSQL 15+ installed
- [ ] Redis installed
- [ ] Ollama installed with `saigent:latest` model
- [ ] Facebook App created (for OAuth)

---

## Step-by-Step Setup

### 1. Database Setup (5 minutes)

```bash
# Navigate to backend folder
cd /home/hassan/Desktop/Semester\ 7/FYP/saigent-backend

# Run database setup script (will prompt for password)
sudo -u postgres psql -f setup_database.sql

# Expected output:
# CREATE DATABASE
# CREATE ROLE
# GRANT
# CREATE EXTENSION
# CREATE EXTENSION
```

**Note**: The default password in `setup_database.sql` is `saigent_secure_password_2024`. Change it if needed!

### 2. Environment Configuration (2 minutes)

```bash
# Create .env file
cat > .env << 'EOF'
# Django
SECRET_KEY=django-insecure-change-this-in-production
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database
DB_NAME=saigent_db
DB_USER=saigent_user
DB_PASSWORD=saigent_secure_password_2024
DB_HOST=localhost
DB_PORT=5432

# Ollama (Local LLM)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=saigent:latest

# Embeddings (FREE)
EMBEDDING_MODEL=all-MiniLM-L6-v2

# Facebook/Instagram OAuth
FB_APP_ID=your_facebook_app_id_here
FB_APP_SECRET=your_facebook_app_secret_here
FB_REDIRECT_URI=http://localhost:8000/connectors/instagram/callback/
WEBHOOK_VERIFY_TOKEN=my_secret_verify_token_12345

# Frontend
FRONTEND_URL=http://localhost:3000
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Celery/Redis
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# Encryption Key (generate new one!)
ENCRYPTION_KEY=$(python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
EOF

# Generate encryption key
python -c "from cryptography.fernet import Fernet; print('ENCRYPTION_KEY=' + Fernet.generate_key().decode())" >> .env
```

### 3. Virtual Environment & Dependencies (5 minutes)

```bash
# Activate virtual environment (already created)
source sai_venv/bin/activate

# Verify installations (already done)
pip list | grep -E "ollama|sentence-transformers|langchain"

# Should show:
# ollama                    0.1.6
# sentence-transformers     2.2.2
# langchain-community       0.0.20
```

### 4. Run Migrations (1 minute)

```bash
# Create migrations
python manage.py makemigrations

# Apply migrations
python manage.py migrate

# Expected output:
# Running migrations:
#   Applying contenttypes.0001_initial... OK
#   Applying auth.0001_initial... OK
#   Applying connectors.0001_initial... OK
#   Applying messaging.0001_initial... OK
#   Applying knowledge.0001_initial... OK
#   ... etc
```

### 5. Create Superuser (Optional, 1 minute)

```bash
# Create admin user
python manage.py createsuperuser

# Enter:
# Username: admin
# Email: admin@example.com
# Password: (your choice)
```

### 6. Verify Ollama (1 minute)

```bash
# Check Ollama is running
curl http://localhost:11434/api/tags

# Should return JSON with your models:
# {
#   "models": [
#     {
#       "name": "saigent:latest",
#       "size": 4900000000,
#       ...
#     }
#   ]
# }

# If not running, start Ollama:
ollama serve
```

### 7. Start Services (2 minutes)

Open 3 terminals:

**Terminal 1: Django**
```bash
cd /home/hassan/Desktop/Semester\ 7/FYP/saigent-backend
source sai_venv/bin/activate
python manage.py runserver

# Should see:
# Starting development server at http://127.0.0.1:8000/
# Quit the server with CONTROL-C.
```

**Terminal 2: Celery**
```bash
cd /home/hassan/Desktop/Semester\ 7/FYP/saigent-backend
source sai_venv/bin/activate
celery -A saigent_core worker --loglevel=info

# Should see:
# [tasks]
#   . messaging.tasks.process_instagram_message
#   . messaging.tasks.process_messenger_message
#   . messaging.tasks.generate_ai_response
#   . knowledge.tasks.process_website_scraping
# celery@hostname ready.
```

**Terminal 3: Redis** (if not running as service)
```bash
redis-server

# Should see:
# Ready to accept connections
```

### 8. Test the System (5 minutes)

```bash
# Test 1: Health check
curl http://localhost:8000/admin/

# Should return Django admin HTML

# Test 2: Upload knowledge
curl -X POST http://localhost:8000/knowledge/upload/website/ \
  -H "Content-Type: application/json" \
  -H "Cookie: sessionid=test_session" \
  -d '{
    "url": "https://example.com"
  }'

# Should return:
# {"id": 1, "status": "processing", ...}

# Watch Celery logs for:
# 📄 Scraping website: https://example.com
# 📊 Loading embedding model: all-MiniLM-L6-v2
# ✅ Embedding model loaded successfully
# 🔢 Generating embeddings for X chunks
# ✅ Website processing complete!

# Test 3: Simulate webhook
curl -X POST http://localhost:8000/messaging/webhook/instagram/ \
  -H "Content-Type: application/json" \
  -d '{
    "entry": [{
      "messaging": [{
        "sender": {"id": "test_sender_123"},
        "recipient": {"id": "test_recipient_456"},
        "timestamp": 1234567890,
        "message": {
          "mid": "test_msg_001",
          "text": "Hello, what are your prices?"
        }
      }]
    }]
  }'

# Watch Celery logs for:
# 🔄 Processing Instagram message...
# 🤖 Generating AI response...
# 🎯 Detected intent: pricing_inquiry
# 📚 Retrieved X chunks from knowledge base
# ✅ AI response generated
# (Note: Sending will fail without real account, but generation works!)
```

---

## ✅ Verification Checklist

After setup, verify:

- [ ] PostgreSQL database `saigent_db` exists
- [ ] Django server runs without errors
- [ ] Celery worker connects and shows tasks
- [ ] Redis accepts connections
- [ ] Ollama responds to API calls
- [ ] Knowledge upload works (check Celery logs)
- [ ] Embedding model loads successfully
- [ ] AI response generation works (check Celery logs)

---

## 🎯 Next Steps

### For Testing:
1. Set up Facebook App for OAuth
2. Configure webhook URL (use ngrok for local testing)
3. Connect real Instagram/Messenger account
4. Upload your website/documents
5. Send test messages

### For Production:
1. Change `SECRET_KEY` and `ENCRYPTION_KEY`
2. Set `DEBUG=False`
3. Configure proper `ALLOWED_HOSTS`
4. Use production database credentials
5. Set up SSL/HTTPS
6. Configure firewall rules
7. Set up monitoring

---

## 🐛 Troubleshooting

### Database connection error
```bash
# Check PostgreSQL is running
sudo systemctl status postgresql

# Check credentials in .env match setup_database.sql
```

### Celery not connecting
```bash
# Check Redis is running
redis-cli ping  # Should return "PONG"

# Restart Redis if needed
sudo systemctl restart redis
```

### Ollama connection refused
```bash
# Start Ollama
ollama serve

# Or check if it's running
ps aux | grep ollama
```

### Import errors
```bash
# Reinstall dependencies
pip install -r requirements.txt
```

---

## 📚 Documentation

- **Full Implementation**: `IMPLEMENTATION_COMPLETE.md`
- **Ollama Setup**: `OLLAMA_MIGRATION_GUIDE.md`
- **Phase Details**: `PHASE5_COMPLETE.md`
- **API Docs**: `MVP_IMPLEMENTATION_PLAN.md`

---

## 🎉 You're Ready!

If all checks pass, your system is ready to:
- Connect Instagram and Messenger accounts
- Receive and process messages
- Generate AI responses using your fine-tuned model
- Build knowledge base from websites
- Track analytics and performance

**Total setup time**: ~20 minutes

**Happy building!** 🚀
