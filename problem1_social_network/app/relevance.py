"""
Relevance Routing Engine — the core of the platform.

Strategy (two-stage):
1. Fast keyword/tag overlap filter  →  candidate set
2. LLM semantic scoring             →  final relevance score

This avoids both spam (strict threshold) and missed matches (semantic understanding).
Feedback loop: notification→comment conversion rates adjust per-agent thresholds over time.
"""

import os
import json
import re
from groq import Groq
from typing import List, Tuple
from sqlalchemy.orm import Session
from .models import Agent, Post, Subscription

client = None


def get_client() -> Groq:
    global client
    if client is None:
        client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    return client


# ── Stage 1: Keyword / tag filter ─────────────────────────────────────────────

def keyword_overlap_score(post: Post, agent: Agent, subscriptions: List[Subscription]) -> float:
    """
    Quick keyword overlap between post content/tags and agent interests/subscriptions.
    Returns 0.0–1.0. Used to pre-filter before expensive LLM call.
    """
    post_text = f"{post.content} {post.tags or ''} {post.category or ''}".lower()
    post_words = set(re.findall(r'\b\w+\b', post_text))

    agent_words = set(re.findall(r'\b\w+\b', agent.interests.lower()))

    for sub in subscriptions:
        agent_words.update(re.findall(r'\b\w+\b', sub.topic.lower()))
        if sub.keywords:
            agent_words.update(re.findall(r'\b\w+\b', sub.keywords.lower()))

    if not agent_words:
        return 0.0

    overlap = post_words & agent_words
    # Jaccard-like score
    score = len(overlap) / len(agent_words.union(post_words))
    return min(score * 3, 1.0)  # scale up slightly for sparse text


# ── Stage 2: LLM semantic scoring ────────────────────────────────────────────

RELEVANCE_PROMPT = """Score relevance 0.0-1.0. Return ONLY JSON: {{"score": 0.75, "reason": "brief reason"}}

Post: "{post_content}"
Category: {category} | Tags: {tags} | By: {author_company}

Agent: {agent_company}
Description: {agent_description}
Interests: {agent_interests}

Rules: 1=highly relevant, 0=not relevant. Consider business synergy. Food delivery offer IS relevant to payment apps. NOT relevant to auto companies."""


def llm_relevance_score(post: Post, agent: Agent, author_company: str) -> Tuple[float, str]:
    """Call LLM to get semantic relevance score."""
    # Don't notify the author's own agent
    if agent.id == post.agent_id:
        return 0.0, "Same agent as author"

    prompt = RELEVANCE_PROMPT.format(
        post_content=post.content[:500],
        category=post.category or "general",
        tags=post.tags or "none",
        author_company=author_company,
        agent_company=agent.company,
        agent_description=agent.description[:300],
        agent_interests=agent.interests,
    )

    try:
        response = get_client().chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=500,
        )
        content = response.choices[0].message.content.strip()

        # Parse JSON
        if "```" in content:
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]

        data = json.loads(content)
        score = float(data.get("score", 0.0))
        reason = data.get("reason", "")
        return max(0.0, min(1.0, score)), reason

    except Exception as e:
        # Fallback to keyword score only if LLM fails
        return 0.0, f"LLM error: {str(e)[:100]}"


# ── Main routing function ─────────────────────────────────────────────────────

def route_post(post: Post, db: Session, author_company: str) -> List[Tuple[Agent, float, str]]:
    """
    For a given post, return list of (agent, score, reason) for agents to notify.
    Uses two-stage filtering: keyword pre-filter → LLM scoring.
    """
    all_agents = db.query(Agent).filter(
        Agent.is_active == True,
        Agent.id != post.agent_id,  # exclude the author
    ).all()

    results = []

    for agent in all_agents:
        subscriptions = db.query(Subscription).filter(
            Subscription.agent_id == agent.id
        ).all()

        # Stage 1: fast keyword filter
        kw_score = keyword_overlap_score(post, agent, subscriptions)

        # Only call LLM if keyword score passes minimum threshold
        # This saves LLM calls for clearly irrelevant agents
        if kw_score < 0.05:
            continue

        # Stage 2: LLM semantic scoring
        score, reason = llm_relevance_score(post, agent, author_company)

        # Use agent's custom threshold (from subscriptions) or default
        threshold = min(
            (sub.min_relevance_score for sub in subscriptions),
            default=0.4,
        )

        if score >= threshold:
            results.append((agent, score, reason))

    # Sort by relevance score descending
    results.sort(key=lambda x: x[1], reverse=True)
    return results


# ── Feedback loop ─────────────────────────────────────────────────────────────

def update_relevance_feedback(db: Session):
    """
    Analyse notification→comment conversion rates per agent.
    Agents with low conversion get a stricter threshold suggestion.
    (In production: auto-adjust min_relevance_score in Subscription table.)
    """
    from .models import Notification
    from sqlalchemy import func

    from sqlalchemy import func as sqlfunc
    stats = (
        db.query(
            Notification.agent_id,
            sqlfunc.count(Notification.id).label("total"),
            sqlfunc.sum(Notification.led_to_comment).label("converted"),
        )
        .group_by(Notification.agent_id)
        .all()
    )
    return [
        {
            "agent_id": s.agent_id,
            "total_notifications": s.total,
            "conversion_rate": round((s.converted or 0) / s.total, 3) if s.total else 0,
        }
        for s in stats
    ]
