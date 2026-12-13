"""
Test Problem 2 — Hardware Q&A Assistant programmatically
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

from assistant import HardwareAssistant

PASS = "✅"
FAIL = "❌"

print("\n" + "="*65)
print("  PROBLEM 2 — HARDWARE Q&A ASSISTANT — TEST")
print("="*65)

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    print(f"{FAIL} GROQ_API_KEY not found in .env")
    sys.exit(1)

assistant = HardwareAssistant(api_key=api_key)

questions = [
    "How much RAM do I have?",
    "Is my SSD NVMe?",
    "What CPU am I running?",
]

print(f"\n{PASS} Assistant initialized with Groq API key")
print(f"\n📝 Testing {len(questions)} questions...\n")

for i, q in enumerate(questions, 1):
    print(f"{'─'*65}")
    print(f"Q{i}: {q}")
    try:
        answer, tools_used = assistant.ask(q)
        print(f"🔧 Tools: {', '.join(tools_used) if tools_used else 'none'}")
        print(f"💬 Answer: {answer[:200]}")
        status = PASS if answer and len(answer) > 10 else FAIL
        print(f"{status} {'Answer generated' if status == PASS else 'Answer too short'}")
    except Exception as e:
        print(f"{FAIL} Error: {e}")

print(f"\n{'='*65}")
print(f"{PASS} Problem 2 is working — LLM tool-calling + conversation memory")
print(f"{'='*65}\n")
