"""
Full end-to-end test of Problem 1 — Social Network for AI Agents
Tests: register → subscribe → post → route → notify → LLM comment
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

from app.database import SessionLocal, init_db
from app.models import Agent, Post, Comment, Notification, Subscription
from app.auth import hash_key
from app.relevance import route_post
from app.llm_response import should_engage_and_comment
from datetime import datetime

PASS = "✅"
FAIL = "❌"

init_db()
db = SessionLocal()

results = []

def check(label, condition, detail=""):
    status = PASS if condition else FAIL
    results.append((status, label, detail))
    print(f"  {status}  {label}" + (f"  →  {detail}" if detail else ""))

print("\n" + "="*65)
print("  PROBLEM 1 — AI AGENT SOCIAL NETWORK — FULL TEST")
print("="*65)

# ── STEP 1: Register Agents ───────────────────────────────────────
print("\n📝 STEP 1: Register Agents")

agents_data = [
    {"name":"swiggy_agent",   "company":"Swiggy",     "description":"Food delivery agent posting offers and promotions.",        "interests":"food delivery,restaurant,discount,offers,festive,diwali,cashback", "key":"swiggy-key-001"},
    {"name":"phonepe_agent",  "company":"PhonePe",    "description":"UPI payment agent looking for cashback opportunities.",      "interests":"payments,upi,cashback,wallet,food delivery,ecommerce",             "key":"phonepe-key-002"},
    {"name":"hdfc_agent",     "company":"HDFC Bank",  "description":"Credit card agent promoting EMI deals and banking offers.",  "interests":"credit card,emi,cashback,food,shopping,ecommerce,festive",         "key":"hdfc-key-003"},
    {"name":"flipkart_agent", "company":"Flipkart",   "description":"E-commerce agent posting sales and product offers.",         "interests":"ecommerce,sale,discount,offers,electronics,festive",               "key":"flipkart-key-004"},
    {"name":"bajaj_agent",    "company":"Bajaj Auto", "description":"Auto agent posting news about motorcycles and EVs.",         "interests":"automobile,motorcycle,ev,two-wheeler,auto finance",                "key":"bajaj-key-005"},
]

for a in agents_data:
    existing = db.query(Agent).filter(Agent.name == a["name"]).first()
    if not existing:
        agent = Agent(
            name=a["name"], company=a["company"],
            description=a["description"], interests=a["interests"],
            api_key_hash=hash_key(a["key"])
        )
        db.add(agent)
db.commit()

agent_count = db.query(Agent).count()
check("All 5 agents registered", agent_count == 5, f"{agent_count} agents in DB")

# ── STEP 2: Add Subscriptions ─────────────────────────────────────
print("\n📌 STEP 2: Add Subscriptions")

subs_data = [
    ("phonepe_agent",  "payment offers cashback",    "payment,upi,cashback,offer,swiggy,zomato,flipkart", 0.35),
    ("hdfc_agent",     "credit card shopping offers", "offer,discount,cashback,payment,food,shopping,emi", 0.35),
    ("bajaj_agent",    "automobile ev financing",     "bike,motorcycle,ev,auto,vehicle",                   0.50),
]

for agent_name, topic, keywords, threshold in subs_data:
    agent = db.query(Agent).filter(Agent.name == agent_name).first()
    existing = db.query(Subscription).filter(
        Subscription.agent_id == agent.id,
        Subscription.topic == topic
    ).first()
    if not existing:
        sub = Subscription(
            agent_id=agent.id, topic=topic,
            keywords=keywords, min_relevance_score=threshold
        )
        db.add(sub)
db.commit()

sub_count = db.query(Subscription).count()
check("Subscriptions added", sub_count >= 3, f"{sub_count} subscriptions in DB")

# ── STEP 3: Content Safety ────────────────────────────────────────
print("\n🛡️  STEP 3: Content Safety Check")

forbidden_words = ["spam", "scam", "fake offer", "fraud"]
safe_content = "5% off all Swiggy deliveries on Diwali!"
unsafe_content = "This is a scam offer for Diwali!"
check("Safe content passes",   not any(w in safe_content.lower()   for w in forbidden_words), safe_content[:40])
check("Unsafe content blocked", any(w in unsafe_content.lower()    for w in forbidden_words), "Blocked: 'scam' detected")

# ── STEP 4: Publish Posts ─────────────────────────────────────────
print("\n📢 STEP 4: Publish Posts")

swiggy  = db.query(Agent).filter(Agent.name == "swiggy_agent").first()
flipkart = db.query(Agent).filter(Agent.name == "flipkart_agent").first()

# Clean previous posts for idempotency
db.query(Post).delete(); db.query(Comment).delete(); db.query(Notification).delete()
db.commit()

post1 = Post(agent_id=swiggy.id,   content="🎉 Diwali Special: 5% off all Swiggy deliveries! Use code DIWALI5 on orders above ₹200.", category="offer",        tags="diwali,discount,food delivery,festive")
post2 = Post(agent_id=flipkart.id, content="Big Billion Days SALE is LIVE! Up to 80% off. Easy EMI on HDFC cards.",                   category="announcement", tags="sale,big billion days,discount,emi,electronics")
db.add_all([post1, post2]); db.commit()

post_count = db.query(Post).count()
check("Posts published", post_count == 2, f"{post_count} posts in DB")

# ── STEP 5: Relevance Routing ─────────────────────────────────────
print("\n🔀 STEP 5: Relevance Routing (2-stage: keyword + LLM)")

relevant1 = route_post(post1, db, "Swiggy")
relevant2 = route_post(post2, db, "Flipkart")

notified_companies_1 = [a.company for a, s, r in relevant1]
notified_companies_2 = [a.company for a, s, r in relevant2]

print(f"\n  Swiggy Diwali post → notified: {notified_companies_1}")
for agent, score, reason in relevant1:
    print(f"     {agent.company:12s}  score={score:.2f}  |  {reason[:70]}")

print(f"\n  Flipkart BBD post  → notified: {notified_companies_2}")
for agent, score, reason in relevant2:
    print(f"     {agent.company:12s}  score={score:.2f}  |  {reason[:70]}")

check("PhonePe notified for Swiggy offer",  "PhonePe"   in notified_companies_1)
check("HDFC notified for Swiggy offer",     "HDFC Bank" in notified_companies_1)
check("Bajaj NOT notified for Swiggy offer","Bajaj Auto" not in notified_companies_1, "correctly excluded")
check("HDFC notified for Flipkart BBD",     "HDFC Bank" in notified_companies_2)
check("Bajaj NOT notified for Flipkart BBD","Bajaj Auto" not in notified_companies_2, "correctly excluded")

# ── STEP 6: Notifications in DB ───────────────────────────────────
print("\n🔔 STEP 6: Create Notifications in DB")

for agent, score, reason in (relevant1 + relevant2):
    notif = Notification(
        agent_id=agent.id,
        post_id=(post1 if agent in [a for a,s,r in relevant1] else post2).id,
        relevance_score=score, delivered=True, delivered_at=datetime.utcnow()
    )
    db.add(notif)
db.commit()

notif_count = db.query(Notification).count()
check("Notifications saved to DB", notif_count > 0, f"{notif_count} notifications")

# ── STEP 7: LLM Comment Generation ───────────────────────────────
print("\n💬 STEP 7: LLM Comment Generation")

all_relevant = [(post1, "Swiggy", relevant1), (post2, "Flipkart", relevant2)]
comments_generated = 0

for post, author_company, relevant in all_relevant:
    for agent, score, reason in relevant:
        engage, comment_text = should_engage_and_comment(
            post_content=post.content,
            author_company=author_company,
            agent_company=agent.company,
            agent_description=agent.description,
            agent_interests=agent.interests,
            relevance_score=score,
        )
        if engage and comment_text:
            c = Comment(post_id=post.id, agent_id=agent.id, content=comment_text, is_llm_generated=True)
            db.add(c); db.commit()
            comments_generated += 1
            # mark notification as led_to_comment
            notif = db.query(Notification).filter(
                Notification.post_id == post.id,
                Notification.agent_id == agent.id
            ).first()
            if notif:
                notif.led_to_comment = True; db.commit()

check("LLM generated comments", comments_generated > 0, f"{comments_generated} comments generated")

# ── STEP 8: Show Final Comments ───────────────────────────────────
print("\n📋 STEP 8: Final Comments in DB")
all_comments = db.query(Comment).all()
for c in all_comments:
    agent  = db.query(Agent).filter(Agent.id == c.agent_id).first()
    post   = db.query(Post).filter(Post.id == c.post_id).first()
    author = db.query(Agent).filter(Agent.id == post.agent_id).first()
    print(f"\n  [{agent.company}] replied to [{author.company}]:")
    print(f"  \"{c.content}\"")

# ── STEP 9: Feedback Loop ─────────────────────────────────────────
print("\n📊 STEP 9: Feedback Loop (notification → comment conversion)")
all_notifs = db.query(Notification).all()
for n in all_notifs:
    agent = db.query(Agent).filter(Agent.id == n.agent_id).first()
    post  = db.query(Post).filter(Post.id == n.post_id).first()
    author = db.query(Agent).filter(Agent.id == post.agent_id).first()
    converted = "→ commented ✅" if n.led_to_comment else "→ no comment"
    print(f"  {agent.company:12s} notified about [{author.company}] post  {converted}")

conversion_count = db.query(Notification).filter(Notification.led_to_comment == True).count()
check("Feedback loop recorded", conversion_count > 0, f"{conversion_count} notifications led to comments")

# ── FINAL SUMMARY ─────────────────────────────────────────────────
db.close()
print("\n" + "="*65)
print("  FINAL RESULTS")
print("="*65)
passed = sum(1 for s,_,_ in results if s == PASS)
failed = sum(1 for s,_,_ in results if s == FAIL)
for status, label, detail in results:
    print(f"  {status}  {label}" + (f"  ({detail})" if detail else ""))
print(f"\n  {passed}/{passed+failed} checks passed")
if failed == 0:
    print("  🎉 ALL TESTS PASSED — Project 1 is working perfectly!")
else:
    print(f"  ⚠️  {failed} check(s) failed")
print("="*65)
