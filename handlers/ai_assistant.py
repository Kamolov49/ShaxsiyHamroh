import asyncio
import io
import logging
from contextlib import suppress
from aiogram import Router, F
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery

from ai_service import AIService
from database import Database
from keyboards import ai_menu_kb, cancel_kb, main_menu_kb

logger = logging.getLogger(__name__)
router = Router()

MENU_TEXTS = {
    "✅ Vazifalar",
    "⏰ Eslatmalar",
    "📝 Qaydlar",
    "💰 Moliya",
    "🔥 Odatlar & Fokus",
    "📊 Kunlik xulosa",
    "🤖 AI Yordamchi",
    "⚙️ Sozlamalar",
    "📩 Adminga murojaat",
    "❌ Bekor qilish",
}

ANALYSIS_PROMPTS = {
    "finance": (
        "Mening bugungi va shu oydagi daromad hamda xarajatlarimni chuqur tahlil qil. "
        "Qaysi kategoriyalarga ko'proq pul ketayotganini ko'rsat, tejash va byudjetni "
        "optimallashtirish bo'yicha 3 ta aniq amaliy tavsiya ber."
    ),
    "plan": (
        "Mening faol vazifalarim, kutilayotgan eslatmalarim va bugungi odatlarimga qarab, "
        "bugungi kun uchun eng samarali va tartibli harakat rejasini tuzib ber. "
        "Muhimlik darajasiga ko'ra nimadan boshlashim kerakligini ayt."
    ),
    "habits": (
        "Mening kundalik odatlarim va ularning bajarilish seriyasini (streak) tahlil qil. "
        "Qaysi odatlarda yaxshi ketyapman, qaysilariga e'tibor berishim kerak va "
        "barqarorlikni saqlash uchun nima qilishim kerak?"
    ),
}


class AIStates(StatesGroup):
    chatting = State()


async def send_safe_ai_reply(target: Message, text: str, reply_markup=None) -> None:
    chunks = [text[i : i + 4000] for i in range(0, len(text), 4000)] or [text]
    for idx, chunk in enumerate(chunks):
        rm = reply_markup if idx == len(chunks) - 1 else None
        try:
            await target.answer(chunk, reply_markup=rm)
        except TelegramBadRequest:
            await target.answer(chunk, parse_mode=None, reply_markup=rm)


async def run_with_thinking_status(
    target: Message,
    coro,
    status_text: str = "🤖 <i>AI javob tayyorlamoqda...</i>",
):
    """Foydalanuvchiga kutish xabarini va doimiy 'typing...' holatini ko'rsatadi."""
    status_msg = await target.answer(status_text)

    async def keep_typing() -> None:
        while True:
            with suppress(Exception):
                await target.bot.send_chat_action(target.chat.id, ChatAction.TYPING)
            await asyncio.sleep(4)

    typing_task = asyncio.create_task(keep_typing())
    try:
        return await coro
    finally:
        typing_task.cancel()
        with suppress(asyncio.CancelledError):
            await typing_task
        with suppress(Exception):
            await status_msg.delete()


@router.message(F.text == "🤖 AI Yordamchi")
async def ai_home(message: Message, state: FSMContext, ai: AIService) -> None:
    await state.clear()
    status = "✅ Faol" if ai.is_configured else "⚠️ API kalit kiritilmagan"
    await message.answer(
        f"🤖 <b>Aqlli AI Yordamchi</b> ({status})\n\n"
        "Men bilan matn yoki <b>🎙 ovozli xabar</b> orqali muloqot qilishingiz mumkin!\n"
        "Shuningdek, <i>«Ertaga 10:00 da uchrashuvni eslat»</i> yoki "
        "<i>«Tushlikka 45 ming sarfladim»</i> desangiz, o'zim bazaga saqlab qo'yaman:",
        reply_markup=ai_menu_kb(),
    )


@router.message(Command("ai"))
async def cmd_ai(message: Message, state: FSMContext, ai: AIService) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await ai_home(message, state, ai)
        return

    try:
        reply = await run_with_thinking_status(
            message,
            ai.ask(message.from_user.id, prompt=parts[1].strip()),
        )
    except Exception as exc:
        logger.exception("AI xatoligi: %s", exc)
        reply = "❌ AI javob berishda xatolik yuz berdi. API kalit yoki internetni tekshiring."
    await send_safe_ai_reply(message, reply, reply_markup=main_menu_kb())


@router.callback_query(F.data == "ai:chat")
async def ai_chat_start(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AIStates.chatting)
    await cb.message.answer(
        "💬 <b>AI bilan suhbat rejimi yoqildi.</b>\n"
        "Matn yozing yoki <b>🎙 ovozli xabar</b> yuboring!\n"
        "• Savol berish: <i>«Bugun nimalar qilishim kerak?»</i>\n"
        "• Avto-saqlash: <i>«Non uchun 10 000 so'm yoz»</i>\n\n"
        "Chiqish uchun <b>❌ Bekor qilish</b> tugmasini bosing.",
        reply_markup=cancel_kb(),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("ai:analyze:"))
async def ai_analyze(cb: CallbackQuery, ai: AIService) -> None:
    kind = cb.data.split(":")[-1]
    prompt = ANALYSIS_PROMPTS.get(kind)
    if not prompt:
        await cb.answer("Noma'lum tahlil turi")
        return

    await cb.answer("⏳ Tahlil boshlandi...")
    try:
        reply = await run_with_thinking_status(
            cb.message,
            ai.ask(cb.from_user.id, prompt=prompt, use_history=False, enable_tools=False),
            status_text="📊 <i>AI ma'lumotlaringizni tahlil qilmoqda...</i>",
        )
    except Exception as exc:
        logger.exception("AI tahlil xatoligi: %s", exc)
        reply = "❌ AI tahlilida xatolik yuz berdi. Keyinroq qayta urinib ko'ring."
    await send_safe_ai_reply(cb.message, reply, reply_markup=ai_menu_kb())


@router.callback_query(F.data == "ai:clear")
async def ai_clear_history(cb: CallbackQuery, db: Database) -> None:
    await db.clear_ai_history(cb.from_user.id)
    await cb.answer("🧹 Suhbat tarixi tozalandi!", show_alert=True)


@router.message(AIStates.chatting, F.text, ~F.text.in_(MENU_TEXTS))
async def ai_chat_text(message: Message, ai: AIService) -> None:
    try:
        reply = await run_with_thinking_status(
            message,
            ai.ask(message.from_user.id, prompt=message.text.strip(), use_history=True),
        )
    except Exception as exc:
        logger.exception("AI suhbat xatoligi: %s", exc)
        reply = "❌ AI bilan bog'lanishda xatolik yuz berdi. API kalitni tekshiring."
    await send_safe_ai_reply(message, reply, reply_markup=cancel_kb())


@router.message(StateFilter(None, AIStates.chatting), F.voice)
async def ai_voice_handler(message: Message, state: FSMContext, ai: AIService) -> None:
    """Istalgan paytda yoki AI suhbatida yuborilgan ovozli xabarni tinglaydi va bajaradi."""
    async def process_voice() -> str:
        buf = io.BytesIO()
        await message.bot.download(message.voice, destination=buf)
        audio_bytes = buf.getvalue()
        mime = message.voice.mime_type or "audio/ogg"
        return await ai.ask(
            message.from_user.id,
            audio_bytes=audio_bytes,
            audio_mime=mime,
            use_history=True,
            enable_tools=True,
        )

    try:
        reply = await run_with_thinking_status(
            message,
            process_voice(),
            status_text="🎙 <i>Ovozli xabar tinglanmoqda, biroz kuting...</i>",
        )
    except Exception as exc:
        logger.exception("Ovozli xabar xatoligi: %s", exc)
        reply = "❌ Ovozli xabarni qayta ishlashda xatolik yuz berdi."

    current_state = await state.get_state()
    rm = cancel_kb() if current_state == AIStates.chatting else main_menu_kb()
    await send_safe_ai_reply(message, reply, reply_markup=rm)
