-- initial tables for users and workflow activities
-- users table
CREATE TABLE IF NOT EXISTS users (
  id SERIAL PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  hashed_password TEXT NOT NULL,
  full_name TEXT,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);

-- table to record workflow activity per user
CREATE TABLE IF NOT EXISTS workflow_activities (
  id SERIAL PRIMARY KEY,
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  workflow_name TEXT,
  payload JSONB,
  response JSONB,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);