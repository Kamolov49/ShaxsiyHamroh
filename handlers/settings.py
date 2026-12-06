from datetime import datetime
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from config import Config
from database import Database
from keyboards import cancel_kb, main_menu_kb, settings_menu_kb

router = Router()


class SettingsStates(StatesGroup):
    waiting_briefing_hour = State()
    waiting_budget = State()


async def _render_settings(db: Database, user_id: int, config: Config):
    u = await db.get_user(user_id)
    enabled = bool(u.get("briefing_enabled", 1)) if u else True
    hour = int(u.get("briefing_hour", config.briefing_hour)) if u else config.briefing_hour
    budget = float(u.get("monthly_budget", 0)) if u else 0.0
    bud_txt = f"{budget:,.0f} so'm" if budget > 0 else "Belgilanmagan"
    text = (
        "⚙️ <b>Shaxsiy sozlamalar</b>\n\n"
        f"• <b>Tonggi xulosa:</b> {'Yoqilgan' if enabled else 'O‘chirilgan'}\n"
        f"• <b>Tonggi xabar vaqti:</b> {hour:02d}:00\n"
        f"• <b>Oylik byudjet limiti:</b> {bud_txt}\n\n"
        "<i>Byudjet limiti belgilansa, oylik xarajat 80% va 100% ga yetganda ogohlantirish olasiz.</i>"
    )
    kb = settings_menu_kb(enabled, hour, budget)
    return text, kb


@router.message(Command("settings"))
@router.message(F.text == "⚙️ Sozlamalar")
async def settings_home(
    message: Message, state: FSMContext, db: Database, config: Config
) -> None:
    await state.clear()
    text, kb = await _render_settings(db, message.from_user.id, config)
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data == "set:toggle_briefing")
async def settings_toggle_briefing(
    cb: CallbackQuery, db: Database, config: Config
) -> None:
    u = await db.get_user(cb.from_user.id)
    cur = int(u.get("briefing_enabled", 1)) if u else 1
    await db.update_user_settings(cb.from_user.id, briefing_enabled=(0 if cur else 1))
    text, kb = await _render_settings(db, cb.from_user.id, config)
    await cb.message.edit_text(text, reply_markup=kb)
    await cb.answer("Yangilandi!")


@router.callback_query(F.data == "set:briefing_hour")
async def settings_hour_start(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(SettingsStates.waiting_briefing_hour)
    await cb.message.answer(
        "🕒 Tonggi xulosa nechada yuborilsin? (0 dan 23 gacha soat raqamini yozing, masalan: <code>7</code> yoki <code>9</code>):",
        reply_markup=cancel_kb(),
    )
    await cb.answer()


@router.message(SettingsStates.waiting_briefing_hour)
async def settings_hour_save(
    message: Message, state: FSMContext, db: Database, config: Config
) -> None:
    raw = (message.text or "").strip().split(":")[0]
    if not raw.isdigit() or not (0 <= int(raw) <= 23):
        await message.answer("❌ 0 dan 23 gacha bo'lgan butun son kiriting (masalan: 8).")
        return
    hour = int(raw)
    await db.update_user_settings(message.from_user.id, briefing_hour=hour)
    await state.clear()
    await message.answer(
        f"✅ Tonggi xulosa vaqti <b>{hour:02d}:00</b> ga o'zgartirildi.",
        reply_markup=main_menu_kb(),
    )


@router.callback_query(F.data == "set:budget")
async def settings_budget_start(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(SettingsStates.waiting_budget)
    await cb.message.answer(
        "💰 Oylik xarajat limitini so'mda kiriting (masalan: <code>3000000</code>).\n"
        "Limitni o'chirish uchun <code>0</code> yuboring:",
        reply_markup=cancel_kb(),
    )
    await cb.answer()


@router.message(SettingsStates.waiting_budget)
async def settings_budget_save(
    message: Message, state: FSMContext, db: Database, config: Config
) -> None:
    raw = (message.text or "").replace(" ", "").replace(",", "")
    try:
        val = float(raw)
        if val < 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Iltimos, 0 yoki musbat raqam kiriting.")
        return
    await db.update_user_settings(message.from_user.id, monthly_budget=val)
    await state.clear()
    msg = (
        f"✅ Oylik byudjet limiti <b>{val:,.0f} so'm</b> qilib belgilandi."
        if val > 0
        else "✅ Oylik byudjet limiti o'chirildi."
    )
    await message.answer(msg, reply_markup=main_menu_kb())


async def check_budget_warning(
    db: Database, user_id: int, config: Config
) -> str:
    """Xarajat qo'shilganda oylik byudjet limitini tekshiradi."""
    u = await db.get_user(user_id)
    if not u:
        return ""
    limit = float(u.get("monthly_budget", 0))
    if limit <= 0:
        return ""
    now = datetime.now(config.timezone)
    start_month = f"{now.year:04d}-{now.month:02d}-01T00:00:00"
    summary = await db.get_finance_summary(user_id, start_month, now.isoformat())
    expense = float(summary.get("expense", 0))
    pct = (expense / limit) * 100
    if pct >= 100:
        return (
            f"\n\n🚨 <b>Diqqat!</b> Oylik byudjet limitingiz to'ldi "
            f"({expense:,.0f} / {limit:,.0f} so'm — <b>{pct:.0f}%</b>)!"
        )
    if pct >= 80:
        return (
            f"\n\n⚠️ <b>Ogohlantirish:</b> Oylik byudjet limitingizning "
            f"<b>{pct:.0f}%</b> qismi sarflandi ({expense:,.0f} / {limit:,.0f} so'm)."
        )
    return ""
