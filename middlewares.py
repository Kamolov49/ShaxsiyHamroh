from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, Optional
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from config import Config
from database import Database


def _detect_feature(event: TelegramObject) -> Optional[str]:
    if isinstance(event, Message):
        if event.voice:
            return "Ovozli AI"
        txt = (event.text or "").strip()
        if txt.startswith("/start"):
            return "Start"
        if txt.startswith("/ai"):
            return "AI Yordamchi"
        if txt.startswith("/summary") or txt == "📊 Kunlik xulosa":
            return "Kunlik xulosa"
        if txt.startswith("/settings") or txt == "⚙️ Sozlamalar":
            return "Sozlamalar"
        if txt.startswith("/support") or txt == "📩 Adminga murojaat":
            return "Murojaat"
        mapping = {
            "✅ Vazifalar": "Vazifalar",
            "/tasks": "Vazifalar",
            "⏰ Eslatmalar": "Eslatmalar",
            "/reminders": "Eslatmalar",
            "📝 Qaydlar": "Qaydlar",
            "/notes": "Qaydlar",
            "💰 Moliya": "Moliya",
            "/finance": "Moliya",
            "🔥 Odatlar & Fokus": "Odatlar & Fokus",
            "/habits": "Odatlar & Fokus",
            "🤖 AI Yordamchi": "AI Yordamchi",
            "/menu": "Menyu",
        }
        return mapping.get(txt)

    if isinstance(event, CallbackQuery) and event.data:
        prefix = event.data.split(":", 1)[0]
        cb_map = {
            "task": "Vazifalar",
            "rem": "Eslatmalar",
            "note": "Qaydlar",
            "fin": "Moliya",
            "hab": "Odatlar & Fokus",
            "focus": "Odatlar & Fokus",
            "ai": "AI Yordamchi",
            "set": "Sozlamalar",
            "sup": "Murojaat",
        }
        return cb_map.get(prefix)
    return None


class UserTrackingMiddleware(BaseMiddleware):
    """Foydalanuvchini ro'yxatdan o'tkazadi, ban/texnik rejimni tekshiradi va faollikni yozadi."""

    def __init__(self, db: Database, config: Config) -> None:
        self.db = db
        self.config = config

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user and not user.is_bot:
            now_iso = datetime.now(self.config.timezone).isoformat()
            await self.db.upsert_user(
                user_id=user.id,
                username=user.username or "",
                full_name=user.full_name or "",
                now_iso=now_iso,
            )

            is_adm = user.id in self.config.admin_ids
            if not is_adm:
                db_user = await self.db.get_user(user.id)
                if db_user and db_user.get("is_banned"):
                    if isinstance(event, Message):
                        await event.answer("🚫 Sizning botdan foydalanishingiz cheklangan.")
                    elif isinstance(event, CallbackQuery):
                        await event.answer("🚫 Kirish cheklangan.", show_alert=True)
                    return None

                maint = await self.db.get_app_setting("maintenance_mode", "0")
                if maint == "1":
                    if isinstance(event, Message):
                        await event.answer(
                            "🛠 Botda texnik ishlar olib borilmoqda. Birozdan so'ng qayta urinib ko'ring."
                        )
                    elif isinstance(event, CallbackQuery):
                        await event.answer("🛠 Texnik ishlar ketmoqda.", show_alert=True)
                    return None

            feature = _detect_feature(event)
            if feature:
                await self.db.log_activity(user.id, feature, now_iso)
        return await handler(event, data)
