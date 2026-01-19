from __future__ import annotations

from typing import Any


def tool_schemas() -> list[dict[str, Any]]:
    """OpenAI tool schemas (function calling).

    Важно: инструменты намеренно обобщённые.
    Никаких site-specific селекторов/URL.
    """

    return [
        {
            "type": "function",
            "function": {
                "name": "browser_open",
                "description": "Открыть видимый браузер и (опционально) перейти по URL.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "Начальный URL (опционально)"}
                    },
                    "required": [],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "browser_navigate",
                "description": "Перейти по URL в текущей вкладке.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string"},
                    },
                    "required": ["url"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "browser_new_tab",
                "description": "Открыть новую вкладку.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "browser_switch_tab",
                "description": "Переключиться на вкладку по индексу.",
                "parameters": {
                    "type": "object",
                    "properties": {"index": {"type": "integer"}},
                    "required": ["index"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "browser_snapshot",
                "description": "Снимок видимых элементов (роль/текст/атрибуты/bbox) + краткий контекст страницы.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "browser_click",
                "description": "Клик по элементу из последнего snapshot. target задаётся кандидатом (id) или эвристикой.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "target": {
                            "type": "object",
                            "description": "Цель клика. Обычно {id:int}.",
                            "properties": {
                                "id": {"type": "integer"},
                                "hint": {"type": "string", "description": "Если id нет: подсказка/текст"},
                            },
                            "required": [],
                        },
                        "expect_navigation": {"type": "boolean", "default": True},
                    },
                    "required": ["target"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "browser_type",
                "description": "Ввести текст в поле ввода из последнего snapshot.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "target": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "integer"},
                                "hint": {"type": "string"},
                            },
                            "required": [],
                        },
                        "text": {"type": "string"},
                        "clear_first": {"type": "boolean", "default": True},
                    },
                    "required": ["target", "text"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "browser_scroll",
                "description": "Прокрутка страницы.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "direction": {"type": "string", "enum": ["down", "up"]},
                        "amount": {"type": "integer", "description": "Пиксели"},
                    },
                    "required": ["direction", "amount"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "browser_wait",
                "description": "Подождать: таймаут или условие (networkidle/domcontentloaded).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "mode": {"type": "string", "enum": ["timeout", "networkidle", "domcontentloaded"]},
                        "timeout_ms": {"type": "integer", "default": 2000},
                    },
                    "required": ["mode"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "browser_extract",
                "description": "Извлечь структурированные данные (цены/даты/таблицы/карточки) по запросу.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "max_items": {"type": "integer", "default": 10},
                    },
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "ask_user",
                "description": "Задать вопрос пользователю, когда без него нельзя продолжать (логин/код/подтверждение опасного действия/уточнение).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string"},
                        "choices": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["question"],
                },
            },
        },
    ]
