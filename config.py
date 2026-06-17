import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

PAYKASSMA_LOGIN = os.getenv("PAYKASSMA_LOGIN", "")
PAYKASSMA_PASSWORD = os.getenv("PAYKASSMA_PASSWORD", "")

TABLE_URL = os.getenv(
    "TABLE_URL",
    "https://pro.paykassma.com/Table/38/115/",
)

CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "60"))

# TEST_MODE=true — генерирует случайные строки вместо реального парсинга
TEST_MODE = os.getenv("TEST_MODE", "false").lower() in ("true", "1", "yes")

COOKIES_FILE = "session_cookies.json"
SEEN_ROWS_FILE = "seen_rows.json"

LOGIN_URL = "https://pro.paykassma.com/"
