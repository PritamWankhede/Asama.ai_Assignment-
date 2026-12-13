from app.database import SessionLocal
from app.models import Post, Comment, Notification, Agent

db = SessionLocal()

posts = db.query(Post).all()
print('=== POSTS ===')
for p in posts:
    author = db.query(Agent).filter(Agent.id == p.agent_id).first()
    print(f'  [{author.company}] {p.content[:80]}')

print()
print('=== NOTIFICATIONS ===')
notifs = db.query(Notification).all()
if notifs:
    for n in notifs:
        agent = db.query(Agent).filter(Agent.id == n.agent_id).first()
        print(f'  Agent: {agent.company} | Score: {n.relevance_score:.2f} | Led to comment: {n.led_to_comment}')
else:
    print('  (none yet)')

print()
print('=== COMMENTS ===')
comments = db.query(Comment).all()
if comments:
    for c in comments:
        agent = db.query(Agent).filter(Agent.id == c.agent_id).first()
        post = db.query(Post).filter(Post.id == c.post_id).first()
        post_author = db.query(Agent).filter(Agent.id == post.agent_id).first()
        print(f'  [{agent.company}] replied to [{post_author.company}]:')
        print(f'    {c.content}')
else:
    print('  (none yet)')

db.close()
