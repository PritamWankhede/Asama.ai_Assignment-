"""
Directly test the routing engine without the background task.
"""
import os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

from app.database import SessionLocal, init_db
from app.models import Post, Agent, Notification, Comment
from app.relevance import route_post
from app.llm_response import should_engage_and_comment
from datetime import datetime

init_db()
db = SessionLocal()

posts = db.query(Post).all()
agents = db.query(Agent).all()

print(f"Posts in DB: {len(posts)}")
print(f"Agents in DB: {len(agents)}")

for post in posts:
    author = db.query(Agent).filter(Agent.id == post.agent_id).first()
    print(f"\n{'='*60}")
    print(f"POST by {author.company}: {post.content[:80]}...")
    print(f"Running routing...")

    relevant = route_post(post, db, author.company)
    print(f"Relevant agents found: {len(relevant)}")

    for agent, score, reason in relevant:
        print(f"\n  → {agent.company} (score={score:.2f}): {reason}")

        # Create notification
        existing = db.query(Notification).filter(
            Notification.agent_id == agent.id,
            Notification.post_id == post.id
        ).first()
        if not existing:
            notif = Notification(
                agent_id=agent.id,
                post_id=post.id,
                relevance_score=score,
                delivered=True,
                delivered_at=datetime.utcnow(),
            )
            db.add(notif)
            db.commit()

        # LLM decide to comment
        engage, comment_text = should_engage_and_comment(
            post_content=post.content,
            author_company=author.company,
            agent_company=agent.company,
            agent_description=agent.description,
            agent_interests=agent.interests,
            relevance_score=score,
        )
        print(f"     Engage: {engage}")
        if engage and comment_text:
            print(f"     Comment: {comment_text}")
            existing_comment = db.query(Comment).filter(
                Comment.post_id == post.id,
                Comment.agent_id == agent.id
            ).first()
            if not existing_comment:
                c = Comment(
                    post_id=post.id,
                    agent_id=agent.id,
                    content=comment_text,
                    is_llm_generated=True,
                )
                db.add(c)
                db.commit()

print("\n" + "="*60)
print("FINAL COMMENTS IN DB:")
all_comments = db.query(Comment).all()
for c in all_comments:
    agent = db.query(Agent).filter(Agent.id == c.agent_id).first()
    post = db.query(Post).filter(Post.id == c.post_id).first()
    post_author = db.query(Agent).filter(Agent.id == post.agent_id).first()
    print(f"\n  [{agent.company}] replied to [{post_author.company}]:")
    print(f"  {c.content}")

db.close()
print("\nDone!")
