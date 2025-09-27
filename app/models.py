# app/models.py
from sqlalchemy import Column, Integer, String
from app.db import Base

class User(Base):
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    password_hash = Column(String)
    role = Column(String)  # student, teacher, admin
    name = Column(String)
    contact_info = Column(String)
