"""
Hardware inspection tools — read-only, allow-listed commands only.
On Windows (dev/demo mode) we return realistic mock data so the
assistant can still be demonstrated without a Linux machine.
"""

import subprocess
import platform
import json
from typing import Optional

IS_LINUX = platform.system() == "Linux"

# ── Allow-list ────────────────────────────────────────────────────────────────
ALLOWED_COMMANDS = {
    "lscpu", "lsblk", "free", "lspci", "uname",
    "dmidecode", "df", "lsusb", "cat", "lshw",
}

# ── Mock data for Windows demo ────────────────────────────────────────────────
MOCK_DATA = {
    "cpu": {
        "model": "Intel(R) Core(TM) i7-10750H CPU @ 2.60GHz",
        "cores": 6,
        "threads": 12,
        "architecture": "x86_64",
        "max_mhz": "5000.0000",
        "cache_l3": "12 MB",
    },
    "memory": {
        "total_gb": 16.0,
        "used_gb": 9.2,
        "free_gb": 6.8,
        "slots_total": 2,
        "slots_used": 1,
        "max_capacity_gb": 64,
        "type": "DDR4",
        "speed_mhz": 3200,
    },
    "disks": [
        {
            "name": "nvme0n1",
            "size": "512G",
            "type": "NVMe SSD",
            "interface": "NVMe",
            "model": "Samsung MZVLB512HAJQ",
            "rotational": False,
        }
    ],
    "gpu": {
        "model": "NVIDIA GeForce GTX 1650 Ti",
        "vram_mb": 4096,
        "driver": "470.86",
    },
    "motherboard": {
        "manufacturer": "ASUSTeK COMPUTER INC.",
        "product": "TUF Gaming FX505DT",
        "bios_version": "V310",
    },
    "os": {
        "system": "Linux",
        "distro": "Ubuntu 22.04.3 LTS",
        "kernel": "5.15.0-91-generic",
    },
    "battery": {
        "status": "Discharging",
        "capacity_percent": 78,
        "health": "Good",
    },
}


def _run_command(cmd: list[str], needs_root: bool = False) -> dict:
    """Run a single allow-listed command and return structured result."""
    if cmd[0] not in ALLOWED_COMMANDS:
        return {"error": f"Command '{cmd[0]}' is not in the allow-list."}
    if not IS_LINUX:
        return {"error": "not_linux", "mock": True}
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=10
        )
        if result.returncode != 0 and needs_root:
            return {
                "error": "requires_root",
                "hint": "Run the assistant with sudo for full hardware info.",
                "partial": result.stdout,
            }
        return {"output": result.stdout, "stderr": result.stderr}
    except FileNotFoundError:
        return {"error": f"Tool '{cmd[0]}' not found on this system."}
    except subprocess.TimeoutExpired:
        return {"error": "Command timed out."}


# ── Individual tool functions ─────────────────────────────────────────────────

def get_cpu_info() -> dict:
    """Return CPU model, cores, threads, architecture."""
    if not IS_LINUX:
        return MOCK_DATA["cpu"]
    raw = _run_command(["lscpu"])
    if "error" in raw:
        return raw
    info = {}
    for line in raw["output"].splitlines():
        if ":" in line:
            key, _, val = line.partition(":")
            info[key.strip()] = val.strip()
    return {
        "model": info.get("Model name", "Unknown"),
        "architecture": info.get("Architecture", "Unknown"),
        "cores": info.get("Core(s) per socket", "Unknown"),
        "threads": info.get("Thread(s) per core", "Unknown"),
        "max_mhz": info.get("CPU max MHz", "Unknown"),
        "cache_l3": info.get("L3 cache", "Unknown"),
    }


def get_memory_info() -> dict:
    """Return RAM total, used, free in GB."""
    if not IS_LINUX:
        return MOCK_DATA["memory"]
    raw = _run_command(["free", "-h"])
    if "error" in raw:
        return raw
    lines = raw["output"].splitlines()
    if len(lines) < 2:
        return {"error": "Could not parse memory info."}
    parts = lines[1].split()
    return {
        "total": parts[1] if len(parts) > 1 else "Unknown",
        "used": parts[2] if len(parts) > 2 else "Unknown",
        "free": parts[3] if len(parts) > 3 else "Unknown",
    }


def get_memory_slots() -> dict:
    """Return RAM slot info (needs root via dmidecode)."""
    if not IS_LINUX:
        return MOCK_DATA["memory"]
    raw = _run_command(["dmidecode", "-t", "memory"], needs_root=True)
    if "error" in raw:
        return raw
    text = raw.get("output", "") + raw.get("partial", "")
    slots_total = text.count("Memory Device")
    slots_used = text.count("Size:") - text.count("No Module Installed") - text.count("Size: No Module Installed")
    return {
        "slots_total": slots_total,
        "slots_used": max(slots_used, 0),
        "raw_snippet": text[:500],
    }


def get_disk_info() -> dict:
    """Return disk names, sizes, types (NVMe/SSD/HDD)."""
    if not IS_LINUX:
        return {"disks": MOCK_DATA["disks"]}
    raw = _run_command(["lsblk", "-o", "NAME,SIZE,TYPE,ROTA,MODEL", "--json"])
    if "error" in raw:
        return raw
    try:
        data = json.loads(raw["output"])
        disks = []
        for dev in data.get("blockdevices", []):
            if dev.get("type") == "disk":
                rota = dev.get("rota", "1")
                is_nvme = dev.get("name", "").startswith("nvme")
                disk_type = "NVMe SSD" if is_nvme else ("SSD" if rota == "0" else "HDD")
                disks.append({
                    "name": dev.get("name"),
                    "size": dev.get("size"),
                    "type": disk_type,
                    "model": dev.get("model", "Unknown"),
                })
        return {"disks": disks}
    except json.JSONDecodeError:
        return {"error": "Could not parse lsblk output."}


def get_gpu_info() -> dict:
    """Return GPU model from lspci."""
    if not IS_LINUX:
        return MOCK_DATA["gpu"]
    raw = _run_command(["lspci"])
    if "error" in raw:
        return raw
    gpus = [line for line in raw["output"].splitlines()
            if "VGA" in line or "3D" in line or "Display" in line]
    return {"gpus": gpus if gpus else ["No discrete GPU detected"]}


def get_motherboard_info() -> dict:
    """Return motherboard manufacturer and model (needs root)."""
    if not IS_LINUX:
        return MOCK_DATA["motherboard"]
    raw = _run_command(["dmidecode", "-t", "baseboard"], needs_root=True)
    if "error" in raw:
        return raw
    text = raw.get("output", "") + raw.get("partial", "")
    info = {}
    for line in text.splitlines():
        if "Manufacturer:" in line:
            info["manufacturer"] = line.split(":", 1)[1].strip()
        if "Product Name:" in line:
            info["product"] = line.split(":", 1)[1].strip()
    return info or {"raw": text[:300]}


def get_os_info() -> dict:
    """Return OS, distro and kernel version."""
    if not IS_LINUX:
        return MOCK_DATA["os"]
    raw = _run_command(["uname", "-a"])
    kernel = raw.get("output", "").strip() if "error" not in raw else "Unknown"
    try:
        with open("/etc/os-release") as f:
            distro_raw = f.read()
        distro_info = {}
        for line in distro_raw.splitlines():
            if "=" in line:
                k, _, v = line.partition("=")
                distro_info[k.strip()] = v.strip().strip('"')
        distro = distro_info.get("PRETTY_NAME", "Unknown Linux")
    except Exception:
        distro = "Unknown Linux"
    return {"kernel": kernel, "distro": distro, "system": "Linux"}


# ── Tool registry (used by the LLM tool-caller) ───────────────────────────────

TOOLS = {
    "get_cpu_info": {
        "function": get_cpu_info,
        "description": "Get CPU model, cores, threads, architecture and cache.",
        "needs_root": False,
    },
    "get_memory_info": {
        "function": get_memory_info,
        "description": "Get RAM total, used and free memory.",
        "needs_root": False,
    },
    "get_memory_slots": {
        "function": get_memory_slots,
        "description": "Get RAM slot count, slots used and max capacity (needs root).",
        "needs_root": True,
    },
    "get_disk_info": {
        "function": get_disk_info,
        "description": "Get disk drives, sizes and types (NVMe/SSD/HDD).",
        "needs_root": False,
    },
    "get_gpu_info": {
        "function": get_gpu_info,
        "description": "Get GPU model and details.",
        "needs_root": False,
    },
    "get_motherboard_info": {
        "function": get_motherboard_info,
        "description": "Get motherboard manufacturer and model (needs root).",
        "needs_root": True,
    },
    "get_os_info": {
        "function": get_os_info,
        "description": "Get operating system, distro and kernel version.",
        "needs_root": False,
    },
}


def call_tool(name: str) -> dict:
    """Call a tool by name. Returns structured data or an error dict."""
    if name not in TOOLS:
        return {"error": f"Unknown tool: {name}"}
    return TOOLS[name]["function"]()
