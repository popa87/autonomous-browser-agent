from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from ab_agent.utils.logging import Logger


RISKY_WORDS = re.compile(
    r"\b(pay|payment|purchase|buy|checkout|order|submit|send|publish|delete|remove|confirm|apply)\b",
    re.IGNORECASE,
)


def _looks_risky(text: str) -> bool:
    return bool(RISKY_WORDS.search(text or ""))


@dataclass
class BrowserController:
    """Async Playwright wrapper for tool calling.

    Важно: мы не используем заранее написанные selectors/URL.
    Но мы *можем* генерировать пути к элементам на лету во время snapshot,
    чтобы кликать по найденному кандидату по его id.
    """

    logger: Logger
    browser: Optional[Browser] = None
    context: Optional[BrowserContext] = None
    pages: list[Page] = field(default_factory=list)

    # snapshot id -> generated xpath (valid until major DOM changes)
    _xpath_map: dict[int, str] = field(default_factory=dict)

    async def open(self, url: str | None = None) -> str:
        if self.browser is not None:
            return "already_open"

        pw = await async_playwright().start()
        self.browser = await pw.chromium.launch(headless=False)
        self.context = await self.browser.new_context(viewport={"width": 1280, "height": 800})
        page = await self.context.new_page()
        self.pages = [page]
        if url:
            await page.goto(url, wait_until="domcontentloaded")
        return "ok"

    def current_page(self) -> Page:
        if not self.pages:
            raise RuntimeError("Browser not opened")
        return self.pages[-1]

    async def close(self) -> None:
        try:
            if self.context:
                await self.context.close()
        finally:
            if self.browser:
                await self.browser.close()
        self.browser = None
        self.context = None
        self.pages = []
        self._xpath_map = {}

    async def new_tab(self) -> int:
        if not self.context:
            raise RuntimeError("Browser not opened")
        page = await self.context.new_page()
        self.pages.append(page)
        return len(self.pages) - 1

    async def switch_tab(self, index: int) -> str:
        if index < 0 or index >= len(self.pages):
            return f"invalid_index:{index}"
        page = self.pages[index]
        self.pages.pop(index)
        self.pages.append(page)
        await page.bring_to_front()
        return "ok"

    async def navigate(self, url: str) -> str:
        self._xpath_map = {}
        page = self.current_page()
        await page.goto(url, wait_until="domcontentloaded")
        return "ok"

    async def wait(self, mode: str, timeout_ms: int = 2000) -> str:
        page = self.current_page()
        if mode == "timeout":
            await asyncio.sleep(timeout_ms / 1000)
        elif mode in ("networkidle", "domcontentloaded"):
            await page.wait_for_load_state(mode, timeout=timeout_ms)
        else:
            raise ValueError(f"Unknown wait mode: {mode}")
        return "ok"

    async def scroll(self, direction: str, amount: int) -> str:
        page = self.current_page()
        dy = amount if direction == "down" else -amount
        await page.mouse.wheel(0, dy)
        return "ok"

    async def snapshot(self, max_items: int = 250) -> dict[str, Any]:
        """Снимок видимых элементов.

        Возвращает список кандидатов (роль/имя/атрибуты/bbox) + URL/Title.
        Каждый элемент получает `id` и сгенерированный XPath (`xpath`).
        """

        page = self.current_page()

        js = r"""
() => {
  const isVisible = (el) => {
    const style = window.getComputedStyle(el);
    if (style.visibility === 'hidden' || style.display === 'none') return false;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    // near-viewport filter
    if (r.bottom < 0 || r.right < 0 || r.top > window.innerHeight || r.left > window.innerWidth) return false;
    return true;
  };

  const roleOf = (el) => {
    const r = el.getAttribute('role');
    if (r) return r;
    const tag = el.tagName.toLowerCase();
    if (tag === 'a') return 'link';
    if (tag === 'button') return 'button';
    if (tag === 'input') {
      const t = (el.getAttribute('type') || 'text').toLowerCase();
      if (['submit','button'].includes(t)) return 'button';
      if (['checkbox'].includes(t)) return 'checkbox';
      if (['radio'].includes(t)) return 'radio';
      return 'input';
    }
    if (tag === 'select') return 'select';
    if (tag === 'textarea') return 'textarea';
    return 'generic';
  };

  const nameOf = (el) => {
    const aria = el.getAttribute('aria-label');
    const title = el.getAttribute('title');
    const alt = el.getAttribute('alt');
    const ph = el.getAttribute('placeholder');
    const txt = (el.innerText || '').trim();
    return (aria || title || alt || ph || txt).trim();
  };

  const attrs = (el) => {
    const out = {};
    for (const k of ['href','type','value','name','placeholder','aria-label','aria-expanded','aria-checked','checked']) {
      const v = el.getAttribute(k);
      if (v !== null && v !== '') out[k] = v;
    }
    return out;
  };

  const xpathOf = (el) => {
    // Build an XPath from element to root. Generated at runtime (no hardcoded selectors).
    if (el.id) return `//*[@id="${el.id}"]`;
    const parts = [];
    while (el && el.nodeType === Node.ELEMENT_NODE) {
      let ix = 1;
      let sib = el.previousElementSibling;
      while (sib) { if (sib.tagName === el.tagName) ix++; sib = sib.previousElementSibling; }
      const tag = el.tagName.toLowerCase();
      parts.unshift(`${tag}[${ix}]`);
      el = el.parentElement;
    }
    return '/' + parts.join('/');
  };

  const candidates = [];
  const all = Array.from(document.querySelectorAll('*'));

  for (const el of all) {
    if (!isVisible(el)) continue;
    const tag = el.tagName.toLowerCase();
    const role = roleOf(el);
    const interactive = ['a','button','input','select','textarea'].includes(tag)
      || ['link','button','input','select','textarea','checkbox','radio'].includes(role);

    const name = nameOf(el);
    if (!interactive && name.length < 20) continue;

    const r = el.getBoundingClientRect();
    candidates.push({
      role,
      tag,
      name: name.slice(0, 200),
      attributes: attrs(el),
      bbox: {x:r.x,y:r.y,width:r.width,height:r.height},
      xpath: xpathOf(el)
    });
  }

  return {
    url: location.href,
    title: document.title,
    viewport: {width: window.innerWidth, height: window.innerHeight},
    elements: candidates
  };
}
"""

        data: dict[str, Any] = await page.evaluate(js)
        elements: list[dict[str, Any]] = (data.get("elements") or [])[:max_items]

        self._xpath_map = {}
        normalized = []
        for i, el in enumerate(elements, start=1):
            xpath = str(el.get("xpath") or "")
            self._xpath_map[i] = xpath
            normalized.append(
                {
                    "id": i,
                    "role": str(el.get("role") or "generic"),
                    "tag": str(el.get("tag") or ""),
                    "name": str(el.get("name") or ""),
                    "attributes": dict(el.get("attributes") or {}),
                    "bbox": el.get("bbox"),
                }
            )

        data["elements"] = normalized
        return data

    async def _locate_by_snapshot_id(self, element_id: int):
        page = self.current_page()
        xpath = self._xpath_map.get(element_id)
        if not xpath:
            return None
        try:
            locator = page.locator(f"xpath={xpath}")
            return locator.first
        except Exception:
            return None

    async def _locate_by_hint(self, hint: str):
        page = self.current_page()
        hint = hint.strip()
        if not hint:
            return None
        # generic text match (not site specific)
        try:
            return page.get_by_text(hint, exact=False).first
        except Exception:
            return None

    async def click(self, target: dict[str, Any], expect_navigation: bool = True) -> dict[str, Any]:
        page = self.current_page()

        element_id = target.get("id")
        hint = str(target.get("hint") or "")

        locator = None
        if isinstance(element_id, int):
            locator = await self._locate_by_snapshot_id(element_id)
        if locator is None and hint:
            locator = await self._locate_by_hint(hint)

        risk = "high" if _looks_risky(hint) else "low"

        if locator is None:
            return {"status": "not_found", "risk": risk}

        # try infer risk from visible text
        try:
            txt = (await locator.inner_text()) or ""
            if _looks_risky(txt):
                risk = "high"
        except Exception:
            pass

        try:
            if expect_navigation:
                async with page.expect_navigation(wait_until="domcontentloaded", timeout=8000):
                    await locator.click()
            else:
                await locator.click()
            # DOM changed -> snapshot ids invalid
            self._xpath_map = {}
            return {"status": "ok", "risk": risk, "url": page.url}
        except Exception as e:
            return {"status": "error", "risk": risk, "error": str(e)}

    async def type(self, target: dict[str, Any], text: str, clear_first: bool = True) -> str:
        element_id = target.get("id")
        hint = str(target.get("hint") or "")

        locator = None
        if isinstance(element_id, int):
            locator = await self._locate_by_snapshot_id(element_id)
        if locator is None and hint:
            locator = await self._locate_by_hint(hint)

        if locator is None:
            return "not_found"

        try:
            await locator.click()
            if clear_first:
                await locator.fill("")
            await locator.type(text, delay=20)
            return "ok"
        except Exception as e:
            return f"error:{e}"

    async def extract(self, query: str, max_items: int = 10) -> dict[str, Any]:
        """Обобщённое извлечение.

        По умолчанию отдаёт:
        - текст страницы (обрезанный)
        - список ссылок
        - URL/Title

        LLM структурирует это по `query`.
        """

        page = self.current_page()

        js = r"""
(maxChars) => {
  const text = document.body ? document.body.innerText : '';
  const links = Array.from(document.querySelectorAll('a'))
    .slice(0, 250)
    .map(a => ({text: (a.innerText||'').trim().slice(0,120), href: a.href}))
    .filter(x => x.href && x.href.startsWith('http'));

  return {text: text.slice(0, maxChars), links};
}
"""

        payload = await page.evaluate(js, 15000)
        return {
            "query": query,
            "url": page.url,
            "title": await page.title(),
            "text": payload.get("text", ""),
            "links": (payload.get("links") or [])[:max_items],
        }
