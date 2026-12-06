import html
from datetime import datetime, timedelta
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery

from config import Config
from database import Database
from keyboards import (
    reminders_menu_kb,
    reminder_presets_kb,
    reminder_repeat_kb,
    reminder_list_kb,
    cancel_kb,
    main_menu_kb,
)

router = Router()

REPEAT_LABELS = {
    "none": "Bir marta",
    "daily": "🔁 Har kuni",
    "weekly": "📅 Har hafta",
    "monthly": "🗓 Har oy",
}


class ReminderStates(StatesGroup):
    waiting_text = State()
    waiting_time = State()
    waiting_custom_time = State()
    waiting_repeat = State()


@router.message(Command("reminders"))
@router.message(F.text == "⏰ Eslatmalar")
async def reminders_home(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "⏰ <b>Eslatmalar bo'limi</b>\nAniq vaqtda (yoki takroriy) xabar beraman:",
        reply_markup=reminders_menu_kb(),
    )


@router.callback_query(F.data == "rem:add")
async def rem_add_start(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ReminderStates.waiting_text)
    await cb.message.answer(
        "✍️ Nima haqida eslatishim kerak?", reply_markup=cancel_kb()
    )
    await cb.answer()


@router.message(ReminderStates.waiting_text)
async def rem_text_received(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer("Iltimos, eslatma matnini yuboring.")
        return
    await state.update_data(text=message.text.strip())
    await state.set_state(ReminderStates.waiting_time)
    await message.answer(
        "Qachon eslatay? Tezkor tugmalardan birini tanlang:",
        reply_markup=reminder_presets_kb(),
    )


@router.callback_query(ReminderStates.waiting_time, F.data.startswith("rem:preset:"))
async def rem_preset_chosen(
    cb: CallbackQuery, state: FSMContext, config: Config
) -> None:
    preset = cb.data.split(":")[-1]
    now = datetime.now(config.timezone)

    if preset == "custom":
        await state.set_state(ReminderStates.waiting_custom_time)
        await cb.message.answer(
            "🕒 Vaqtni kiriting:\n"
            "• Bugun/ertaga uchun: <code>18:30</code>\n"
            "• Aniq sana bilan: <code>25.12.2026 09:00</code>"
        )
        await cb.answer()
        return

    if preset == "15m":
        target = now + timedelta(minutes=15)
    elif preset == "1h":
        target = now + timedelta(hours=1)
    elif preset == "3h":
        target = now + timedelta(hours=3)
    else:
        tomorrow = (now + timedelta(days=1)).date()
        target = datetime(
            tomorrow.year, tomorrow.month, tomorrow.day, 9, 0, tzinfo=config.timezone
        )

    await state.update_data(remind_at=target.isoformat())
    await state.set_state(ReminderStates.waiting_repeat)
    await cb.message.answer(
        "🔁 Bu eslatma takrorlansinmi?", reply_markup=reminder_repeat_kb()
    )
    await cb.answer()


@router.message(ReminderStates.waiting_custom_time)
async def rem_custom_time_received(
    message: Message, state: FSMContext, config: Config
) -> None:
    raw = (message.text or "").strip()
    now = datetime.now(config.timezone)
    target = None

    for fmt in ("%d.%m.%Y %H:%M", "%H:%M"):
        try:
            parsed = datetime.strptime(raw, fmt)
            if fmt == "%H:%M":
                target = now.replace(
                    hour=parsed.hour, minute=parsed.minute, second=0, microsecond=0
                )
                if target <= now:
                    target += timedelta(days=1)
            else:
                target = parsed.replace(tzinfo=config.timezone)
            break
        except ValueError:
            continue

    if not target:
        await message.answer(
            "❌ Format noto'g'ri. Masalan: <code>18:30</code> yoki <code>25.12.2026 09:00</code>"
        )
        return

    await state.update_data(remind_at=target.isoformat())
    await state.set_state(ReminderStates.waiting_repeat)
    await message.answer(
        "🔁 Bu eslatma takrorlansinmi?", reply_markup=reminder_repeat_kb()
    )


@router.callback_query(ReminderStates.waiting_repeat, F.data.startswith("rem:rep:"))
async def rem_repeat_chosen(
    cb: CallbackQuery, state: FSMContext, db: Database, config: Config
) -> None:
    repeat_type = cb.data.split(":")[-1]
    data = await state.get_data()
    now_iso = datetime.now(config.timezone).isoformat()
    target = datetime.fromisoformat(data["remind_at"])
    await db.add_reminder(
        cb.from_user.id, data["text"], data["remind_at"], now_iso, repeat_type=repeat_type
    )
    await state.clear()
    rep_txt = REPEAT_LABELS.get(repeat_type, "Bir marta")
    await cb.message.answer(
        f"⏰ Eslatma saqlandi!\n"
        f"📌 <b>{html.escape(data['text'])}</b>\n"
        f"🕒 {target.strftime('%d.%m.%Y %H:%M')} ({rep_txt})",
        reply_markup=main_menu_kb(),
    )
    await cb.answer("Saqlandi!")


@router.callback_query(F.data == "rem:list")
async def rem_list(cb: CallbackQuery, db: Database) -> None:
    items = await db.get_pending_reminders(cb.from_user.id)
    if not items:
        await cb.message.edit_text(
            "📭 Kutilayotgan eslatmalar yo'q.", reply_markup=reminders_menu_kb()
        )
    else:
        await cb.message.edit_text(
            "⏰ <b>Kutilayotgan eslatmalar:</b>", reply_markup=reminder_list_kb(items)
        )
    await cb.answer()


@router.callback_query(F.data.startswith("rem:del:"))
async def rem_delete(cb: CallbackQuery, db: Database) -> None:
    rem_id = int(cb.data.split(":")[-1])
    await db.delete_reminder(cb.from_user.id, rem_id)
    items = await db.get_pending_reminders(cb.from_user.id)
    if not items:
        await cb.message.edit_text(
            "📭 Kutilayotgan eslatmalar yo'q.", reply_markup=reminders_menu_kb()
        )
    else:
        await cb.message.edit_reply_markup(reply_markup=reminder_list_kb(items))
    await cb.answer("O'chirildi")


@router.callback_query(F.data == "rem:noop")
async def rem_noop(cb: CallbackQuery) -> None:
    await cb.answer()
