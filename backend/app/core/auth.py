"""
Authentication and authorization for Project Sentinel API
Bearer token authentication with API keys
"""

from fastapi import HTTPException, status, Depends, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import Optional
import hashlib
import secrets
import logging

from core.database import get_db, User
from core.config import settings

logger = logging.getLogger(__name__)

# Security scheme
security = HTTPBearer()


class AuthenticationError(HTTPException):
    """Custom authentication error"""
    def __init__(self, detail: str = "Invalid authentication credentials"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )


class AuthorizationError(HTTPException):
    """Custom authorization error"""
    def __init__(self, detail: str = "Not enough permissions"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
        )


def generate_api_key() -> str:
    """Generate a secure API key"""
    return secrets.token_urlsafe(32)


def hash_api_key(api_key: str) -> str:
    """Hash an API key for secure storage"""
    return hashlib.sha256(api_key.encode()).hexdigest()


def verify_api_key(stored_hash: str, provided_key: str) -> bool:
    """Verify an API key against stored hash"""
    return hash_api_key(provided_key) == stored_hash


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Security(security),
    db: Session = Depends(get_db)
) -> User:
    """
    Dependency to get current authenticated user from Bearer token
    
    Args:
        credentials: HTTP authorization credentials
        db: Database session
        
    Returns:
        User: Authenticated user object
        
    Raises:
        AuthenticationError: If authentication fails
    """
    if not credentials:
        raise AuthenticationError("Missing authentication credentials")
    
    api_key = credentials.credentials
    if not api_key:
        raise AuthenticationError("Invalid authentication credentials")
    
    # Hash the provided API key
    api_key_hash = hash_api_key(api_key)
    
    # Look up user by API key hash
    user = db.query(User).filter(User.api_key == api_key_hash).first()
    
    if not user:
        logger.warning(f"Authentication failed: Invalid API key")
        raise AuthenticationError("Invalid API key")
    
    if not user.is_active:
        logger.warning(f"Authentication failed: Inactive user {user.email}")
        raise AuthenticationError("Inactive user account")
    
    logger.info(f"User authenticated: {user.email}")
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    Dependency to get current active user
    
    Args:
        current_user: Current authenticated user
        
    Returns:
        User: Active user object
        
    Raises:
        AuthorizationError: If user is inactive
    """
    if not current_user.is_active:
        raise AuthorizationError("Inactive user account")
    
    return current_user


def create_user(db: Session, email: str) -> tuple[User, str]:
    """
    Create a new user with API key
    
    Args:
        db: Database session
        email: User email address
        
    Returns:
        tuple: (User object, API key)
        
    Raises:
        ValueError: If user already exists
    """
    # Check if user already exists
    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        raise ValueError(f"User with email {email} already exists")
    
    # Generate API key
    api_key = generate_api_key()
    api_key_hash = hash_api_key(api_key)
    
    # Create user
    user = User(
        email=email,
        api_key=api_key_hash,
        is_active=True
    )
    
    db.add(user)
    db.commit()
    db.refresh(user)
    
    logger.info(f"Created new user: {email}")
    return user, api_key


def regenerate_api_key(db: Session, user_id: int) -> str:
    """
    Regenerate API key for existing user
    
    Args:
        db: Database session
        user_id: User ID
        
    Returns:
        str: New API key
        
    Raises:
        ValueError: If user not found
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise ValueError(f"User with ID {user_id} not found")
    
    # Generate new API key
    api_key = generate_api_key()
    api_key_hash = hash_api_key(api_key)
    
    # Update user
    user.api_key = api_key_hash
    db.commit()
    
    logger.info(f"Regenerated API key for user: {user.email}")
    return api_key


def deactivate_user(db: Session, user_id: int) -> bool:
    """
    Deactivate a user account
    
    Args:
        db: Database session
        user_id: User ID
        
    Returns:
        bool: True if successful
        
    Raises:
        ValueError: If user not found
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise ValueError(f"User with ID {user_id} not found")
    
    user.is_active = False
    db.commit()
    
    logger.info(f"Deactivated user: {user.email}")
    return True


# Optional: Admin-only decorator
def require_admin(current_user: User = Depends(get_current_active_user)) -> User:
    """
    Dependency to require admin permissions
    
    Args:
        current_user: Current authenticated user
        
    Returns:
        User: Admin user object
        
    Raises:
        AuthorizationError: If user is not admin
    """
    # For now, check if email contains 'admin' - in production use proper role system
    if "admin" not in current_user.email.lower():
        raise AuthorizationError("Admin permissions required")
    
    return current_user