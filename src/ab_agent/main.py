import asyncio
import os

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel

from ab_agent.agent.core import AutonomousAgent
from ab_agent.tools.browser import BrowserController
from ab_agent.tools.router import ToolRouter
from ab_agent.utils.logging import Logger


def main() -> None:
    load_dotenv()
    console = Console()
    console.print(
        Panel.fit(
            "Autonomous Browser Agent (async Playwright)\n"
            "Введите задачу одной строкой и наблюдайте работу агента.",
            title="ab-agent",
        )
    )

    task = console.input("\n[bold]Задача> [/bold]").strip()
    if not task:
        console.print("Пустая задача — выходим.")
        return

    openai_api_key = os.getenv("OPENAI_API_KEY")
    if not openai_api_key:
        console.print("[red]Не задан OPENAI_API_KEY (см. README).[/red]")
        return

    model = os.getenv("OPENAI_MODEL", "gpt-5.2")

    logger = Logger(console=console)

    async def runner() -> None:
        browser = BrowserController(logger=logger)
        router = ToolRouter(browser=browser, logger=logger)
        agent = AutonomousAgent(
            router=router,
            logger=logger,
            openai_api_key=openai_api_key,
            model=model,
        )
        try:
            await agent.run(task)
        finally:
            await browser.close()

    asyncio.run(runner())


if __name__ == "__main__":
    main()
