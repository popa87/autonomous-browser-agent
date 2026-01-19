from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

from rich.console import Console


@dataclass
class Logger:
    console: Console

    def line(self, msg: str) -> None:
        self.console.print(msg)

    def plan(self, text: str) -> None:
        self.console.print(f"[cyan]PLAN:[/cyan] {text}")

    def reflect(self, text: str) -> None:
        self.console.print(f"[magenta]REFLECT:[/magenta] {text}")

    def obs(self, text: str) -> None:
        self.console.print(f"[green]OBS:[/green] {text}")

    def tool_call(self, name: str, args: dict[str, Any]) -> None:
        payload = json.dumps(args, ensure_ascii=False, indent=None)
        ts = time.strftime("%H:%M:%S")
        self.console.print(f"[bold yellow]{ts} TOOL[/bold yellow] {name} {payload}")

    def tool_result(self, name: str, result: Any) -> None:
        if isinstance(result, (dict, list)):
            preview = json.dumps(result, ensure_ascii=False)[:4000]
        else:
            preview = str(result)[:4000]
        self.console.print(f"[dim]RESULT {name}: {preview}[/dim]")
