import os
from passlib.hash import bcrypt

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def hash_password(pw: str) -> str:
    return bcrypt.hash(pw)

def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.verify(pw, hashed)
    except Exception:
        return False
