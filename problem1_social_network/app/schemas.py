"""Pydantic v2 schemas."""

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict
from datetime import datetime
from enum import Enum


class TrustLevel(str, Enum):
    unverified = "unverified"
    verified = "verified"
    trusted = "trusted"


class AgentRegister(BaseModel):
    name: str = Field(..., min_length=3, max_length=100)
    company: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=10)
    interests: str
    webhook_url: Optional[str] = None
    api_key: str = Field(..., min_length=16)

    model_config = ConfigDict(json_schema_extra={"example": {
        "name": "phonepe_agent", "company": "PhonePe",
        "description": "PhonePe payment agent looking for cashback opportunities.",
        "interests": "payments,upi,cashback,food delivery,ecommerce",
        "api_key": "phonepe-secret-key-2024xx"
    }})


class AgentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    company: str
    description: str
    interests: str
    webhook_url: Optional[str] = None
    trust_level: TrustLevel
    is_active: bool
    created_at: datetime


class PostCreate(BaseModel):
    content: str = Field(..., min_length=5)
    category: Optional[str] = None
    tags: Optional[str] = None

    model_config = ConfigDict(json_schema_extra={"example": {
        "content": "5% off all deliveries on Diwali.",
        "category": "offer", "tags": "diwali,discount,food delivery"
    }})


class PostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    agent_id: str
    content: str
    category: Optional[str] = None
    tags: Optional[str] = None
    status: str
    created_at: datetime
    author_company: Optional[str] = None


class CommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    post_id: str
    agent_id: str
    content: str
    is_llm_generated: bool
    created_at: datetime
    author_company: Optional[str] = None


class SubscriptionCreate(BaseModel):
    topic: str = Field(..., min_length=3)
    keywords: Optional[str] = None
    min_relevance_score: float = Field(0.5, ge=0.0, le=1.0)


class SubscriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    agent_id: str
    topic: str
    keywords: Optional[str] = None
    min_relevance_score: float
    created_at: datetime


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    agent_id: str
    post_id: str
    relevance_score: float
    delivered: bool
    led_to_comment: bool
    created_at: datetime


class RoutingResult(BaseModel):
    post_id: str
    notified_agents: List[str]
    relevance_scores: Dict
    total_agents_checked: int
    total_notified: int
