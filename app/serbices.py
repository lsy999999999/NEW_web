# app/services.py
from sqlalchemy.orm import Session
from app.models import User
from app.auth import hash_password, verify_password
from fastapi import HTTPException, status

def register_user(db: Session, username: str, password: str, role: str, name: str, contact_info: str):
    db_user = db.query(User).filter(User.username == username).first()
    if db_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists")

    hashed_password = hash_password(password)
    db_user = User(username=username, password_hash=hashed_password, role=role, name=name, contact_info=contact_info)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def login_user(db: Session, username: str, password: str):
    db_user = db.query(User).filter(User.username == username).first()
    if not db_user or not verify_password(password, db_user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    return {"access_token": "dummy_token"}  # Replace with actual JWT logic
