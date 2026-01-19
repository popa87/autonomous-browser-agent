from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ab_agent.tools.browser import BrowserController
from ab_agent.utils.logging import Logger


@dataclass
class ToolRouter:
    browser: BrowserController
    logger: Logger

    async def call(self, name: str, args: dict[str, Any]) -> Any:
        self.logger.tool_call(name, args)

        # Dispatch
        if name == "browser_open":
            res = await self.browser.open(args.get("url"))
        elif name == "browser_navigate":
            res = await self.browser.navigate(args["url"])
        elif name == "browser_new_tab":
            res = await self.browser.new_tab()
        elif name == "browser_switch_tab":
            res = await self.browser.switch_tab(int(args["index"]))
        elif name == "browser_snapshot":
            res = await self.browser.snapshot()
        elif name == "browser_scroll":
            res = await self.browser.scroll(args["direction"], int(args["amount"]))
        elif name == "browser_wait":
            res = await self.browser.wait(args["mode"], int(args.get("timeout_ms", 2000)))
        elif name == "browser_type":
            res = await self.browser.type(args["target"], args["text"], bool(args.get("clear_first", True)))
        elif name == "browser_click":
            res = await self.browser.click(args["target"], bool(args.get("expect_navigation", True)))
            # Safety gate: if risky, require user confirmation before agent proceeds
            if isinstance(res, dict) and res.get("risk") == "high" and res.get("status") == "ok":
                res = {
                    "status": "needs_confirmation",
                    "question": "Действие похоже на необратимое (оплата/отправка/публикация/удаление). Подтвердить продолжение?",
                    "original": res,
                }
        elif name == "browser_extract":
            res = await self.browser.extract(args["query"], int(args.get("max_items", 10)))
        elif name == "ask_user":
            # ask_user выполняется на уровне агента (терминал), но логируем вызов
            res = {"status": "ask_user", **args}
        else:
            res = {"status": "error", "error": f"Unknown tool: {name}"}

        self.logger.tool_result(name, res)
        return res
