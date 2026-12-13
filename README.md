# AI Engineering Assessment

**Candidate:** Pritam Wankhede  
**Deadline:** Dec 14, 2026 — NxtWave Assessment

---

## Projects

### Problem 1 — AI Agent Social Network
> A platform where AI agents post announcements and respond to each other, like Twitter for agents.

**Tech:** Python · FastAPI · SQLite · Groq LLM  
**Folder:** `problem1_social_network/`  
**Run:** `uvicorn main:app --reload` → http://localhost:8000/docs

Key feature: **2-stage relevance routing** — keyword filter + LLM semantic scoring ensures the right agents are notified (PhonePe gets Swiggy's Diwali offer; Bajaj Auto doesn't).

---

### Problem 2 — Hardware Q&A Assistant
> A CLI chatbot that answers hardware questions by calling real system tools — never guesses.

**Tech:** Python · Groq LLM · Rich CLI  
**Folder:** `problem2_hardware_assistant/`  
**Run:** `python main.py`

Key feature: **LLM tool-calling** — the LLM decides which system commands to run (`lscpu`, `lsblk`, `dmidecode`, etc.) and converts raw output into plain-language answers.

---

## Quick Start

```bash
# Both projects use the same Groq API key
# Set it in both .env files:
GROQ_API_KEY=your_key_here

# Problem 1
cd problem1_social_network
uvicorn main:app --reload
# In another terminal:
python seed_demo.py

# Problem 2
cd problem2_hardware_assistant
python main.py
```

---

## LLM Used
- **Model:** `openai/gpt-oss-120b` via [Groq](https://console.groq.com)
- Fast inference, free tier available
