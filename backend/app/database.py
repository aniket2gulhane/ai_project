import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base


# Compose DATABASE_URL from env variable if provided (docker-compose sets it)
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://appuser:changeme@db:5432/appdb")


# echo=False to avoid noisy logs
engine = create_engine(DATABASE_URL, future=True, echo=False)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()