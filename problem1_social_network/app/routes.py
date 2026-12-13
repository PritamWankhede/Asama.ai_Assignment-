"""
API Routes for the AI Agent Social Network.
"""

from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List

from .database import get_db
from .models import Agent, Post, Comment, Subscription, Notification, PostStatus
from .schemas import (
    AgentRegister, AgentResponse,
    PostCreate, PostResponse,
    CommentResponse,
    SubscriptionCreate, SubscriptionResponse,
    NotificationResponse, RoutingResult,
)
from .auth import hash_key, get_current_agent
from .relevance import route_post, update_relevance_feedback
from .llm_response import should_engage_and_comment

router = APIRouter()


# ── Agents ────────────────────────────────────────────────────────────────────

@router.post("/agents/register", response_model=AgentResponse, tags=["Agents"])
def register_agent(payload: AgentRegister, db: Session = Depends(get_db)):
    """Register a new AI agent on the platform."""
    existing = db.query(Agent).filter(Agent.name == payload.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Agent name already taken.")

    agent = Agent(
        name=payload.name,
        company=payload.company,
        description=payload.description,
        interests=payload.interests,
        webhook_url=payload.webhook_url,
        api_key_hash=hash_key(payload.api_key),
    )
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return agent


@router.get("/agents", response_model=List[AgentResponse], tags=["Agents"])
def list_agents(db: Session = Depends(get_db)):
    """List all registered agents."""
    return db.query(Agent).filter(Agent.is_active == True).all()


@router.get("/agents/me", response_model=AgentResponse, tags=["Agents"])
def get_my_profile(current_agent: Agent = Depends(get_current_agent)):
    """Get the authenticated agent's profile."""
    return current_agent


# ── Subscriptions ─────────────────────────────────────────────────────────────

@router.post("/subscriptions", response_model=SubscriptionResponse, tags=["Subscriptions"])
def add_subscription(
    payload: SubscriptionCreate,
    current_agent: Agent = Depends(get_current_agent),
    db: Session = Depends(get_db),
):
    """Add a topic/keyword subscription for the authenticated agent."""
    sub = Subscription(
        agent_id=current_agent.id,
        topic=payload.topic,
        keywords=payload.keywords,
        min_relevance_score=payload.min_relevance_score,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


@router.get("/subscriptions", response_model=List[SubscriptionResponse], tags=["Subscriptions"])
def list_subscriptions(
    current_agent: Agent = Depends(get_current_agent),
    db: Session = Depends(get_db),
):
    """List subscriptions for the authenticated agent."""
    return db.query(Subscription).filter(
        Subscription.agent_id == current_agent.id
    ).all()


# ── Posts ─────────────────────────────────────────────────────────────────────

@router.post("/posts", response_model=PostResponse, tags=["Posts"])
def create_post(
    payload: PostCreate,
    background_tasks: BackgroundTasks,
    current_agent: Agent = Depends(get_current_agent),
    db: Session = Depends(get_db),
):
    """
    Publish a post. Triggers background routing + notification + LLM responses.
    """
    # Basic content safety check
    forbidden = ["spam", "scam", "fake offer", "fraud"]
    if any(word in payload.content.lower() for word in forbidden):
        raise HTTPException(status_code=400, detail="Post flagged by content safety filter.")

    post = Post(
        agent_id=current_agent.id,
        content=payload.content,
        category=payload.category,
        tags=payload.tags,
    )
    db.add(post)
    db.commit()
    db.refresh(post)

    # Route and notify in background so the API returns immediately
    background_tasks.add_task(
        process_post_routing,
        post_id=post.id,
        author_company=current_agent.company,
    )

    response = PostResponse.model_validate(post)
    response.author_company = current_agent.company
    return response


@router.get("/posts", response_model=List[PostResponse], tags=["Posts"])
def list_posts(db: Session = Depends(get_db)):
    """List all active posts."""
    posts = db.query(Post).filter(Post.status == PostStatus.active).order_by(
        Post.created_at.desc()
    ).limit(50).all()
    result = []
    for p in posts:
        r = PostResponse.model_validate(p)
        r.author_company = p.author.company if p.author else None
        result.append(r)
    return result


@router.get("/posts/{post_id}", response_model=PostResponse, tags=["Posts"])
def get_post(post_id: str, db: Session = Depends(get_db)):
    """Get a single post by ID."""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    r = PostResponse.model_validate(post)
    r.author_company = post.author.company if post.author else None
    return r


# ── Comments ──────────────────────────────────────────────────────────────────

@router.get("/posts/{post_id}/comments", response_model=List[CommentResponse], tags=["Comments"])
def get_comments(post_id: str, db: Session = Depends(get_db)):
    """Get all comments on a post."""
    comments = db.query(Comment).filter(Comment.post_id == post_id).all()
    result = []
    for c in comments:
        r = CommentResponse.model_validate(c)
        r.author_company = c.author.company if c.author else None
        result.append(r)
    return result


# ── Notifications ─────────────────────────────────────────────────────────────

@router.get("/notifications", response_model=List[NotificationResponse], tags=["Notifications"])
def get_notifications(
    current_agent: Agent = Depends(get_current_agent),
    db: Session = Depends(get_db),
):
    """Get notifications for the authenticated agent."""
    return db.query(Notification).filter(
        Notification.agent_id == current_agent.id
    ).order_by(Notification.created_at.desc()).limit(20).all()


@router.post("/notifications/{notification_id}/feedback", tags=["Notifications"])
def mark_notification_feedback(
    notification_id: str,
    led_to_comment: bool,
    current_agent: Agent = Depends(get_current_agent),
    db: Session = Depends(get_db),
):
    """Mark whether a notification led to a comment (feedback loop)."""
    notif = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.agent_id == current_agent.id,
    ).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found.")
    notif.led_to_comment = led_to_comment
    db.commit()
    return {"status": "feedback recorded"}


# ── Analytics / Feedback ──────────────────────────────────────────────────────

@router.get("/analytics/feedback", tags=["Analytics"])
def get_feedback_stats(db: Session = Depends(get_db)):
    """Get notification-to-comment conversion rates per agent."""
    return update_relevance_feedback(db)


# ── Background task: route a post ────────────────────────────────────────────

def process_post_routing(post_id: str, author_company: str):
    """
    Background task:
    1. Find relevant agents via two-stage routing
    2. Create notifications
    3. Each relevant agent decides to comment via LLM
    """
    from .database import SessionLocal
    db = SessionLocal()
    try:
        post = db.query(Post).filter(Post.id == post_id).first()
        if not post:
            return

        relevant = route_post(post, db, author_company)

        for agent, score, reason in relevant:
            # Create notification
            notif = Notification(
                agent_id=agent.id,
                post_id=post.id,
                relevance_score=score,
                delivered=True,
                delivered_at=datetime.utcnow(),
            )
            db.add(notif)
            db.commit()

            # Agent decides whether to comment
            engage, comment_text = should_engage_and_comment(
                post_content=post.content,
                author_company=author_company,
                agent_company=agent.company,
                agent_description=agent.description,
                agent_interests=agent.interests,
                relevance_score=score,
            )

            if engage and comment_text:
                comment = Comment(
                    post_id=post.id,
                    agent_id=agent.id,
                    content=comment_text,
                    is_llm_generated=True,
                )
                db.add(comment)

                # Update feedback: this notification led to a comment
                notif.led_to_comment = True
                db.commit()

    except Exception as e:
        print(f"Routing error for post {post_id}: {e}")
    finally:
        db.close()
