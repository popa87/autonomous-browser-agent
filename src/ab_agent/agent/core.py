from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from rich.console import Console

from ab_agent.agent.llm import OpenAILLM
from ab_agent.agent.memory import TaskMemory
from ab_agent.agent.prompts import SYSTEM_PROMPT
from ab_agent.tools.router import ToolRouter
from ab_agent.tools.schemas import tool_schemas
from ab_agent.utils.logging import Logger


@dataclass
class AutonomousAgent:
    router: ToolRouter
    logger: Logger
    openai_api_key: str
    model: str

    async def run(self, user_task: str) -> None:
        llm = OpenAILLM(api_key=self.openai_api_key, model=self.model)
        tools = tool_schemas()

        mem = TaskMemory(goal=user_task)

        # Chat history for the LLM (kept small; use mem for long-term)
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_task},
        ]

        # Always open browser first (visible)
        await self.router.call("browser_open", {"url": None})

        max_steps = 60
        for step in range(1, max_steps + 1):
            # Provide compressed memory
            messages.append({"role": "user", "content": f"\n\n[WORKING_MEMORY]\n{mem.render_for_prompt()}"})

            resp = llm.chat(messages=messages, tools=tools)

            if resp.content:
                # allow the model to output PLAN/REFLECT text
                text = resp.content.strip()
                if text:
                    # print but do not flood
                    for line in text.splitlines()[:30]:
                        if line.startswith("PLAN"):
                            self.logger.plan(line.replace("PLAN:", "").strip())
                        elif line.startswith("REFLECT"):
                            self.logger.reflect(line.replace("REFLECT:", "").strip())
                        else:
                            self.logger.line(line)

            if not resp.tool_calls:
                # final answer
                self.logger.line("\n[bold green]ГОТОВО.[/bold green]")
                return

            # Execute tool calls
            for tc in resp.tool_calls:
                name = tc["name"]
                try:
                    args = json.loads(tc["arguments"] or "{}")
                except Exception:
                    args = {}

                if name == "ask_user":
                    answer = await self._ask_user(args.get("question", "Нужны данные"), args.get("choices"))
                    messages.append({"role": "tool", "tool_call_id": tc["id"], "content": answer})
                    mem.add_note(f"Пользователь ответил: {answer}")
                    continue

                result = await self.router.call(name, args)

                # handle safety gate
                if isinstance(result, dict) and result.get("status") == "needs_confirmation":
                    ans = await self._ask_user(result.get("question", "Подтвердить действие?"), choices=["Да", "Нет"])
                    messages.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps({"user": ans, "blocked": ans.lower() not in ("да", "yes")}, ensure_ascii=False)})
                    mem.add_note(f"Подтверждение опасного действия: {ans}")
                    if ans.lower() not in ("да", "yes"):
                        self.logger.line("[yellow]Действие отменено пользователем. Агент продолжит искать безопасную альтернативу.[/yellow]")
                    continue

                # Feed tool output back
                messages.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(result, ensure_ascii=False)})

                # Lightweight memory updates
                if name == "browser_snapshot":
                    mem.add_step("Сделан snapshot страницы")
                    summary = llm.summarize_notes(
                        f"URL: {result.get('url')}\nTitle: {result.get('title')}\nElements: {len(result.get('elements', []))}"
                    )
                    mem.add_note(summary)
                elif name == "browser_extract":
                    mem.add_step(f"Извлечение данных: {args.get('query', '')[:60]}")
                    summary = llm.summarize_notes(
                        f"URL: {result.get('url')}\nTitle: {result.get('title')}\nText sample: {result.get('text','')[:2000]}"
                    )
                    mem.add_note(summary)

            # Keep messages small
            messages = self._trim_messages(messages)

        self.logger.line("[red]Достигнут лимит шагов. Остановлено.[/red]")

    async def _ask_user(self, question: str, choices: list[str] | None = None) -> str:
        console = self.logger.console if isinstance(self.logger.console, Console) else Console()
        if choices:
            console.print(f"[bold yellow]Вопрос:[/bold yellow] {question}")
            console.print(f"Варианты: {', '.join(choices)}")
        else:
            console.print(f"[bold yellow]Вопрос:[/bold yellow] {question}")
        return console.input("[bold]Ответ> [/bold]").strip()

    def _trim_messages(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        # keep system + last N
        sys = messages[0:1]
        tail = messages[-30:]
        # ensure the original user task stays near the top if present
        if len(messages) > 2 and messages[1].get("role") == "user":
            return sys + [messages[1]] + tail
        return sys + tail
