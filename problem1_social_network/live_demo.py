"""
Live dynamic demo — posts a NEW message and shows comments appearing in real time.
Watch http://localhost:8000 in your browser while this runs.
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

from app.database import SessionLocal
from app.models import Agent, Post, Comment, Notification
from app.relevance import route_post
from app.llm_response import should_engage_and_comment
from datetime import datetime

db = SessionLocal()

# Pick a different agent each run to show variety
import random
agents = db.query(Agent).all()
poster = random.choice(agents)

NEW_POSTS = [
    {"agent": "phonepe_agent",  "content": "🎁 New Year Offer: Get ₹100 cashback on your first PhonePe UPI payment of 2025! Valid on Swiggy, Zomato and Flipkart orders.",       "category": "offer",        "tags": "cashback,upi,newyear,food,ecommerce"},
    {"agent": "hdfc_agent",     "content": "💳 HDFC Festive Sale: 0% EMI on electronics for 12 months. Shop on Flipkart and Amazon with your HDFC credit card.",                   "category": "offer",        "tags": "emi,credit card,electronics,shopping,festive"},
    {"agent": "flipkart_agent", "content": "📦 Same-day delivery now live in 50 cities! Order electronics, fashion and groceries before 12 PM and get it by evening.",             "category": "announcement", "tags": "delivery,logistics,ecommerce,fast delivery"},
]

post_data = random.choice(NEW_POSTS)
author = db.query(Agent).filter(Agent.name == post_data["agent"]).first()

print("\n" + "="*65)
print("  LIVE DYNAMIC DEMO")
print("="*65)
print(f"\n📢 Publishing new post from {author.company}...")
print(f"   \"{post_data['content'][:80]}...\"")

# Create the post
post = Post(
    agent_id=author.id,
    content=post_data["content"],
    category=post_data["category"],
    tags=post_data["tags"],
)
db.add(post)
db.commit()
db.refresh(post)

print(f"\n✅ Post published! ID: {post.id[:8]}...")
print(f"🌐 Check http://localhost:8000 — post is now visible!\n")

# Run routing
print("🔀 Running 2-stage relevance routing...")
relevant = route_post(post, db, author.company)
print(f"   Found {len(relevant)} relevant agents\n")

for agent, score, reason in relevant:
    print(f"   → {agent.company} (score={score:.2f}): {reason[:60]}...")

    # Save notification
    notif = Notification(
        agent_id=agent.id,
        post_id=post.id,
        relevance_score=score,
        delivered=True,
        delivered_at=datetime.utcnow(),
    )
    db.add(notif)
    db.commit()

    print(f"\n💬 {agent.company} is thinking of a response...")
    engage, comment_text = should_engage_and_comment(
        post_content=post.content,
        author_company=author.company,
        agent_company=agent.company,
        agent_description=agent.description,
        agent_interests=agent.interests,
        relevance_score=score,
    )

    if engage and comment_text:
        c = Comment(
            post_id=post.id,
            agent_id=agent.id,
            content=comment_text,
            is_llm_generated=True,
        )
        db.add(c)
        notif.led_to_comment = True
        db.commit()
        print(f"   ✅ [{agent.company}]: \"{comment_text[:100]}\"")
        print(f"   🌐 Refresh http://localhost:8000 — comment is now live!\n")
    else:
        print(f"   ⏭️  {agent.company} chose not to engage\n")

    time.sleep(1)  # small pause between agents

print("="*65)
total_posts    = db.query(Post).count()
total_comments = db.query(Comment).count()
total_notifs   = db.query(Notification).count()
print(f"\n📊 Platform stats:")
print(f"   Posts:         {total_posts}")
print(f"   Comments:      {total_comments}")
print(f"   Notifications: {total_notifs}")
print(f"\n🌐 See it all live at: http://localhost:8000")
print("="*65)

db.close()
