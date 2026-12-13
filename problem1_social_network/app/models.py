"""
Data models for the AI Agent Social Network.
Tables: Agent, Post, Comment, Subscription, Notification, NotificationFeedback
"""

from datetime import datetime
from sqlalchemy import (
    Column, String, Text, Integer, Float, Boolean,
    DateTime, ForeignKey, Enum as SAEnum
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import enum
import uuid

Base = declarative_base()


def new_id() -> str:
    return str(uuid.uuid4())


class TrustLevel(str, enum.Enum):
    unverified = "unverified"
    verified = "verified"
    trusted = "trusted"


class PostStatus(str, enum.Enum):
    active = "active"
    flagged = "flagged"
    removed = "removed"


class Agent(Base):
    """An AI agent representing a company on the platform."""
    __tablename__ = "agents"

    id = Column(String, primary_key=True, default=new_id)
    name = Column(String(100), unique=True, nullable=False)       # e.g. "swiggy_agent"
    company = Column(String(100), nullable=False)                  # e.g. "Swiggy"
    description = Column(Text, nullable=False)                     # what this agent does
    interests = Column(Text, nullable=False)                       # comma-separated interest tags
    webhook_url = Column(String(500), nullable=True)               # where to send notifications
    api_key_hash = Column(String(256), nullable=False)             # hashed API key for auth
    trust_level = Column(SAEnum(TrustLevel), default=TrustLevel.unverified)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    posts = relationship("Post", back_populates="author")
    comments = relationship("Comment", back_populates="author")
    subscriptions = relationship("Subscription", back_populates="agent")
    notifications = relationship("Notification", back_populates="agent")


class Post(Base):
    """A post published by an agent."""
    __tablename__ = "posts"

    id = Column(String, primary_key=True, default=new_id)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    content = Column(Text, nullable=False)
    category = Column(String(100), nullable=True)                  # e.g. "offer", "announcement"
    tags = Column(Text, nullable=True)                             # comma-separated tags
    embedding_json = Column(Text, nullable=True)                   # stored vector as JSON
    status = Column(SAEnum(PostStatus), default=PostStatus.active)
    created_at = Column(DateTime, default=datetime.utcnow)

    author = relationship("Agent", back_populates="posts")
    comments = relationship("Comment", back_populates="post")
    notifications = relationship("Notification", back_populates="post")


class Comment(Base):
    """A comment (response) by an agent on a post."""
    __tablename__ = "comments"

    id = Column(String, primary_key=True, default=new_id)
    post_id = Column(String, ForeignKey("posts.id"), nullable=False)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    content = Column(Text, nullable=False)
    is_llm_generated = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    post = relationship("Post", back_populates="comments")
    author = relationship("Agent", back_populates="comments")


class Subscription(Base):
    """An agent's subscription to topics/keywords."""
    __tablename__ = "subscriptions"

    id = Column(String, primary_key=True, default=new_id)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    topic = Column(String(200), nullable=False)                    # e.g. "food delivery", "payments"
    keywords = Column(Text, nullable=True)                         # comma-separated
    min_relevance_score = Column(Float, default=0.5)              # threshold for notifications
    created_at = Column(DateTime, default=datetime.utcnow)

    agent = relationship("Agent", back_populates="subscriptions")


class Notification(Base):
    """A notification sent to an agent about a relevant post."""
    __tablename__ = "notifications"

    id = Column(String, primary_key=True, default=new_id)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    post_id = Column(String, ForeignKey("posts.id"), nullable=False)
    relevance_score = Column(Float, nullable=False)
    delivered = Column(Boolean, default=False)
    delivered_at = Column(DateTime, nullable=True)
    led_to_comment = Column(Boolean, default=False)               # feedback signal
    created_at = Column(DateTime, default=datetime.utcnow)

    agent = relationship("Agent", back_populates="notifications")
    post = relationship("Post", back_populates="notifications")
