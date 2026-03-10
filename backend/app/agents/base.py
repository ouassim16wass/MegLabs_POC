from abc import ABC, abstractmethod
from typing import Any
import anthropic
from app.core.config import get_settings

settings = get_settings()


class BaseAgent(ABC):
    """Base class for all DataVox agents (§5 Architecture)."""

    def __init__(self, name: str, role: str):
        self.name = name
        self.role = role
        self.client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.model = "claude-sonnet-4-20250514"

    def call_llm(self, system_prompt: str, user_message: str, tools: list[dict] | None = None, max_tokens: int = 4096) -> Any:
        """Call Claude API with optional tool use."""
        messages = [{"role": "user", "content": user_message}]

        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system_prompt,
            "messages": messages,
        }
        if tools:
            kwargs["tools"] = tools

        response = self.client.messages.create(**kwargs)
        return response

    def call_llm_with_history(self, system_prompt: str, messages: list[dict], tools: list[dict] | None = None) -> Any:
        """Call Claude API with conversation history."""
        kwargs = {
            "model": self.model,
            "max_tokens": 4096,
            "system": system_prompt,
            "messages": messages,
        }
        if tools:
            kwargs["tools"] = tools

        response = self.client.messages.create(**kwargs)
        return response

    def extract_text(self, response) -> str:
        """Extract text content from Claude response."""
        for block in response.content:
            if block.type == "text":
                return block.text
        return ""

    def extract_tool_use(self, response) -> list[dict]:
        """Extract tool use blocks from Claude response."""
        tool_uses = []
        for block in response.content:
            if block.type == "tool_use":
                tool_uses.append({
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                })
        return tool_uses

    @abstractmethod
    async def process(self, **kwargs) -> dict[str, Any]:
        """Process a request. Must be implemented by each agent."""
        pass
