-- Create database
CREATE DATABASE saigent_db;

-- Create user
CREATE USER saigent_user WITH PASSWORD 'password';

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE saigent_db TO saigent_user;

-- Connect to the database
\c saigent_db

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Enable pg_trgm for text similarity
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Grant schema privileges
GRANT ALL ON SCHEMA public TO saigent_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO saigent_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO saigent_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO saigent_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO saigent_user;

