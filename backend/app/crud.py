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