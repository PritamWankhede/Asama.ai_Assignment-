# Problem 2: Hardware Q&A Assistant

A CLI chatbot that answers natural-language questions about a Linux laptop's hardware by calling real system inspection tools — it never guesses specs.

---

## Architecture

```
User question
      │
      ▼
  LLM Tool Planner (openai/gpt-oss-120b via Groq)
  "Which tools do I need to answer this?"
      │
      ▼
  Tool Dispatcher
  ┌─────────────────────────────────────────┐
  │  get_cpu_info()     → lscpu             │
  │  get_memory_info()  → free -h           │
  │  get_memory_slots() → dmidecode -t mem  │
  │  get_disk_info()    → lsblk --json      │
  │  get_gpu_info()     → lspci             │
  │  get_motherboard_info() → dmidecode -t  │
  │  get_os_info()      → uname, /etc/os-release │
  └─────────────────────────────────────────┘
      │
      ▼
  Structured JSON output
      │
      ▼
  LLM Answer Generator
  "Turn raw data into plain-language answer"
      │
      ▼
  Response to user (with conversation memory for follow-ups)
```

---

## Project Structure

```
problem2_hardware_assistant/
├── main.py         # CLI entry point (rich terminal UI)
├── assistant.py    # LLM tool-calling + conversation memory
├── tools.py        # Tool registry, allow-listed commands, mock data for demo
└── .env            # GROQ_API_KEY
```

---

## Setup

```bash
# 1. Install dependencies
pip install groq python-dotenv rich

# 2. Set your Groq API key
# Edit .env:
GROQ_API_KEY=your_key_here

# 3. Run the assistant
python main.py
```

---

## Example Session

```
You: How much RAM do I have?
🔧 Tools used: get_memory_info, get_memory_slots

Assistant: You have 16 GB of DDR4 RAM running at 3200 MHz.
           It's installed in 1 of 2 available slots.
           The board supports up to 64 GB, so you can add one more stick of up to 48 GB.

You: Is my SSD NVMe?
🔧 Tools used: get_disk_info

Assistant: Yes, you have a Samsung MZVLB512HAJQ NVMe SSD with 512 GB capacity.
           NVMe drives are significantly faster than SATA SSDs.

You: And what about the GPU?
🔧 Tools used: get_gpu_info

Assistant: You have an NVIDIA GeForce GTX 1650 Ti with 4 GB of VRAM.
```

---

## Tool Registry (Allow-list)

| Tool | Command | Needs Root | What it returns |
|------|---------|------------|-----------------|
| `get_cpu_info` | `lscpu` | No | Model, cores, threads, arch, cache |
| `get_memory_info` | `free -h` | No | Total, used, free RAM |
| `get_memory_slots` | `dmidecode -t memory` | Yes | Slots total/used, max capacity |
| `get_disk_info` | `lsblk --json` | No | Disks, sizes, NVMe/SSD/HDD type |
| `get_gpu_info` | `lspci` | No | GPU model |
| `get_motherboard_info` | `dmidecode -t baseboard` | Yes | Manufacturer, model |
| `get_os_info` | `uname`, `/etc/os-release` | No | Distro, kernel |

**Only these exact commands can run** — no arbitrary shell execution.

---

## Design Decisions

### Safety
- **Explicit allow-list**: only pre-approved commands in `ALLOWED_COMMANDS` set can execute
- All commands are **read-only** — no writes, no installs, no network calls
- **No arbitrary shell execution** — commands are passed as `list[str]` to `subprocess.run`, never as a shell string (prevents injection)
- Subprocess **timeout: 10 seconds** per command

### Permissions
- Commands needing root (`dmidecode`) are flagged with `needs_root=True`
- If they fail due to permissions, the assistant returns a **partial answer** with a clear note: *"Run with sudo for full memory slot info"*
- Never crashes — always returns structured data or a graceful error dict

### Accuracy (No Hallucination)
- LLM is **only shown real tool output** — it cannot invent specs
- If a tool fails or returns empty data, the LLM is told so explicitly and says *"I don't have that information"*
- Tool results are **cached within a session** — follow-up questions reuse existing data

### Conversation Memory
- Last 6 turns of history are passed to the LLM for context
- Follow-ups like *"and what about the GPU?"* work because the LLM knows what was already asked
- Tool results are cached so *"tell me more about my RAM"* doesn't re-run commands

### Privacy
- **No data leaves the machine** beyond the LLM API call (Groq)
- For full privacy: swap Groq for a local model (Ollama) — only the LLM call in `assistant.py` needs changing
- Hardware data is never logged or persisted

### Portability
- Handles missing tools gracefully (`FileNotFoundError` caught per command)
- On non-Linux systems (Windows/Mac), returns realistic **mock data** for demo purposes
- Distro differences handled via `/etc/os-release` with safe fallbacks

---

## Running on Windows (Demo Mode)

Since this machine runs Windows, the assistant uses realistic mock hardware data:
- Intel Core i7-10750H, 16 GB DDR4, Samsung 512 GB NVMe, NVIDIA GTX 1650 Ti

On a real Linux machine, all tools call actual system commands.
