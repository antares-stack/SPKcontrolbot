import json
import logging
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, BrowserContext, Page

from config import (
    PAYKASSMA_LOGIN,
    PAYKASSMA_PASSWORD,
    TABLE_URL,
    COOKIES_FILE,
    LOGIN_URL,
)

logger = logging.getLogger(__name__)


async def _save_cookies(context: BrowserContext) -> None:
    cookies = await context.cookies()
    Path(COOKIES_FILE).write_text(json.dumps(cookies, ensure_ascii=False, indent=2))
    logger.info("Cookies saved to %s", COOKIES_FILE)


async def _load_cookies(context: BrowserContext) -> bool:
    if not Path(COOKIES_FILE).exists():
        return False
    try:
        cookies = json.loads(Path(COOKIES_FILE).read_text())
        await context.add_cookies(cookies)
        logger.info("Cookies loaded from %s", COOKIES_FILE)
        return True
    except Exception as exc:
        logger.warning("Failed to load cookies: %s", exc)
        return False


async def _is_logged_in(page: Page) -> bool:
    """Check whether the current page is the authenticated dashboard."""
    try:
        await page.goto(TABLE_URL, wait_until="domcontentloaded", timeout=20_000)
        # If we land on a login/auth page, URL will differ or contain 'login'/'auth'
        current = page.url.lower()
        if "login" in current or "auth" in current or "sign" in current:
            return False
        # Check for a redirect to login by inspecting response status via JS
        title = await page.title()
        logger.debug("Page title after goto: %s", title)
        return True
    except Exception as exc:
        logger.warning("_is_logged_in check failed: %s", exc)
        return False


async def manual_login(page: Page) -> None:
    """
    Automated login: fills credentials and submits the form,
    then waits for the browser to navigate away from the login page.
    Raises RuntimeError if login cannot be completed (e.g. 2FA required).
    """
    if not PAYKASSMA_LOGIN or not PAYKASSMA_PASSWORD:
        raise RuntimeError(
            "PAYKASSMA_LOGIN and PAYKASSMA_PASSWORD must be set for live mode. "
            "Use TEST_MODE=true to run without credentials."
        )

    logger.info("Navigating to login page...")
    await page.goto(LOGIN_URL, wait_until="domcontentloaded")

    try:
        await page.fill('input[type="email"], input[name="email"], input[name="login"]', PAYKASSMA_LOGIN)
        await page.fill('input[type="password"]', PAYKASSMA_PASSWORD)
        logger.info("Credentials filled, submitting form...")
        await page.click('button[type="submit"], input[type="submit"]')
    except Exception as exc:
        raise RuntimeError(f"Could not fill or submit login form: {exc}") from exc

    try:
        # Wait up to 30s for redirect away from login page
        await page.wait_for_url(
            lambda url: "login" not in url.lower() and "auth" not in url.lower() and "sign" not in url.lower(),
            timeout=30_000,
        )
        logger.info("Login successful, redirected to: %s", page.url)
    except Exception as exc:
        raise RuntimeError(
            "Login did not complete within 30 seconds. "
            "The site may require 2FA or CAPTCHA, which cannot be automated on Railway. "
            f"Details: {exc}"
        ) from exc


async def get_authenticated_page() -> Optional[tuple]:
    """
    Returns (playwright, browser, context, page) with a valid session.
    Tries saved cookies first; if they are expired, runs manual login.
    Caller is responsible for closing playwright/browser when done.
    """
    pw = await async_playwright().start()
    browser = await pw.chromium.launch(headless=True)
    context = await browser.new_context()

    loaded = await _load_cookies(context)
    if loaded:
        page = await context.new_page()
        if await _is_logged_in(page):
            logger.info("Session restored from cookies.")
            return pw, browser, context, page
        else:
            logger.info("Saved cookies are expired, need fresh login.")
            await page.close()

    # Need fresh login
    page = await context.new_page()
    await manual_login(page)
    await _save_cookies(context)

    # Re-navigate to table after login
    await page.goto(TABLE_URL, wait_until="domcontentloaded", timeout=30_000)
    return pw, browser, context, page


async def fetch_table_rows(page: Page) -> list[dict]:
    """
    Parse all rows from the table on the current page.
    Returns a list of dicts, one per row, keys = column headers.
    """
    await page.goto(TABLE_URL, wait_until="networkidle", timeout=30_000)

    rows = await page.evaluate(
        """() => {
            const results = [];
            const table = document.querySelector('table');
            if (!table) return results;

            const headers = Array.from(table.querySelectorAll('thead th, thead td'))
                .map(th => th.innerText.trim());

            const bodyRows = table.querySelectorAll('tbody tr');
            bodyRows.forEach(tr => {
                const cells = Array.from(tr.querySelectorAll('td'));
                const rowData = {};
                cells.forEach((td, i) => {
                    const key = headers[i] || `col_${i}`;
                    rowData[key] = td.innerText.trim();
                });
                if (Object.keys(rowData).length > 0) {
                    results.push(rowData);
                }
            });
            return results;
        }"""
    )

    logger.info("Fetched %d rows from table.", len(rows))
    return rows


def row_key(row: dict) -> str:
    """Unique fingerprint for a row (all cell values joined)."""
    return "|".join(str(v) for v in row.values())


def load_seen_rows(filepath: str) -> set[str]:
    if not Path(filepath).exists():
        return set()
    try:
        data = json.loads(Path(filepath).read_text())
        return set(data)
    except Exception:
        return set()


def save_seen_rows(filepath: str, seen: set[str]) -> None:
    Path(filepath).write_text(json.dumps(list(seen), ensure_ascii=False, indent=2))
