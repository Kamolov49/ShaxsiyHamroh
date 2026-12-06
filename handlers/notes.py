import html
from datetime import datetime
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery

from config import Config
from database import Database
from keyboards import notes_menu_kb, notes_list_kb, cancel_kb, main_menu_kb

router = Router()


class NoteStates(StatesGroup):
    waiting_title = State()
    waiting_content = State()
    waiting_tag = State()
    waiting_search = State()


@router.message(Command("notes"))
@router.message(F.text == "📝 Qaydlar")
async def notes_home(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "📝 <b>Qaydlar va G'oyalar</b>\nMuhim fikrlarni shu yerda saqlang:",
        reply_markup=notes_menu_kb(),
    )


@router.callback_query(F.data == "note:add")
async def note_add_start(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(NoteStates.waiting_title)
    await cb.message.answer("📌 Qayd sarlavhasini yozing:", reply_markup=cancel_kb())
    await cb.answer()


@router.message(NoteStates.waiting_title)
async def note_title(message: Message, state: FSMContext) -> None:
    await state.update_data(title=(message.text or "Nomsiz").strip())
    await state.set_state(NoteStates.waiting_content)
    await message.answer("✍️ Qayd matnini yuboring:")


@router.message(NoteStates.waiting_content)
async def note_content(message: Message, state: FSMContext) -> None:
    await state.update_data(content=(message.text or "").strip())
    await state.set_state(NoteStates.waiting_tag)
    await message.answer("🏷 Teg yozing (masalan: <code>ish</code>, <code>goya</code>, <code>kitob</code>):")


@router.message(NoteStates.waiting_tag)
async def note_tag(
    message: Message, state: FSMContext, db: Database, config: Config
) -> None:
    tag = (message.text or "umumiy").strip().lstrip("#") or "umumiy"
    data = await state.get_data()
    now_iso = datetime.now(config.timezone).isoformat()
    await db.add_note(
        message.from_user.id, data["title"], data["content"], tag, now_iso
    )
    await state.clear()
    await message.answer(
        f"✅ Qayd saqlandi: <b>{html.escape(data['title'])}</b> (#{html.escape(tag)})",
        reply_markup=main_menu_kb(),
    )


@router.callback_query(F.data == "note:list")
async def note_list(cb: CallbackQuery, db: Database) -> None:
    notes = await db.get_notes(cb.from_user.id)
    if not notes:
        await cb.message.edit_text("📭 Hozircha qaydlar yo'q.", reply_markup=notes_menu_kb())
    else:
        await cb.message.edit_text("📚 <b>Oxirgi qaydlar:</b>", reply_markup=notes_list_kb(notes))
    await cb.answer()


@router.callback_query(F.data == "note:search")
async def note_search_start(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(NoteStates.waiting_search)
    await cb.message.answer("🔍 Qidirilayotgan so'z yoki tegni yozing:", reply_markup=cancel_kb())
    await cb.answer()


@router.message(NoteStates.waiting_search)
async def note_search_exec(message: Message, state: FSMContext, db: Database) -> None:
    q = (message.text or "").strip()
    notes = await db.get_notes(message.from_user.id, q)
    await state.clear()
    if not notes:
        await message.answer(
            f"🔍 '{html.escape(q)}' bo'yicha hech narsa topilmadi.",
            reply_markup=main_menu_kb(),
        )
    else:
        await message.answer(
            f"🔍 <b>'{html.escape(q)}' bo'yicha natijalar:</b>",
            reply_markup=notes_list_kb(notes),
        )
        await message.answer("Asosiy menyu:", reply_markup=main_menu_kb())


@router.callback_query(F.data.startswith("note:view:"))
async def note_view(cb: CallbackQuery, db: Database) -> None:
    note_id = int(cb.data.split(":")[-1])
    note = await db.get_note(cb.from_user.id, note_id)
    if not note:
        await cb.answer("Qayd topilmadi", show_alert=True)
        return
    await cb.message.answer(
        f"📝 <b>{html.escape(note['title'])}</b> (#{html.escape(note['tag'])})\n"
        f"🕒 {note['created_at'][:16].replace('T', ' ')}\n\n"
        f"{html.escape(note['content'])}"
    )
    await cb.answer()


@router.callback_query(F.data.startswith("note:del:"))
async def note_delete(cb: CallbackQuery, db: Database) -> None:
    note_id = int(cb.data.split(":")[-1])
    await db.delete_note(cb.from_user.id, note_id)
    notes = await db.get_notes(cb.from_user.id)
    if not notes:
        await cb.message.edit_text("📭 Hozircha qaydlar yo'q.", reply_markup=notes_menu_kb())
    else:
        await cb.message.edit_reply_markup(reply_markup=notes_list_kb(notes))
    await cb.answer("O'chirildi")
