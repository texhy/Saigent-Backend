# Database Connection Guide

## ✅ Database Setup Complete!

Your database `saigent_db` has been created successfully with:
- User: `saigent_user`
- Password: `saigent_secure_password_2024` (from setup_database.sql)
- Extensions: `pgvector`, `pg_trgm`

---

## 🔌 Connection Methods

### Method 1: Command Line (psql)

```bash
# Connect as postgres user
sudo -u postgres psql -d saigent_db

# Or connect as saigent_user
psql -h localhost -U saigent_user -d saigent_db
# Password: saigent_secure_password_2024
```

**Useful psql commands:**
```sql
\l              -- List all databases
\dt              -- List all tables
\dx              -- List all extensions
\du              -- List all users
\d table_name    -- Describe a table
\q               -- Quit
```

---

### Method 2: GUI Tools

#### **pgAdmin 4** (Recommended)
```bash
# Install pgAdmin
sudo apt update
sudo apt install pgadmin4

# Or download from: https://www.pgadmin.org/download/
```

**Connection Settings:**
- **Host**: `localhost`
- **Port**: `5432`
- **Database**: `saigent_db`
- **Username**: `saigent_user`
- **Password**: `saigent_secure_password_2024`

#### **DBeaver** (Free, Cross-platform)
```bash
# Install DBeaver
sudo snap install dbeaver-ce

# Or download from: https://dbeaver.io/download/
```

**Connection Settings:**
- **Host**: `localhost`
- **Port**: `5432`
- **Database**: `saigent_db`
- **Username**: `saigent_user`
- **Password**: `saigent_secure_password_2024`
- **Driver**: PostgreSQL

#### **DataGrip** (JetBrains - Paid, Free for students)
- Download from: https://www.jetbrains.com/datagrip/
- Same connection settings as above

#### **TablePlus** (macOS/Linux - Paid, Free trial)
- Download from: https://tableplus.com/
- Same connection settings as above

---

## 🔍 Verify Database Setup

### Check Extensions:
```sql
SELECT * FROM pg_extension;
-- Should show: pgvector, pg_trgm
```

### Check Database:
```sql
SELECT datname FROM pg_database WHERE datname = 'saigent_db';
-- Should return: saigent_db
```

### Check User:
```sql
SELECT usename FROM pg_user WHERE usename = 'saigent_user';
-- Should return: saigent_user
```

### Check Permissions:
```sql
\du saigent_user
-- Should show user with CREATEDB privilege
```

---

## 📊 After Running Migrations

Once you run Django migrations, you'll see these tables:

```sql
-- List all tables
\dt

-- Expected tables:
-- connected_accounts
-- conversations
-- messages
-- knowledge_base
-- knowledge_chunks
-- django_migrations
-- django_session
-- auth_user
-- etc.
```

### View Table Structure:
```sql
\d connected_accounts
\d conversations
\d messages
\d knowledge_base
\d knowledge_chunks
```

---

## 🚀 Quick Test Connection

```bash
# Test connection from command line
psql -h localhost -U saigent_user -d saigent_db -c "SELECT version();"

# Should show PostgreSQL version
```

---

## 🔐 Security Note

**For Production:**
- Change the default password in `setup_database.sql`
- Use strong passwords
- Restrict database access
- Use SSL connections
- Configure firewall rules

**Current password**: `saigent_secure_password_2024`  
**Change it**: `ALTER USER saigent_user WITH PASSWORD 'your_new_secure_password';`

---

## 📚 Next Steps

1. ✅ Database created
2. ⏭️ Run Django migrations: `python manage.py migrate`
3. ⏭️ Create superuser: `python manage.py createsuperuser`
4. ⏭️ Start developing!

---

## 🐛 Troubleshooting

### "Connection refused"
```bash
# Check PostgreSQL is running
sudo systemctl status postgresql

# Start if needed
sudo systemctl start postgresql
```

### "Password authentication failed"
- Verify password: `saigent_secure_password_2024`
- Check `/etc/postgresql/*/main/pg_hba.conf` for authentication settings

### "Database does not exist"
- Verify database was created: `sudo -u postgres psql -l | grep saigent`
- Re-run setup script if needed

---

## 📞 Quick Reference

**Connection String:**
```
postgresql://saigent_user:saigent_secure_password_2024@localhost:5432/saigent_db
```

**Django Settings (already configured):**
```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'saigent_db',
        'USER': 'saigent_user',
        'PASSWORD': 'saigent_secure_password_2024',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}
```

---

Happy database exploring! 🎉

