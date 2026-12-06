import html
from datetime import datetime
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, User

from config import Config
from database import Database
from keyboards import main_menu_kb

router = Router()


def format_greeting_name(user: User) -> str:
    if user.username:
        return f"@{html.escape(user.username)}"
    return html.escape(user.full_name or "do'stim")


async def build_daily_summary(db: Database, config: Config, user_id: int) -> str:
    now = datetime.now(config.timezone)
    today_str = now.date().isoformat()
    start_day = f"{today_str}T00:00:00"
    end_day = f"{today_str}T23:59:59"

    tasks = await db.get_tasks(user_id, include_done=False)
    reminders = await db.get_pending_reminders(user_id)
    fin = await db.get_finance_summary(user_id, start_day, end_day)
    habits = await db.get_habits_with_status(user_id, today_str)

    done_habits = sum(1 for h in habits if h["done_today"])
    lines = [
        f"📊 <b>Kunlik xulosa ({now.strftime('%d.%m.%Y')})</b>\n",
        f"✅ <b>Faol vazifalar:</b> {len(tasks)} ta",
    ]
    for t in tasks[:3]:
        lines.append(f"   • {html.escape(t['title'])}")

    lines.append(f"\n⏰ <b>Kutilayotgan eslatmalar:</b> {len(reminders)} ta")
    for r in reminders[:3]:
        lines.append(f"   • {r['remind_at'][11:16]} — {html.escape(r['text'])}")

    lines.append(
        f"\n💰 <b>Bugungi moliya:</b>\n"
        f"   • Daromad: +{fin['income']:,.0f} so'm\n"
        f"   • Xarajat: -{fin['expense']:,.0f} so'm"
    )
    if habits:
        lines.append(f"\n🔥 <b>Odatlar:</b> {done_habits}/{len(habits)} bajarildi")

    return "\n".join(lines)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    name = format_greeting_name(message.from_user)
    await message.answer(
        f"👋 Assalomu alaykum, <b>{name}</b>! Men sizning <b>Shaxsiy Yordamchi</b> botingizman.\n\n"
        "Quyidagi bo'limlardan foydalanishingiz mumkin:\n"
        "✅ <b>Vazifalar</b> — kunlik ishlar va muhimlik darajasi\n"
        "⏰ <b>Eslatmalar</b> — aniq vaqtda xabar berish\n"
        "📝 <b>Qaydlar</b> — g'oyalar, teglar va qidiruv\n"
        "💰 <b>Moliya</b> — kirim-chiqim va oylik hisobot\n"
        "🔥 <b>Odatlar & Fokus</b> — kundalik odatlar va Pomodoro taymeri\n"
        "📊 <b>Kunlik xulosa</b> — barchasi bir joyda\n"
        "🤖 <b>AI Yordamchi</b> — Google Gemini asosida aqlli tahlil va suhbat",
        reply_markup=main_menu_kb(),
    )


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "📋 <b>Asosiy menyu</b>\nKerakli bo'limni tanlang:",
        reply_markup=main_menu_kb(),
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "ℹ️ <b>Mavjud buyruqlar:</b>\n"
        "/menu — Asosiy menyu\n"
        "/tasks — Vazifalar bo'limi\n"
        "/reminders — Eslatmalar bo'limi\n"
        "/notes — Qaydlar bo'limi\n"
        "/finance — Moliya bo'limi\n"
        "/habits — Odatlar va Fokus\n"
        "/summary — Bugungi kunlik xulosa\n"
        "/ai — AI Yordamchi (yoki /ai &lt;savol&gt;)\n"
        "/cancel — Joriy amalni bekor qilish\n"
        "/start — Botni qayta boshlash",
        reply_markup=main_menu_kb(),
    )


@router.message(Command("cancel"))
@router.message(F.text == "❌ Bekor qilish")
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Amal bekor qilindi.", reply_markup=main_menu_kb())


@router.message(Command("summary"))
@router.message(F.text == "📊 Kunlik xulosa")
async def cmd_summary(message: Message, db: Database, config: Config) -> None:
    text = await build_daily_summary(db, config, message.from_user.id)
    await message.answer(text)
