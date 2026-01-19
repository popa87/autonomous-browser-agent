from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from langchain_openai import ChatOpenAI


@dataclass
class LLMResponse:
    content: Optional[str]
    tool_calls: list[dict[str, Any]]


class OpenAILLM:
    def __init__(self, api_key: str, model: str) -> None:
        self.model = model
        self.llm = ChatOpenAI(model=model, api_key=api_key)

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        # LangChain удобнее всего получает tool-схемы через bind_tools.
        # tools здесь — уже OpenAI-style schema (dict), это ок.
        bound = self.llm.bind_tools(tools)

        # messages у нас тоже в формате dict role/content — LangChain это понимает.
        msg = bound.invoke(messages)

        tool_calls: list[dict[str, Any]] = []
        # В LangChain tool calls лежат в additional_kwargs (зависит от версии)
        raw = (msg.additional_kwargs or {}).get("tool_calls") or []
        for tc in raw:
            tool_calls.append(
                {
                    "id": tc.get("id"),
                    "name": (tc.get("function") or {}).get("name"),
                    "arguments": (tc.get("function") or {}).get("arguments"),
                }
            )

        content = getattr(msg, "content", None)
        return LLMResponse(content=content, tool_calls=tool_calls)

    def summarize_notes(self, text: str) -> str:
        resp = self.llm.invoke(
            [
                {"role": "system", "content": "Сожми текст в 3–6 буллетов, только факты."},
                {"role": "user", "content": text[:12000]},
            ]
        )
        return (getattr(resp, "content", "") or "").strip()
