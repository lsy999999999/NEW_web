# app/schemas.py
from pydantic import BaseModel

class UserCreate(BaseModel):
    username: str
    password: str
    role: str  # student, teacher, admin
    name: str
    contact_info: str

class UserLogin(BaseModel):
    username: str
    password: str
