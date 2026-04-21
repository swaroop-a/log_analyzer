"""
Pluggable LLM client module.
All LLM calls in the system MUST go through this module.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from typing import Any

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from config import GROQ_API_KEY, LLM_MODEL
from utils.logger import get_logger

logger = get_logger("llm_client")


# ---------------------------------------------------------------------------
# Base interface
# ---------------------------------------------------------------------------

class LLMClient(ABC):
    """Abstract LLM client interface."""

    @abstractmethod
    def generate(self, prompt: str, system: str = "") -> str:
        """Single-turn text generation."""

    @abstractmethod
    def chat(self, messages: list[dict[str, str]]) -> str:
        """Multi-turn chat completion."""


# ---------------------------------------------------------------------------
# Groq (LangChain) — tool-calling capable
# ---------------------------------------------------------------------------

class GroqClient(LLMClient):
    """LangChain-backed Groq client with tool-calling support."""

    def __init__(self, model: str = LLM_MODEL, api_key: str = GROQ_API_KEY) -> None:
        self._llm = ChatGroq(
            model=model,
            api_key=api_key,
            temperature=0.2,
        )
        logger.info(f"GroqClient initialized with model={model}")

    def generate(self, prompt: str, system: str = "") -> str:
        msgs: list[Any] = []
        if system:
            msgs.append(SystemMessage(content=system))
        msgs.append(HumanMessage(content=prompt))
        response = self._llm.invoke(msgs)
        return str(response.content)

    def chat(self, messages: list[dict[str, str]]) -> str:
        lc_msgs: list[Any] = []
        for m in messages:
            role = m.get("role", "user")
            content = m.get("content", "")
            if role == "system":
                lc_msgs.append(SystemMessage(content=content))
            elif role == "assistant":
                lc_msgs.append(AIMessage(content=content))
            else:
                lc_msgs.append(HumanMessage(content=content))
        response = self._llm.invoke(lc_msgs)
        return str(response.content)

    def get_langchain_llm(self) -> ChatGroq:
        """Expose the raw LangChain LLM for use in LangGraph nodes."""
        return self._llm


# ---------------------------------------------------------------------------
# Mock client for testing
# ---------------------------------------------------------------------------

class MockClient(LLMClient):
    """Deterministic mock for unit tests — no API calls."""

    def generate(self, prompt: str, system: str = "") -> str:
        return (
            "ROOT CAUSE: Mock root cause analysis.\n"
            "FIX: Replace the offending line with a safe alternative.\n"
            "DIFF:\n- bad_line()\n+ safe_line()\n"
            "CONFIDENCE: 0.85\nRISK: low"
        )

    def chat(self, messages: list[dict[str, str]]) -> str:
        return self.generate(messages[-1].get("content", ""))


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def get_llm_client(provider: str | None = None) -> LLMClient:
    """
    Factory: returns the correct LLMClient implementation.

    Supported providers: 'groq', 'mock'
    Falls back to env var LLM_PROVIDER, then 'groq'.
    """
    provider = (provider or os.getenv("LLM_PROVIDER", "groq")).lower()
    if provider == "groq":
        return GroqClient()
    elif provider == "mock":
        return MockClient()
    else:
        raise ValueError(f"Unsupported LLM provider: {provider!r}. Choose 'groq' or 'mock'.")
