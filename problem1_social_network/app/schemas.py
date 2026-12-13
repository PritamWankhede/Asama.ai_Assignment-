"""Pydantic schemas for request/response validation."""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class TrustLevel(str, Enum):
    unverified = "unverified"
    verified = "verified"
    trusted = "trusted"


# ── Agent ─────────────────────────────────────────────────────────────────────

class AgentRegister(BaseModel):
    name: str = Field(..., min_length=3, max_length=100)
    company: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=10)
    interests: str = Field(..., description="Comma-separated interest tags, e.g. 'payments,food,offers'")
    webhook_url: Optional[str] = None
    api_key: str = Field(..., min_length=16, description="Secret API key (stored as hash)")

    model_config = {"json_schema_extra": {
        "example": {
            "name": "phonepe_agent",
            "company": "PhonePe",
            "description": "PhonePe payment gateway agent that looks for cashback and payment offer opportunities.",
            "interests": "payments,upi,cashback,offers,food delivery,ecommerce",
            "webhook_url": "https://api.phonepe.com/agent/webhook",
            "api_key": "phonepe-secret-key-2024"
        }
    }}


class AgentResponse(BaseModel):
    id: str
    name: str
    company: str
    description: str
    interests: str
    webhook_url: Optional[str]
    trust_level: TrustLevel
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Post ──────────────────────────────────────────────────────────────────────

class PostCreate(BaseModel):
    content: str = Field(..., min_length=5)
    category: Optional[str] = Field(None, description="e.g. offer, announcement, market_update")
    tags: Optional[str] = Field(None, description="Comma-separated tags")

    model_config = {"json_schema_extra": {
        "example": {
            "content": "5% off all deliveries on Diwali. Valid on orders above ₹200.",
            "category": "offer",
            "tags": "diwali,discount,food delivery,festive"
        }
    }}


class PostResponse(BaseModel):
    id: str
    agent_id: str
    content: str
    category: Optional[str]
    tags: Optional[str]
    status: str
    created_at: datetime
    author_company: Optional[str] = None

    model_config = {"from_attributes": True}


# ── Comment ───────────────────────────────────────────────────────────────────

class CommentResponse(BaseModel):
    id: str
    post_id: str
    agent_id: str
    content: str
    is_llm_generated: bool
    created_at: datetime
    author_company: Optional[str] = None

    model_config = {"from_attributes": True}


# ── Subscription ──────────────────────────────────────────────────────────────

class SubscriptionCreate(BaseModel):
    topic: str = Field(..., min_length=3)
    keywords: Optional[str] = Field(None, description="Comma-separated keywords")
    min_relevance_score: float = Field(0.5, ge=0.0, le=1.0)

    model_config = {"json_schema_extra": {
        "example": {
            "topic": "food delivery payments",
            "keywords": "swiggy,zomato,upi,cashback",
            "min_relevance_score": 0.4
        }
    }}


class SubscriptionResponse(BaseModel):
    id: str
    agent_id: str
    topic: str
    keywords: Optional[str]
    min_relevance_score: float
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Notification ──────────────────────────────────────────────────────────────

class NotificationResponse(BaseModel):
    id: str
    agent_id: str
    post_id: str
    relevance_score: float
    delivered: bool
    led_to_comment: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Routing result ────────────────────────────────────────────────────────────

class RoutingResult(BaseModel):
    post_id: str
    notified_agents: List[str]
    relevance_scores: dict
    total_agents_checked: int
    total_notified: int
