from datetime import datetime
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery

from config import Config
from database import Database
from handlers.settings import check_budget_warning
from keyboards import finance_menu_kb, finance_categories_kb, cancel_kb, main_menu_kb

router = Router()


class FinanceStates(StatesGroup):
    waiting_category = State()
    waiting_amount = State()
    waiting_note = State()


@router.message(Command("finance"))
@router.message(F.text == "💰 Moliya")
async def finance_home(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "💰 <b>Shaxsiy moliya nazorati</b>\nKirim va xarajatlarni kuzatib boring:",
        reply_markup=finance_menu_kb(),
    )


@router.callback_query(F.data.startswith("fin:add:"))
async def fin_add_start(cb: CallbackQuery, state: FSMContext) -> None:
    tx_type = cb.data.split(":")[-1]
    await state.update_data(tx_type=tx_type)
    await state.set_state(FinanceStates.waiting_category)
    label = "Xarajat" if tx_type == "expense" else "Daromad"
    await cb.message.answer(
        f"📂 {label} kategoriyasini tanlang:",
        reply_markup=finance_categories_kb(tx_type),
    )
    await cb.answer()


@router.callback_query(FinanceStates.waiting_category, F.data.startswith("fin:cat:"))
async def fin_cat_chosen(cb: CallbackQuery, state: FSMContext) -> None:
    cat = cb.data.split(":")[-1]
    await state.update_data(category=cat)
    await state.set_state(FinanceStates.waiting_amount)
    await cb.message.answer(
        f"💵 <b>{cat}</b> uchun summani kiriting (faqat raqam, masalan: <code>45000</code>):",
        reply_markup=cancel_kb(),
    )
    await cb.answer()


@router.message(FinanceStates.waiting_amount)
async def fin_amount_received(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").replace(" ", "").replace(",", "")
    try:
        amount = float(raw)
        if amount <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Iltimos, musbat raqam kiriting (masalan: 50000).")
        return
    await state.update_data(amount=amount)
    await state.set_state(FinanceStates.waiting_note)
    await message.answer("📝 Qisqa izoh yozing (yoki <code>-</code> yuboring):")


@router.message(FinanceStates.waiting_note)
async def fin_note_received(
    message: Message, state: FSMContext, db: Database, config: Config
) -> None:
    note = "" if (message.text or "").strip() == "-" else (message.text or "").strip()
    data = await state.get_data()
    now_iso = datetime.now(config.timezone).isoformat()
    await db.add_transaction(
        message.from_user.id,
        data["tx_type"],
        data["amount"],
        data["category"],
        note,
        now_iso,
    )
    await state.clear()
    warn = ""
    if data["tx_type"] == "expense":
        warn = await check_budget_warning(db, message.from_user.id, config)
    sign = "➖" if data["tx_type"] == "expense" else "➕"
    await message.answer(
        f"{sign} Saqlandi: <b>{data['amount']:,.0f} so'm</b> ({data['category']}){warn}",
        reply_markup=main_menu_kb(),
    )


@router.callback_query(F.data.startswith("fin:report:"))
async def fin_report(cb: CallbackQuery, db: Database, config: Config) -> None:
    period = cb.data.split(":")[-1]
    now = datetime.now(config.timezone)
    if period == "today":
        start = f"{now.date().isoformat()}T00:00:00"
        title = f"📅 Bugungi hisobot ({now.strftime('%d.%m.%Y')})"
    else:
        start = f"{now.year:04d}-{now.month:02d}-01T00:00:00"
        title = f"🗓 Oylik hisobot ({now.strftime('%m.%Y')})"
    end = now.isoformat()

    summary = await db.get_finance_summary(cb.from_user.id, start, end)
    bal = summary["income"] - summary["expense"]
    lines = [
        f"<b>{title}</b>\n",
        f"➕ Daromad: <b>{summary['income']:,.0f} so'm</b>",
        f"➖ Xarajat: <b>{summary['expense']:,.0f} so'm</b>",
        f"💼 Qoldiq: <b>{bal:,.0f} so'm</b>",
    ]
    if summary["categories"]:
        lines.append("\n📂 <b>Xarajatlar kesimi:</b>")
        for c in summary["categories"]:
            lines.append(f"  • {c['category']}: {c['total']:,.0f} so'm")

    await cb.message.edit_text("\n".join(lines), reply_markup=finance_menu_kb())
    await cb.answer()
