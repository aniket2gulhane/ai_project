Quick summary / what you'll get


docker-compose.yml for services:


db — Postgres (data persisted)


n8n — n8n workflow engine (uses same Postgres DB)


backend — FastAPI app (auth, user + workflow endpoints)


frontend — Next.js app (signup/login + call backend)




.env.example containing required env vars


Backend code:


SQLAlchemy models, DB init SQL, JWT auth, password hashing (bcrypt), endpoints:


POST /auth/signup — create user (stores hashed password)


POST /auth/login — returns JWT access token


POST /workflows/trigger — authenticated endpoint that forwards a request to n8n webhook (or n8n REST) and records activity in workflow_activities table


GET /me — basic user info check






DB script init.sql to create users and workflow_activities tables (and n8n tables left to n8n migrations — we point n8n to same DB)


Frontend (Next.js) with pages:


/signup — signup form


/login — login form, stores JWT in localStorage


/ — protected page to call /workflows/trigger




Instructions to run: cp .env.example .env update passwords, docker compose up --build



File tree (what to create)
project-root/
├─ docker-compose.yml
├─ .env.example
├─ backend/
│  ├─ Dockerfile
│  ├─ requirements.txt
│  ├─ app/
│  │  ├─ main.py
│  │  ├─ database.py
│  │  ├─ models.py
│  │  ├─ schemas.py
│  │  ├─ crud.py
│  │  ├─ auth.py
│  │  └─ init_db.sql
├─ frontend/
│  ├─ Dockerfile
│  ├─ package.json
│  └─ pages/
│     ├─ index.js
│     ├─ signup.js
│     └─ login.js
└─ README.md


1) docker-compose.yml
Create docker-compose.yml at project root:
version: "3.8"
services:
  db:
    image: postgres:15-alpine
    container_name: local_postgres
    restart: unless-stopped
    env_file:
      - .env
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./backend/app/init_db.sql:/docker-entrypoint-initdb.d/init_db.sql:ro
    ports:
      - "5432:5432"

  n8n:
    image: n8nio/n8n:latest
    container_name: local_n8n
    restart: unless-stopped
    env_file:
      - .env
    environment:
      # n8n DB config: point to same Postgres so workflows and credentials persist
      DB_TYPE: postgres
      DB_POSTGRESDB_HOST: db
      DB_POSTGRESDB_PORT: 5432
      DB_POSTGRESDB_DATABASE: ${POSTGRES_DB}
      DB_POSTGRESDB_USER: ${POSTGRES_USER}
      DB_POSTGRESDB_PASSWORD: ${POSTGRES_PASSWORD}
      N8N_BASIC_AUTH_ACTIVE: "true"
      N8N_BASIC_AUTH_USER: ${N8N_BASIC_AUTH_USER}
      N8N_BASIC_AUTH_PASSWORD: ${N8N_BASIC_AUTH_PASSWORD}
      # Expose n8n web UI on 5678
      GENERIC_TIMEZONE: "UTC"
    ports:
      - "5678:5678"
    depends_on:
      - db
    volumes:
      - n8n_data:/home/node/.n8n

  backend:
    build:
      context: ./backend
    container_name: local_fastapi
    restart: unless-stopped
    env_file:
      - .env
    environment:
      - DATABASE_URL=postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB}
      - JWT_SECRET=${JWT_SECRET}
      - N8N_BASE_URL=http://n8n:5678
      - N8N_BASIC_AUTH_USER=${N8N_BASIC_AUTH_USER}
      - N8N_BASIC_AUTH_PASSWORD=${N8N_BASIC_AUTH_PASSWORD}
    ports:
      - "8000:8000"
    depends_on:
      - db
      - n8n
    volumes:
      - ./backend/app:/app

  frontend:
    build:
      context: ./frontend
    container_name: local_nextjs
    restart: unless-stopped
    env_file:
      - .env
    environment:
      - NEXT_PUBLIC_API_BASE=http://localhost:8000
    ports:
      - "3000:3000"
    depends_on:
      - backend

volumes:
  db_data:
  n8n_data:


2) .env.example
Copy to .env and edit secrets.
# Postgres (Supabase-like)
POSTGRES_USER=appuser
POSTGRES_PASSWORD=changeme
POSTGRES_DB=appdb

# JWT for backend
JWT_SECRET=supersecret_jwt_key_change_me

# n8n basic auth credentials
N8N_BASIC_AUTH_USER=n8nadmin
N8N_BASIC_AUTH_PASSWORD=n8npass

# Backend settings (not necessary to set in .env; kept for clarity)
# DATABASE_URL will be composed by docker-compose; if you run backend locally adjust accordingly

# Optional: change ports if needed


3) Backend — Dockerfile & deps
Create backend/Dockerfile:
FROM python:3.11-slim
WORKDIR /app

# system deps for bcrypt
RUN apt-get update && apt-get install -y build-essential gcc libpq-dev && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app /app

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

backend/requirements.txt:
fastapi
uvicorn[standard]
SQLAlchemy>=1.4
psycopg2-binary
pydantic
python-jose[cryptography]
passlib[bcrypt]
requests
alembic==1.11.1  # optional if you want migrations later


4) Backend app code
Put these files under backend/app/.
backend/app/init_db.sql
(Executed on Postgres container init — creates users and workflow_activities)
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


Note: n8n will create its own tables when it runs pointing at the same DB.


backend/app/database.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://appuser:changeme@db:5432/appdb")

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()


backend/app/models.py
from sqlalchemy import Column, Integer, String, Text, TIMESTAMP, func
from sqlalchemy.dialects.postgresql import JSONB
from .database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(Text, nullable=False)
    full_name = Column(String, nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

class WorkflowActivity(Base):
    __tablename__ = "workflow_activities"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False)
    workflow_name = Column(String, nullable=True)
    payload = Column(JSONB)
    response = Column(JSONB)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())


backend/app/schemas.py
from pydantic import BaseModel, EmailStr
from typing import Optional, Any

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None

class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: Optional[str] = None

    class Config:
        orm_mode = True

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

class WorkflowTrigger(BaseModel):
    workflow_name: str
    payload: Optional[Any] = None


backend/app/auth.py
import os
from datetime import datetime, timedelta
from passlib.context import CryptContext
from jose import jwt, JWTError

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
SECRET_KEY = os.getenv("JWT_SECRET", "change_this_secret")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def decode_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


backend/app/crud.py
from sqlalchemy.orm import Session
from . import models
from .auth import get_password_hash

def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def create_user(db: Session, email: str, password: str, full_name: str | None = None):
    hashed = get_password_hash(password)
    user = models.User(email=email, hashed_password=hashed, full_name=full_name)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def record_workflow_activity(db: Session, user_id: int, workflow_name: str, payload: dict, response: dict):
    wa = models.WorkflowActivity(user_id=user_id, workflow_name=workflow_name, payload=payload, response=response)
    db.add(wa)
    db.commit()
    db.refresh(wa)
    return wa


backend/app/main.py
This is the FastAPI app entrypoint.
from fastapi import FastAPI, Depends, HTTPException, status, Header
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
import os, requests

from .database import SessionLocal, engine, Base
from . import models, schemas, crud, auth

# create tables if they don't exist (useful for dev)
Base.metadata.create_all(bind=engine)

app = FastAPI(title="LocalStack API")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = auth.decode_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication")
    email = payload["sub"]
    user = crud.get_user_by_email(db, email)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

@app.post("/auth/signup", response_model=schemas.UserOut)
def signup(data: schemas.UserCreate, db: Session = Depends(get_db)):
    existing = crud.get_user_by_email(db, data.email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = crud.create_user(db, data.email, data.password, data.full_name)
    return user

@app.post("/auth/login", response_model=schemas.Token)
def login(form_data: schemas.UserCreate, db: Session = Depends(get_db)):
    # Using UserCreate so it accepts email/password
    user = crud.get_user_by_email(db, form_data.email)
    if not user or not auth.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    token = auth.create_access_token({"sub": user.email})
    return {"access_token": token, "token_type": "bearer"}

@app.get("/me", response_model=schemas.UserOut)
def read_me(current_user = Depends(get_current_user)):
    return current_user

@app.post("/workflows/trigger")
def trigger_workflow(payload: schemas.WorkflowTrigger, current_user = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Trigger an n8n webhook-based workflow or call n8n REST on behalf of user.
    Assumes you create a webhook in n8n that accepts POST at /webhook/{id}
    The frontend sends { workflow_name, payload } - map it to appropriate webhook URL.
    """
    N8N_BASE = os.getenv("N8N_BASE_URL", "http://n8n:5678")
    # Map workflow_name to webhook path — modify this mapping as you create workflows in n8n
    workflow_map = {
        # Example: "hello": "/webhook/my-hello-workflow"
        # you need to create these webhooks in your n8n UI and copy the paths here
        "example": "/webhook/example"
    }
    if payload.workflow_name not in workflow_map:
        raise HTTPException(status_code=404, detail="Unknown workflow")

    webhook_path = workflow_map[payload.workflow_name]
    url = f"{N8N_BASE}{webhook_path}"

    # n8n basic auth (container-level)
    n8n_user = os.getenv("N8N_BASIC_AUTH_USER")
    n8n_pass = os.getenv("N8N_BASIC_AUTH_PASSWORD")

    try:
        resp = requests.post(url, json={"user_id": current_user.id, "input": payload.payload}, auth=(n8n_user, n8n_pass))
        try:
            resp_json = resp.json()
        except Exception:
            resp_json = {"text": resp.text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to call n8n: {e}")

    # record activity
    crud.record_workflow_activity(db, current_user.id, payload.workflow_name, payload.payload or {}, resp_json)
    return {"ok": True, "n8n_response": resp_json}

Notes:


The workflow_map is a simple dictionary mapping friendly names to your n8n webhook paths. When you create a webhook in n8n (use the Webhook node), you’ll see the endpoint path (e.g. /webhook/example). Add entries here for each workflow.


n8n basic auth credentials are taken from env and used for HTTP basic auth when calling n8n.



5) Frontend (Next.js) — Dockerfile & minimal pages
frontend/Dockerfile:
FROM node:20-alpine
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci
COPY . .
EXPOSE 3000
CMD ["npm", "run", "dev"]

frontend/package.json (minimal):
{
  "name": "local-next-frontend",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "dev": "next dev -H 0.0.0.0 -p 3000",
    "build": "next build",
    "start": "next start -p 3000"
  },
  "dependencies": {
    "next": "14.0.0",
    "react": "18.2.0",
    "react-dom": "18.2.0"
  }
}


If your next versions differ, adjust accordingly. The code below uses simple client-side pages (no SSR auth required).

Create frontend/pages/signup.js:
import { useState } from "react";
import Router from "next/router";

export default function Signup() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState("");

  const API = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const res = await fetch(`${API}/auth/signup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password, full_name: fullName })
    });
    if (res.ok) {
      Router.push("/login");
    } else {
      const txt = await res.json();
      setError(txt.detail || "Signup failed");
    }
  };

  return (
    <div style={{ padding: 20 }}>
      <h2>Sign up</h2>
      <form onSubmit={handleSubmit}>
        <div><input placeholder="Full name" value={fullName} onChange={e=>setFullName(e.target.value)} /></div>
        <div><input placeholder="Email" value={email} onChange={e=>setEmail(e.target.value)} /></div>
        <div><input placeholder="Password" type="password" value={password} onChange={e=>setPassword(e.target.value)} /></div>
        <button type="submit">Sign up</button>
      </form>
      {error && <div style={{color:'red'}}>{error}</div>}
    </div>
  );
}

Create frontend/pages/login.js:
import { useState } from "react";
import Router from "next/router";

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const API = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const res = await fetch(`${API}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password })
    });
    if (res.ok) {
      const json = await res.json();
      localStorage.setItem("token", json.access_token);
      Router.push("/");
    } else {
      const txt = await res.json();
      setError(txt.detail || "Login failed");
    }
  };

  return (
    <div style={{ padding: 20 }}>
      <h2>Login</h2>
      <form onSubmit={handleSubmit}>
        <div><input placeholder="Email" value={email} onChange={e=>setEmail(e.target.value)} /></div>
        <div><input placeholder="Password" type="password" value={password} onChange={e=>setPassword(e.target.value)} /></div>
        <button type="submit">Login</button>
      </form>
      {error && <div style={{color:'red'}}>{error}</div>}
    </div>
  );
}

Create frontend/pages/index.js (protected page and trigger UI):
import { useEffect, useState } from "react";

export default function Home() {
  const API = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";
  const [user, setUser] = useState(null);
  const [workflowName, setWorkflowName] = useState("example");
  const [payload, setPayload] = useState("{}");
  const [result, setResult] = useState(null);

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (!token) {
      window.location.href = "/login";
      return;
    }
    fetch(`${API}/me`, {
      headers: { Authorization: `Bearer ${token}` }
    }).then(async (r) => {
      if (!r.ok) {
        localStorage.removeItem("token");
        window.location.href = "/login";
        return;
      }
      const j = await r.json();
      setUser(j);
    });
  }, []);

  const trigger = async () => {
    const token = localStorage.getItem("token");
    let parsed;
    try { parsed = JSON.parse(payload); } catch (e) { parsed = { raw: payload }; }
    const res = await fetch(`${API}/workflows/trigger`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ workflow_name: workflowName, payload: parsed })
    });
    const j = await res.json();
    setResult(j);
  };

  if (!user) return <div>Loading...</div>;

  return (
    <div style={{ padding: 20 }}>
      <h2>Welcome, {user.email}</h2>
      <div>
        <label>Workflow name (example)</label>
        <input value={workflowName} onChange={(e)=>setWorkflowName(e.target.value)} />
      </div>
      <div>
        <label>Payload (JSON)</label>
        <textarea rows={6} cols={60} value={payload} onChange={(e)=>setPayload(e.target.value)} />
      </div>
      <button onClick={trigger}>Trigger Workflow</button>
      {result && (
        <pre style={{ background: "#f0f0f0", padding: 10 }}>{JSON.stringify(result, null, 2)}</pre>
      )}
    </div>
  );
}


6) How n8n workflows connect


Start the stack (docker compose up --build) and open n8n UI at http://localhost:5678 (use N8N_BASIC_AUTH_USER and N8N_BASIC_AUTH_PASSWORD from .env).


Create a new workflow in n8n. Use a Webhook node. Configure the webhook:


HTTP Method: POST


Path: example (so the webhook endpoint will be /webhook/example — matches the workflow_map in backend)




Add nodes to process incoming JSON. The Webhook receives {"user_id":..., "input":...} from FastAPI forward.


Save and activate workflow. Test by using the frontend to trigger.



If you want per-user workflows or advanced per-user isolation, you'll need to extend backend to create/manage workflows via n8n API or implement a multi-tenant scheme; open-source n8n is single-tenant by default — but this approach lets the backend gate who can call which workflows.


7) Run the stack (instructions)


Create files as above.


Copy .env.example → .env and set secure passwords.


Start the stack:


docker compose up --build



Visit:


Frontend: http://localhost:3000


Backend API docs: http://localhost:8000/docs (FastAPI OpenAPI UI)


n8n UI: http://localhost:5678 (use basic auth)





8) Additional notes, optional improvements & security


Passwords & secrets: Change JWT_SECRET, POSTGRES_PASSWORD, and N8N_BASIC_AUTH_PASSWORD to strong secrets before using outside local dev.


HTTPS & production: For production, don't expose n8n with basic auth + public URL — use proper auth proxies and HTTPS.


n8n multi-user: The free n8n doesn't provide multi-user isolation. This architecture proxies calls through FastAPI, which enforces auth and logs activity. If you need a user to directly log in to the n8n UI, consider n8n.cloud (hosted) or the enterprise edition.


Database migrations: I included a simple init_db.sql for local dev. For production use Alembic or SQL migrations.


Role-based access: If you need RBAC for which workflows a user can trigger, add a user_workflow_permissions DB table and check that in /workflows/trigger.


CORS: If you run frontend separately from backend hostnames, add CORS config (FastAPI from fastapi.middleware.cors import CORSMiddleware) — in the dev docker compose the frontend calls http://localhost:8000 so it should work.



9) If you want — next steps I can do now (pick any)


Add role/permission table and enforce per-workflow permission checks.


Add an admin UI to register workflow mappings (so you don't need to edit workflow_map in code).


Make the frontend prettier and use React Query for network calls.


Add Alembic migrations and docker-compose service for pgAdmin.


Add TLS + Traefik reverse proxy for local HTTPS.


Tell me which of the above you want and I’ll expand the files immediately (I will produce the files inline here so you can copy/paste).