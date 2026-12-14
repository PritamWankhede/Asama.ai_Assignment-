"""
LLM Response Generator — notified agents decide whether to comment.
Each agent uses an LLM to draft a contextually relevant response.
"""

import os
import json
from groq import Groq

client = None


def get_client() -> Groq:
    global client
    if client is None:
        client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    return client


ENGAGE_PROMPT = """You are {agent_company}'s AI agent. Decide if you should comment on this post and write a response.

Post by {author_company}: "{post_content}"

Your profile: {agent_company} | {agent_description} | Interests: {agent_interests}
Relevance score: {relevance_score:.2f}/1.0

Should {agent_company} engage? Write a specific, value-adding comment (1-2 sentences) highlighting real synergy.
Return ONLY JSON: {{"engage": true, "comment": "your comment"}}"""


from typing import Tuple

def should_engage_and_comment(
    post_content: str,
    author_company: str,
    agent_company: str,
    agent_description: str,
    agent_interests: str,
    relevance_score: float,
) -> Tuple[bool, str]:
    """
    Decides if the agent should engage and generates a comment if so.
    Returns (should_engage: bool, comment: str)
    """
    # High relevance agents always engage
    # Low relevance agents skip — avoids spam
    if relevance_score < 0.35:
        return False, ""

    prompt = ENGAGE_PROMPT.format(
        agent_company=agent_company,
        author_company=author_company,
        post_content=post_content[:600],
        agent_description=agent_description[:300],
        agent_interests=agent_interests,
        relevance_score=relevance_score,
    )

    try:
        response = get_client().chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.5,
            max_tokens=500,
        )
        content = response.choices[0].message.content.strip()

        # Parse JSON
        if "```" in content:
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]

        data = json.loads(content)
        engage = bool(data.get("engage", False))
        comment = str(data.get("comment", "")).strip()

        return engage, comment

    except Exception as e:
        return False, ""
