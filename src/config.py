
import os
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

APP_NAME = "ECHO 2.0"


def get_setting(name, default=""):
    try:
        value = st.secrets.get(name, None)
    except Exception:
        value = None

    if value is None:
        value = os.getenv(name, default)

    return str(value).strip()


MODE = get_setting("ECHO_MODE", "paper").lower()

ALPACA_API_KEY = get_setting("ALPACA_API_KEY")
ALPACA_SECRET_KEY = get_setting("ALPACA_SECRET_KEY")

DATABASE_PATH = get_setting("DATABASE_PATH", "data/echo.db")

PAPER_MODE = MODE == "paper"


def credentials_configured():
    return bool(ALPACA_API_KEY and ALPACA_SECRET_KEY)
