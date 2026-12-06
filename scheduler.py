import asyncio
import calendar
import html
import logging
from datetime import datetime, timedelta
from aiogram import Bot

from config import Config
from database import Database
from handlers.start import build_daily_summary

logger = logging.getLogger(__name__)


def _next_occurrence(current_dt: datetime, repeat_type: str, now: datetime) -> datetime:
    dt = current_dt
    while dt <= now:
        if repeat_type == "daily":
            dt = dt + timedelta(days=1)
        elif repeat_type == "weekly":
            dt = dt + timedelta(days=7)
        elif repeat_type == "monthly":
            year = dt.year + (dt.month // 12)
            month = (dt.month % 12) + 1
            max_day = calendar.monthrange(year, month)[1]
            dt = dt.replace(year=year, month=month, day=min(dt.day, max_day))
        else:
            break
    return dt


async def background_worker(bot: Bot, db: Database, config: Config) -> None:
    """Takrorlanuvchi eslatmalar va shaxsiy tonggi xulosalarni yuboradi."""
    while True:
        try:
            now = datetime.now(config.timezone)
            due = await db.get_due_reminders(now.isoformat())
            for r in due:
                repeat_type = r.get("repeat_type", "none")
                rep_label = {
                    "daily": " (🔁 Har kunlik)",
                    "weekly": " (📅 Haftalik)",
                    "monthly": " (🗓 Oylik)",
                }.get(repeat_type, "")
                try:
                    await bot.send_message(
                        r["user_id"],
                        f"⏰ <b>ESLATMA!</b>{rep_label}\n\n📌 {html.escape(r['text'])}",
                    )
                except Exception as send_err:
                    logger.warning(
                        "Eslatma yuborilmadi (user_id=%s): %s", r["user_id"], send_err
                    )

                if repeat_type in ("daily", "weekly", "monthly"):
                    cur_dt = datetime.fromisoformat(r["remind_at"])
                    if cur_dt.tzinfo is None:
                        cur_dt = cur_dt.replace(tzinfo=config.timezone)
                    nxt = _next_occurrence(cur_dt, repeat_type, now)
                    await db.update_reminder_time(r["id"], nxt.isoformat())
                else:
                    await db.mark_reminder_sent(r["id"])

            today_str = now.date().isoformat()
            if now.minute < 3:
                users = await db.get_users_for_briefing(today_str, now.hour)
                for u in users:
                    name = (
                        f"@{html.escape(u['username'])}"
                        if u["username"]
                        else html.escape(u["full_name"] or "do'stim")
                    )
                    try:
                        summary = await build_daily_summary(db, config, u["user_id"])
                        await bot.send_message(
                            u["user_id"],
                            f"🌅 <b>Xayrli tong, {name}!</b>\n\n{summary}",
                        )
                    except Exception as send_err:
                        logger.warning(
                            "Tonggi xulosa yuborilmadi (user_id=%s): %s",
                            u["user_id"],
                            send_err,
                        )
                    await db.mark_user_briefing_sent(u["user_id"], today_str)
        except Exception as exc:
            logger.exception("Scheduler xatoligi: %s", exc)

        await asyncio.sleep(15)
