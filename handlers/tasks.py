import html
from datetime import datetime
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery

from config import Config
from database import Database
from keyboards import (
    tasks_menu_kb,
    task_priority_kb,
    task_list_kb,
    cancel_kb,
    main_menu_kb,
)

router = Router()


class TaskStates(StatesGroup):
    waiting_title = State()
    waiting_priority = State()


@router.message(Command("tasks"))
@router.message(F.text == "✅ Vazifalar")
async def tasks_home(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "✅ <b>Vazifalar bo'limi</b>\nKerakli amalni tanlang:",
        reply_markup=tasks_menu_kb(),
    )


@router.callback_query(F.data == "task:add")
async def task_add_start(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(TaskStates.waiting_title)
    await cb.message.answer(
        "✍️ Yangi vazifa matnini yozing:", reply_markup=cancel_kb()
    )
    await cb.answer()


@router.message(TaskStates.waiting_title)
async def task_title_received(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer("Iltimos, vazifa nomini matn ko'rinishida yuboring.")
        return
    await state.update_data(title=message.text.strip())
    await state.set_state(TaskStates.waiting_priority)
    await message.answer(
        "Vazifa muhimlik darajasini tanlang:", reply_markup=task_priority_kb()
    )


@router.callback_query(TaskStates.waiting_priority, F.data.startswith("task:prio:"))
async def task_priority_chosen(
    cb: CallbackQuery, state: FSMContext, db: Database, config: Config
) -> None:
    prio = cb.data.split(":")[-1]
    data = await state.get_data()
    now_iso = datetime.now(config.timezone).isoformat()
    await db.add_task(cb.from_user.id, data["title"], prio, now_iso)
    await state.clear()
    await cb.message.answer(
        f"✅ Vazifa qo'shildi: <b>{html.escape(data['title'])}</b>",
        reply_markup=main_menu_kb(),
    )
    await cb.answer("Saqlandi!")


@router.callback_query(F.data.startswith("task:list:"))
async def task_list(cb: CallbackQuery, db: Database) -> None:
    mode = cb.data.split(":")[-1]
    tasks = await db.get_tasks(cb.from_user.id, include_done=(mode == "all"))
    if not tasks:
        await cb.message.edit_text(
            "📭 Hozircha vazifalar yo'q.", reply_markup=tasks_menu_kb()
        )
    else:
        title = "📋 <b>Faol vazifalar:</b>" if mode == "active" else "🗂 <b>Barcha vazifalar:</b>"
        await cb.message.edit_text(
            f"{title}\nBelgilash uchun ustiga bosing:",
            reply_markup=task_list_kb(tasks),
        )
    await cb.answer()


@router.callback_query(F.data.startswith("task:toggle:"))
async def task_toggle(cb: CallbackQuery, db: Database) -> None:
    task_id = int(cb.data.split(":")[-1])
    await db.toggle_task(cb.from_user.id, task_id)
    tasks = await db.get_tasks(cb.from_user.id, include_done=True)
    await cb.message.edit_reply_markup(reply_markup=task_list_kb(tasks))
    await cb.answer("Holat yangilandi")


@router.callback_query(F.data.startswith("task:del:"))
async def task_delete(cb: CallbackQuery, db: Database) -> None:
    task_id = int(cb.data.split(":")[-1])
    await db.delete_task(cb.from_user.id, task_id)
    tasks = await db.get_tasks(cb.from_user.id, include_done=True)
    if not tasks:
        await cb.message.edit_text(
            "📭 Hozircha vazifalar yo'q.", reply_markup=tasks_menu_kb()
        )
    else:
        await cb.message.edit_reply_markup(reply_markup=task_list_kb(tasks))
    await cb.answer("O'chirildi")
