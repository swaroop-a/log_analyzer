"""Global configuration for the AI Log Analyzer system."""

import os
from dotenv import load_dotenv

load_dotenv()

# LLM
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "groq")
LLM_MODEL: str = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")

# Processing
MAX_ERRORS_PER_FILE: int = int(os.getenv("MAX_ERRORS_PER_FILE", "5"))
TOKEN_BUDGET: int = int(os.getenv("TOKEN_BUDGET", "2000"))

# Live monitoring
LIVE_POLL_INTERVAL: float = 0.5  # seconds

# Cache
CACHE_DIR: str = os.path.join(os.path.dirname(__file__), ".cache")
os.makedirs(CACHE_DIR, exist_ok=True)

# Safety keywords that trigger rejection
SAFETY_REJECT_PATTERNS: list[str] = [
    "remove auth",
    "skip validation",
    "bypass",
    "disable security",
    "no authentication",
    "eval(",
    "exec(",
    "__import__",
    "os.system(",
    "subprocess.call(",
]

# Context priorities (lines to expand)
CONTEXT_PRIORITY_LINES = {
    "P0": 0,    # exact line
    "P1": 20,   # ±20 lines
    "P2": 50,   # logical block (AST)
    "P3": 100,  # function
    "P4": 200,  # class
    "P5": -1,   # full file
}
