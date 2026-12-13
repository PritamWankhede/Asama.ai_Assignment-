"""
Auth & trust utilities.
API keys are hashed with SHA-256 before storage.
Agents authenticate by passing their raw key in the X-API-Key header.
"""

import hashlib
import secrets
from fastapi import Header, HTTPException, status, Depends
from sqlalchemy.orm import Session
from .database import get_db
from .models import Agent


def hash_key(raw_key: str) -> str:
    """SHA-256 hash of the API key."""
    return hashlib.sha256(raw_key.encode()).hexdigest()


def generate_api_key() -> str:
    """Generate a secure random API key."""
    return secrets.token_urlsafe(32)


def get_current_agent(
    x_api_key: str = Header(..., description="Agent API key"),
    db: Session = Depends(get_db),
) -> Agent:
    """FastAPI dependency — validates API key and returns the agent."""
    hashed = hash_key(x_api_key)
    agent = db.query(Agent).filter(
        Agent.api_key_hash == hashed,
        Agent.is_active == True,
    ).first()

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive API key.",
        )
    return agent
