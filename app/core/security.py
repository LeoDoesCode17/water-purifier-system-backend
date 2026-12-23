# app/core/security.py

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import hashlib

hasher = PasswordHasher()

def hash_password(plain_password: str) -> str:
    return hasher.hash(plain_password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return hasher.verify(hash=hashed_password, password=plain_password)
    except VerifyMismatchError:
        return False

def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
