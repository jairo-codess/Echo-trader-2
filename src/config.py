
import os
from dotenv import load_dotenv

load_dotenv()

APP_NAME = "ECHO 2.0"

MODE = os.getenv("ECHO_MODE", "paper").lower()

ALPACA_API_KEY = os.getenv("ALPACA_API_KEY", "")
ALPACA_SECRET_KEY = os.getenv("ALPACA_SECRET_KEY", "")

DATABASE_PATH = os.getenv("DATABASE_PATH", "data/echo.db")

PAPER_MODE = MODE == "paper"

def credentials_configured():
    return bool(ALPACA_API_KEY and ALPACA_SECRET_KEY)
