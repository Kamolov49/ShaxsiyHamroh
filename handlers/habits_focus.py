import asyncio
import html
from datetime import datetime
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery

from config import Config
from database import Database
from keyboards import habits_menu_kb, cancel_kb, main_menu_kb

router = Router()


class HabitStates(StatesGroup):
    waiting_name = State()


@router.message(Command("habits"))
@router.message(F.text == "🔥 Odatlar & Fokus")
async def habits_home(message: Message, state: FSMContext, db: Database, config: Config) -> None:
    await state.clear()
    today = datetime.now(config.timezone).date().isoformat()
    habits = await db.get_habits_with_status(message.from_user.id, today)
    await message.answer(
        "🔥 <b>Kundalik odatlar & Pomodoro fokus</b>\n"
        "Odatni belgilash uchun ustiga bosing yoki fokus taymerini ishga tushiring:",
        reply_markup=habits_menu_kb(habits),
    )


@router.callback_query(F.data == "hab:add")
async def habit_add_start(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(HabitStates.waiting_name)
    await cb.message.answer(
        "✍️ Yangi odat nomini yozing (masalan: <i>30 daqiqa kitob o'qish</i>):",
        reply_markup=cancel_kb(),
    )
    await cb.answer()


@router.message(HabitStates.waiting_name)
async def habit_name_received(
    message: Message, state: FSMContext, db: Database, config: Config
) -> None:
    name = (message.text or "").strip()
    if not name:
        await message.answer("Iltimos, odat nomini yozing.")
        return
    now = datetime.now(config.timezone)
    await db.add_habit(message.from_user.id, name, now.isoformat())
    await state.clear()
    habits = await db.get_habits_with_status(
        message.from_user.id, now.date().isoformat()
    )
    await message.answer(
        f"✅ Odat qo'shildi: <b>{html.escape(name)}</b>",
        reply_markup=main_menu_kb(),
    )
    await message.answer("Yangilangan ro'yxat:", reply_markup=habits_menu_kb(habits))


@router.callback_query(F.data.startswith("hab:toggle:"))
async def habit_toggle(cb: CallbackQuery, db: Database, config: Config) -> None:
    habit_id = int(cb.data.split(":")[-1])
    today = datetime.now(config.timezone).date().isoformat()
    done = await db.toggle_habit_today(cb.from_user.id, habit_id, today)
    habits = await db.get_habits_with_status(cb.from_user.id, today)
    await cb.message.edit_reply_markup(reply_markup=habits_menu_kb(habits))
    await cb.answer("✅ Bajarildi!" if done else "Bekor qilindi")


@router.callback_query(F.data.startswith("hab:del:"))
async def habit_delete(cb: CallbackQuery, db: Database, config: Config) -> None:
    habit_id = int(cb.data.split(":")[-1])
    await db.delete_habit(cb.from_user.id, habit_id)
    today = datetime.now(config.timezone).date().isoformat()
    habits = await db.get_habits_with_status(cb.from_user.id, today)
    await cb.message.edit_reply_markup(reply_markup=habits_menu_kb(habits))
    await cb.answer("O'chirildi")


@router.callback_query(F.data.startswith("focus:"))
async def focus_timer(cb: CallbackQuery) -> None:
    minutes = int(cb.data.split(":")[-1])
    await cb.answer(f"🍅 {minutes} daqiqalik fokus boshlandi!")
    await cb.message.answer(
        f"🍅 <b>Fokus sessiyasi boshlandi ({minutes} daqiqa)</b>\n"
        "Chalg'imasdan ishlang — vaqt tugagach xabar beraman!"
    )

    async def notify_later() -> None:
        await asyncio.sleep(minutes * 60)
        await cb.bot.send_message(
            cb.from_user.id,
            f"🔔 <b>{minutes} daqiqalik fokus tugadi!</b>\n5-10 daqiqa tanaffus qiling ☕",
        )

    asyncio.create_task(notify_later())
