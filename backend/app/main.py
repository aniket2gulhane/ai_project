import os
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
import requests

from .database import SessionLocal, engine, Base
from . import models, schemas, crud, auth

# create tables (good for local development)
Base.metadata.create_all(bind=engine)


app = FastAPI(title="LocalStack API - Clean Backend")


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

#return {"ok": True, "n8n_response": resp_json}