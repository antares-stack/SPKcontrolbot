"""
Paykassma Table Monitor Bot
----------------------------
Polls a Paykassma table on a configurable interval and sends Telegram
notifications for every new row that appears.

Set TEST_MODE=true in .env to run without website credentials.
The bot waits for the user to send /start before delivering any notifications.
"""

import asyncio
import logging
import random
import sys
from datetime import datetime

from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    CHECK_INTERVAL,
    SEEN_ROWS_FILE,
    TABLE_URL,
    TEST_MODE,
)
from scraper import (
    get_authenticated_page,
    fetch_table_rows,
    row_key,
    load_seen_rows,
    save_seen_rows,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

bot = Bot(token=TELEGRAM_BOT_TOKEN)
dp = Dispatcher()

_browser_state: dict = {}

# Set to True once the user sends /start — prevents "chat not found" errors
_chat_activated: bool = False

# ── Test mode helpers ──────────────────────────────────────────────────────────

_TEST_STATUSES = ["New", "Pending", "Active", "Confirmed"]
_TEST_COUNTER = 0


def _generate_test_row() -> dict:
    global _TEST_COUNTER
    _TEST_COUNTER += 1
    return {
        "ID": str(random.randint(100000, 999999)),
        "Type": "Deposit",
        "Amount": f"{random.uniform(10, 10000):.2f} USD",
        "Status": random.choice(_TEST_STATUSES),
        "Client": str(random.randint(1, 10)),
        "Date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Note": f"Test record #{_TEST_COUNTER}",
    }


def _format_row(row: dict) -> str:
    return "\n".join(f"*{k}:* {v}" for k, v in row.items() if v)


async def send_notification(row: dict) -> None:
    text = (
        "New row in table\n\n"
        + _format_row(row)
        + f"\n\n[Open table]({TABLE_URL})"
    )
    await bot.send_message(
        chat_id=TELEGRAM_CHAT_ID,
        text=text,
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )


async def _ensure_page():
    page = _browser_state.get("page")
    if page is None or page.is_closed():
        logger.info("Creating new browser session...")
        pw, browser, context, page = await get_authenticated_page()
        _browser_state.update(pw=pw, browser=browser, context=context, page=page)
    return _browser_state["page"]


async def _fetch_rows_test() -> list[dict]:
    """In test mode: randomly return 0 or 1 new fake row."""
    if random.random() < 0.6:
        return [_generate_test_row()]
    return []


async def check_table() -> None:
    global _chat_activated

    if not _chat_activated:
        logger.info("Waiting for user to send /start in Telegram before sending notifications.")
        return

    logger.info("Checking table... (TEST MODE)" if TEST_MODE else "Checking table...")
    try:
        if TEST_MODE:
            rows = await _fetch_rows_test()
            seen = load_seen_rows(SEEN_ROWS_FILE)
            for row in rows:
                key = row_key(row)
                if key not in seen:
                    await send_notification(row)
                    seen.add(key)
            save_seen_rows(SEEN_ROWS_FILE, seen)
            if not rows:
                logger.info("Test mode: no new rows this tick.")
            return

        page = await _ensure_page()
        rows = await fetch_table_rows(page)
        seen = load_seen_rows(SEEN_ROWS_FILE)

        # Seed on first run so we don't spam all existing rows
        if not seen and rows:
            logger.info("First run: seeding %d existing rows as already seen.", len(rows))
            seen = {row_key(r) for r in rows}
            save_seen_rows(SEEN_ROWS_FILE, seen)
            return

        new_rows = [r for r in rows if row_key(r) not in seen]
        if new_rows:
            logger.info("Found %d new row(s).", len(new_rows))
            for row in new_rows:
                await send_notification(row)
                seen.add(row_key(row))
            save_seen_rows(SEEN_ROWS_FILE, seen)
        else:
            logger.info("No new rows.")

    except Exception as exc:
        logger.error("Error during table check: %s", exc, exc_info=True)
        _browser_state.pop("page", None)
        try:
            await bot.send_message(
                chat_id=TELEGRAM_CHAT_ID,
                text=f"Table check error:\n`{exc}`\n\nWill retry on next interval.",
                parse_mode="Markdown",
            )
        except Exception:
            logger.warning("Could not send error notification to Telegram.")


# ── Telegram commands ──────────────────────────────────────────────────────────

@dp.message(Command("start"))
async def cmd_start(message: Message) -> None:
    global _chat_activated
    _chat_activated = True
    logger.info("Chat activated by user.")

    mode_label = "TEST MODE (random rows)" if TEST_MODE else "LIVE MODE (real website)"
    await message.answer(
        f"Bot is running!\n\n"
        f"Mode: *{mode_label}*\n"
        f"Checking table every *{CHECK_INTERVAL} sec.*\n\n"
        "Commands:\n"
        "/status - bot status\n"
        "/check - check right now",
        parse_mode="Markdown",
    )


@dp.message(Command("status"))
async def cmd_status(message: Message) -> None:
    seen = load_seen_rows(SEEN_ROWS_FILE)
    if TEST_MODE:
        session_label = "test mode (no browser needed)"
    else:
        page = _browser_state.get("page")
        session_ok = page is not None and not page.is_closed()
        session_label = "active" if session_ok else "not initialized"

    await message.answer(
        f"*Bot status*\n\n"
        f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"Check interval: {CHECK_INTERVAL} sec.\n"
        f"Notifications sent: {len(seen)}\n"
        f"Session: {session_label}",
        parse_mode="Markdown",
    )


@dp.message(Command("check"))
async def cmd_check(message: Message) -> None:
    await message.answer("Checking table...")
    await check_table()
    await message.answer("Done.")


# ── Entry point ────────────────────────────────────────────────────────────────

async def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN is not set. Check your .env file.")
        sys.exit(1)
    if not TELEGRAM_CHAT_ID:
        logger.error("TELEGRAM_CHAT_ID is not set. Check your .env file.")
        sys.exit(1)

    scheduler = AsyncIOScheduler()
    scheduler.add_job(check_table, "interval", seconds=CHECK_INTERVAL)
    scheduler.start()

    logger.info("Bot started. Scheduler interval: %d seconds.", CHECK_INTERVAL)
    logger.info("==> Open Telegram and send /start to your bot to activate notifications <==")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
