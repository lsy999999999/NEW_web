# app/main.py
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from app import models, schemas, services
from app.db import get_db

app = FastAPI()

# 用户注册接口
@app.post("/register")
def register_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    return services.register_user(db=db, **user.dict())

# 用户登录接口
@app.post("/login")
def login_user(user: schemas.UserLogin, db: Session = Depends(get_db)):
    return services.login_user(db=db, **user.dict())
