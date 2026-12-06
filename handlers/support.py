import html
from contextlib import suppress
from datetime import datetime
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from config import Config
from database import Database
from keyboards import (
    admin_ticket_detail_kb,
    cancel_kb,
    main_menu_kb,
    support_category_kb,
)

router = Router()


class SupportStates(StatesGroup):
    waiting_category = State()
    waiting_message = State()


@router.message(Command("support"))
@router.message(F.text == "📩 Adminga murojaat")
async def support_home(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(SupportStates.waiting_category)
    await message.answer(
        "📩 <b>Adminga murojaat</b>\n"
        "Shikoyat, taklif yoki savolingiz bo'lsa, avval murojaat turini tanlang:",
        reply_markup=support_category_kb(),
    )


@router.callback_query(SupportStates.waiting_category, F.data.startswith("sup:cat:"))
async def support_category_chosen(cb: CallbackQuery, state: FSMContext) -> None:
    cat = cb.data.split(":")[-1]
    await state.update_data(category=cat)
    await state.set_state(SupportStates.waiting_message)
    await cb.message.answer(
        f"✍️ <b>{cat}</b> bo'yicha xabaringizni batafsil yozib yuboring:",
        reply_markup=cancel_kb(),
    )
    await cb.answer()


@router.message(SupportStates.waiting_message)
async def support_message_received(
    message: Message, state: FSMContext, db: Database, config: Config
) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer("Iltimos, murojaatingizni matn ko'rinishida yuboring.")
        return

    data = await state.get_data()
    category = data.get("category", "Savol")
    now_iso = datetime.now(config.timezone).isoformat()
    ticket_id = await db.create_ticket(
        message.from_user.id, category, text, now_iso
    )
    await state.clear()

    await message.answer(
        f"✅ <b>Murojaatingiz (#{ticket_id}) adminga yuborildi!</b>\n"
        "Admin ko'rib chiqqach, sizga shu yerda javob keladi.",
        reply_markup=main_menu_kb(),
    )

    uname = (
        f"@{html.escape(message.from_user.username)}"
        if message.from_user.username
        else "username yo'q"
    )
    fname = html.escape(message.from_user.full_name or "Nomsiz")
    admin_alert = (
        f"📩 <b>Yangi murojaat (#{ticket_id})</b>\n"
        f"👤 <b>Kimdan:</b> {fname} ({uname}) | <code>{message.from_user.id}</code>\n"
        f"📂 <b>Turi:</b> {html.escape(category)}\n\n"
        f"💬 {html.escape(text)}"
    )
    for admin_id in config.admin_ids:
        with suppress(Exception):
            await message.bot.send_message(
                admin_id,
                admin_alert,
                reply_markup=admin_ticket_detail_kb(ticket_id, is_open=True),
            )
