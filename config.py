import os
from dataclasses import dataclass
from typing import Tuple
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    bot_token: str
    gemini_api_key: str
    gemini_model: str
    admin_ids: Tuple[int, ...]
    timezone: ZoneInfo
    briefing_hour: int
    db_path: str


def load_config() -> Config:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise ValueError("BOT_TOKEN .env faylida topilmadi!")

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

    raw_admins = os.getenv("ADMIN_IDS", "") or os.getenv("OWNER_ID", "")
    admin_ids = tuple(
        int(x.strip()) for x in raw_admins.split(",") if x.strip().isdigit()
    )

    tz_name = os.getenv("TIMEZONE", "Asia/Tashkent").strip()
    briefing_raw = os.getenv("BRIEFING_HOUR", "8").strip()
    briefing_hour = int(briefing_raw) if briefing_raw.isdigit() else 8

    db_path = os.getenv("DB_PATH", "assistant.db").strip() or "assistant.db"
    db_dir = os.path.dirname(db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    return Config(
        bot_token=token,
        gemini_api_key=gemini_key,
        gemini_model=gemini_model,
        admin_ids=admin_ids,
        timezone=ZoneInfo(tz_name),
        briefing_hour=max(0, min(23, briefing_hour)),
        db_path=db_path,
    )
