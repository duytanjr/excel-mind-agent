"""
Security & Cryptography Services - Handles secure password hashing and JWT token operations.
Implements NIST/OWASP compliant PBKDF2 password hashing and HS256 JWT encoding/decoding.
Uses constant-time comparison to protect against timing attacks.
"""

import os
import hmac
import hashlib
import logging
from datetime import datetime, timedelta
from typing import Optional, Union
import jwt

from backend.app.config import settings

logger = logging.getLogger(__name__)

# Security constants
ALGORITHM = "HS256"
PBKDF2_ITERATIONS = 100000
SALT_SIZE_BYTES = 32


def hash_password(password: str) -> str:
    """
    Hashes a plain-text password using PBKDF2-HMAC (SHA-256) with a random salt.
    Returns a secure string formatted as: pbkdf2_sha256$iterations$salt$hash
    """
    # Generate secure random salt
    salt = os.urandom(SALT_SIZE_BYTES).hex()
    
    # Hash password
    pwd_bytes = password.encode("utf-8")
    salt_bytes = salt.encode("utf-8")
    
    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        pwd_bytes,
        salt_bytes,
        PBKDF2_ITERATIONS
    ).hex()
    
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${hashed}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifies a plain password against its PBKDF2 hashed version.
    Uses constant-time comparison (hmac.compare_digest) to prevent timing attacks.
    """
    try:
        if not hashed_password or "$" not in hashed_password:
            return False
            
        parts = hashed_password.split("$")
        if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
            logger.warning("Unsupported or invalid password hash format.")
            return False
            
        _, iterations_str, salt, original_hash = parts
        iterations = int(iterations_str)
        
        pwd_bytes = plain_password.encode("utf-8")
        salt_bytes = salt.encode("utf-8")
        
        # Calculate new hash using the same salt and iterations
        new_hash = hashlib.pbkdf2_hmac(
            "sha256",
            pwd_bytes,
            salt_bytes,
            iterations
        ).hex()
        
        # Secure constant-time comparison
        return hmac.compare_digest(new_hash.encode("utf-8"), original_hash.encode("utf-8"))
    except Exception as e:
        logger.error(f"Error verifying password: {e}")
        return False


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Generates a secure HS256 JWT access token.
    Contains payload claims and expiration timestamp.
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        
    to_encode.update({"exp": expire})
    
    # Encode with HS256 using application's SECRET_KEY
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[dict]:
    """
    Decodes a JWT access token, verifying its signature and expiration.
    Returns the payload dictionary if valid, or None if expired or invalid.
    """
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("JWT token signature has expired.")
        return None
    except jwt.PyJWTError as e:
        logger.warning(f"Invalid JWT token signature: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error decoding token: {e}")
        return None
