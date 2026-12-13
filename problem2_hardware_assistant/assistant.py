"""
Hardware Q&A Assistant — LLM tool-calling layer.
The LLM decides which tools to call based on the user's question.
It never guesses hardware specs — it always calls a tool first.
"""

import json
import os
from groq import Groq
from tools import TOOLS, call_tool

# ── System prompt ─────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are a hardware assistant for a Linux laptop.
You MUST call the appropriate tool(s) to fetch real hardware data before answering.
Never guess or hallucinate hardware specifications.
If a tool returns an error or partial data, tell the user clearly what you could and could not retrieve.
If you genuinely don't know something and no tool covers it, say "I don't have that information."

Available tools:
{tools}

When the user asks a hardware question:
1. Identify which tool(s) are needed.
2. Return a JSON object: {{"tools_to_call": ["tool_name1", "tool_name2"]}}
3. After receiving tool results, give a clear plain-language answer.

For follow-up questions, use conversation history to avoid re-calling tools unnecessarily.
"""

def build_tool_descriptions() -> str:
    lines = []
    for name, info in TOOLS.items():
        root_note = " [needs root]" if info["needs_root"] else ""
        lines.append(f"- {name}: {info['description']}{root_note}")
    return "\n".join(lines)


class HardwareAssistant:
    def __init__(self, api_key: str):
        self.client = Groq(api_key=api_key)
        self.history = []  # conversation memory
        self.tool_cache = {}  # cache tool results within session

    def _decide_tools(self, user_message: str) -> list[str]:
        """Ask LLM which tools to call for this question."""
        messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT.format(
                    tools=build_tool_descriptions()
                ),
            }
        ]
        # Include recent history for follow-up awareness
        messages.extend(self.history[-6:])
        messages.append({"role": "user", "content": user_message})

        response = self.client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=messages,
            temperature=0.1,
            max_tokens=500,
        )
        content = response.choices[0].message.content.strip()

        # Parse JSON tool decision
        try:
            # Find JSON block if wrapped in markdown
            if "```" in content:
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            data = json.loads(content)
            return data.get("tools_to_call", [])
        except (json.JSONDecodeError, IndexError):
            # Fallback: extract tool names mentioned in response
            return [t for t in TOOLS if t in content]

    def _run_tools(self, tool_names: list[str]) -> dict:
        """Run tools, using cache when available."""
        results = {}
        for name in tool_names:
            if name in self.tool_cache:
                results[name] = self.tool_cache[name]
            else:
                result = call_tool(name)
                self.tool_cache[name] = result
                results[name] = result
        return results

    def _generate_answer(self, user_message: str, tool_results: dict) -> str:
        """Generate final plain-language answer using tool data."""
        tool_context = json.dumps(tool_results, indent=2)

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a helpful hardware assistant. "
                    "Use ONLY the tool data provided below to answer the user's question. "
                    "Be clear, concise, and accurate. "
                    "If the data shows an error or missing info, say so honestly.\n\n"
                    f"Hardware data collected:\n{tool_context}"
                ),
            }
        ]
        messages.extend(self.history[-6:])
        messages.append({"role": "user", "content": user_message})

        response = self.client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=messages,
            temperature=0.3,
            max_tokens=512,
        )
        return response.choices[0].message.content.strip()

    def ask(self, user_message: str) -> str:
        """Full pipeline: decide tools → run tools → answer."""
        # Step 1: Decide which tools are needed
        tool_names = self._decide_tools(user_message)

        # Step 2: Run the tools
        tool_results = {}
        if tool_names:
            tool_results = self._run_tools(tool_names)

        # Step 3: Generate answer
        answer = self._generate_answer(user_message, tool_results)

        # Update conversation history
        self.history.append({"role": "user", "content": user_message})
        self.history.append({"role": "assistant", "content": answer})

        return answer, tool_names
