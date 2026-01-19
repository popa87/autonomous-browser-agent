from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class TaskMemory:
    goal: str
    constraints: list[str] = field(default_factory=list)
    done_steps: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    found: list[dict[str, Any]] = field(default_factory=list)
    tabs: list[str] = field(default_factory=list)

    def add_step(self, step: str) -> None:
        self.done_steps.append(step)

    def add_note(self, note: str) -> None:
        # keep notes short
        note = note.strip()
        if not note:
            return
        self.notes.append(note[:400])

    def add_found(self, item: dict[str, Any]) -> None:
        self.found.append(item)

    def render_for_prompt(self) -> str:
        parts = [f"GOAL: {self.goal}"]
        if self.constraints:
            parts.append("CONSTRAINTS:\n- " + "\n- ".join(self.constraints))
        if self.done_steps:
            parts.append("DONE:\n- " + "\n- ".join(self.done_steps[-12:]))
        if self.notes:
            parts.append("NOTES:\n- " + "\n- ".join(self.notes[-12:]))
        if self.found:
            parts.append(f"FOUND_ITEMS_COUNT: {len(self.found)}")
        return "\n\n".join(parts)
