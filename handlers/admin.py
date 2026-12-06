import asyncio
import html
import os
import platform
from contextlib import suppress
from datetime import datetime, timedelta
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, FSInputFile, Message

from config import Config
from database import Database
from keyboards import (
    admin_broadcast_confirm_kb,
    admin_menu_kb,
    admin_ticket_detail_kb,
    admin_tickets_kb,
    admin_user_manage_kb,
    admin_users_kb,
    cancel_kb,
    main_menu_kb,
)

router = Router()
PAGE_SIZE = 10


class AdminStates(StatesGroup):
    waiting_broadcast = State()
    waiting_user_search = State()
    waiting_dm_text = State()
    waiting_ticket_reply = State()


def is_admin(user_id: int, config: Config) -> bool:
    return user_id in config.admin_ids


async def _get_admin_kb(db: Database):
    maint = (await db.get_app_setting("maintenance_mode", "0")) == "1"
    open_t = await db.count_open_tickets()
    return admin_menu_kb(maintenance=maint, open_tickets=open_t)


def _format_user_card(u: dict) -> str:
    uname = f"@{html.escape(u['username'])}" if u.get("username") else "username yo'q"
    fname = html.escape(u.get("full_name") or "Nomsiz")
    status = "🚫 Bloklangan" if u.get("is_banned") else "✅ Faol"
    last_act = (u.get("last_active_at") or u.get("created_at", ""))[:16].replace("T", " ")
    reg = (u.get("created_at", ""))[:16].replace("T", " ")
    return (
        f"👤 <b>{fname}</b> ({uname})\n"
        f"🆔 ID: <code>{u['user_id']}</code>\n"
        f"📌 Holat: <b>{status}</b>\n"
        f"📊 Harakatlar: <b>{u.get('actions_count', 0)}</b> ta\n"
        f"🕒 Oxirgi faollik: {last_act}\n"
        f"📅 Ro'yxatdan o'tgan: {reg}"
    )


@router.message(Command("admin"))
async def cmd_admin(
    message: Message, state: FSMContext, db: Database, config: Config
) -> None:
    if not is_admin(message.from_user.id, config):
        await state.clear()
        await message.answer(
            "❌ Noto'g'ri buyruq. Quyidagi menyudan foydalaning:",
            reply_markup=main_menu_kb(),
        )
        return
    await state.clear()
    await message.answer(
        "🛡 <b>Admin Panel</b>\nKerakli bo'limni tanlang:",
        reply_markup=await _get_admin_kb(db),
    )


@router.callback_query(F.data == "admin:home")
async def admin_home(
    cb: CallbackQuery, state: FSMContext, db: Database, config: Config
) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    await state.clear()
    await cb.message.edit_text(
        "🛡 <b>Admin Panel</b>\nKerakli bo'limni tanlang:",
        reply_markup=await _get_admin_kb(db),
    )
    await cb.answer()


@router.callback_query(F.data == "admin:stats")
async def admin_stats(cb: CallbackQuery, db: Database, config: Config) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return

    now = datetime.now(config.timezone)
    today_str = now.date().isoformat()
    week_ago = (now - timedelta(days=7)).isoformat()
    s = await db.get_admin_stats(today_str, week_ago)

    text = (
        f"📊 <b>Bot Umumiy Statistikasi</b> ({now.strftime('%d.%m.%Y %H:%M')})\n\n"
        f"👥 <b>Foydalanuvchilar:</b>\n"
        f"  • Jami: <b>{s['total_users']}</b> ta\n"
        f"  • Bugun faol: <b>{s['active_today']}</b> ta\n"
        f"  • Oxirgi 7 kunda faol: <b>{s['active_7d']}</b> ta\n"
        f"  • Bugun qo'shilgan: <b>+{s['new_today']}</b> ta\n\n"
        f"📦 <b>Saqlangan ma'lumotlar:</b>\n"
        f"  • Vazifalar: <b>{s['total_tasks']}</b> ta (bajarilgan: {s['done_tasks']})\n"
        f"  • Kutilayotgan eslatmalar: <b>{s['pending_reminders']}</b> ta\n"
        f"  • Qaydlar: <b>{s['total_notes']}</b> ta\n"
        f"  • Moliya yozuvlari: <b>{s['total_transactions']}</b> ta\n"
        f"  • Odatlar: <b>{s['total_habits']}</b> ta\n"
        f"  • AI suhbat so'rovlari: <b>{s['ai_requests']}</b> ta"
    )
    await cb.message.edit_text(text, reply_markup=await _get_admin_kb(db))
    await cb.answer()


@router.callback_query(F.data.startswith("admin:users:"))
async def admin_users(cb: CallbackQuery, db: Database, config: Config) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return

    page = max(0, int(cb.data.split(":")[-1]))
    rows = await db.get_users_page(offset=page * PAGE_SIZE, limit=PAGE_SIZE + 1)
    has_next = len(rows) > PAGE_SIZE
    users = rows[:PAGE_SIZE]

    if not users:
        await cb.message.edit_text(
            "👥 Hozircha foydalanuvchilar yo'q.",
            reply_markup=await _get_admin_kb(db),
        )
        await cb.answer()
        return

    lines = [f"👥 <b>Foydalanuvchilar ro'yxati ({page + 1}-sahifa):</b>\n"]
    for idx, u in enumerate(users, start=page * PAGE_SIZE + 1):
        uname = f"@{html.escape(u['username'])}" if u["username"] else "username yo'q"
        fname = html.escape(u["full_name"] or "Nomsiz")
        ban_mark = " 🚫" if u.get("is_banned") else ""
        last_act = (u.get("last_active_at") or u["created_at"])[:16].replace("T", " ")
        lines.append(
            f"{idx}. <b>{fname}</b>{ban_mark} ({uname}) | <code>{u['user_id']}</code>\n"
            f"   🕒 {last_act} | Harakatlar: {u['actions_count']}"
        )

    await cb.message.edit_text(
        "\n".join(lines), reply_markup=admin_users_kb(page, has_next)
    )
    await cb.answer()


@router.callback_query(F.data == "admin:search")
async def admin_search_start(
    cb: CallbackQuery, state: FSMContext, config: Config
) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    await state.set_state(AdminStates.waiting_user_search)
    await cb.message.answer(
        "🔍 Foydalanuvchining <code>@username</code>, <code>ID</code> raqami yoki ismini yozing:",
        reply_markup=cancel_kb(),
    )
    await cb.answer()


@router.message(AdminStates.waiting_user_search)
async def admin_search_exec(
    message: Message, state: FSMContext, db: Database, config: Config
) -> None:
    if not is_admin(message.from_user.id, config):
        await state.clear()
        return
    q = (message.text or "").strip()
    matches = await db.search_users(q)
    await state.clear()
    if not matches:
        await message.answer(
            f"🔍 '{html.escape(q)}' bo'yicha foydalanuvchi topilmadi.",
            reply_markup=main_menu_kb(),
        )
        return

    await message.answer(f"🔍 Topilgan natijalar ({len(matches)} ta):", reply_markup=main_menu_kb())
    for u in matches[:5]:
        await message.answer(
            _format_user_card(u),
            reply_markup=admin_user_manage_kb(u["user_id"], bool(u.get("is_banned"))),
        )


@router.callback_query(F.data.startswith("admin:ban:"))
async def admin_ban_user(cb: CallbackQuery, db: Database, config: Config) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    target_id = int(cb.data.split(":")[-1])
    if target_id in config.admin_ids:
        await cb.answer("Adminni bloklab bo'lmaydi!", show_alert=True)
        return
    await db.set_user_ban(target_id, True)
    with suppress(Exception):
        await cb.bot.send_message(
            target_id,
            "🚫 <b>Sizning botdan foydalanishingiz admin tomonidan cheklandi.</b>",
        )
    u = await db.get_user(target_id)
    if u:
        await cb.message.edit_text(
            _format_user_card(u),
            reply_markup=admin_user_manage_kb(target_id, True),
        )
    await cb.answer("🚫 Foydalanuvchi bloklandi va xabarnoma yuborildi")


@router.callback_query(F.data.startswith("admin:unban:"))
async def admin_unban_user(cb: CallbackQuery, db: Database, config: Config) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    target_id = int(cb.data.split(":")[-1])
    await db.set_user_ban(target_id, False)
    with suppress(Exception):
        await cb.bot.send_message(
            target_id,
            "✅ <b>Sizga botdan foydalanish ruxsati qayta tiklandi!</b>\n/start ni bosib davom etishingiz mumkin.",
        )
    u = await db.get_user(target_id)
    if u:
        await cb.message.edit_text(
            _format_user_card(u),
            reply_markup=admin_user_manage_kb(target_id, False),
        )
    await cb.answer("✅ Blokdan chiqarildi va xabarnoma yuborildi")


@router.callback_query(F.data.startswith("admin:dm:"))
async def admin_dm_start(
    cb: CallbackQuery, state: FSMContext, config: Config
) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    target_id = int(cb.data.split(":")[-1])
    await state.update_data(dm_target_id=target_id)
    await state.set_state(AdminStates.waiting_dm_text)
    await cb.message.answer(
        f"✉️ <code>{target_id}</code> foydalanuvchisiga yuboriladigan xabarni yozing:",
        reply_markup=cancel_kb(),
    )
    await cb.answer()


@router.message(AdminStates.waiting_dm_text)
async def admin_dm_send(
    message: Message, state: FSMContext, config: Config
) -> None:
    if not is_admin(message.from_user.id, config):
        await state.clear()
        return
    data = await state.get_data()
    target_id = data.get("dm_target_id")
    text = (message.text or "").strip()
    await state.clear()
    if not target_id or not text:
        await message.answer("Bekor qilindi.", reply_markup=main_menu_kb())
        return
    try:
        await message.bot.send_message(
            target_id, f"✉️ <b>Admin xabari:</b>\n\n{html.escape(text)}"
        )
        await message.answer(
            f"✅ Xabar <code>{target_id}</code> ga yetkazildi.",
            reply_markup=main_menu_kb(),
        )
    except Exception as exc:
        await message.answer(
            f"❌ Xabar yuborilmadi: {html.escape(str(exc))}",
            reply_markup=main_menu_kb(),
        )


@router.callback_query(F.data == "admin:dynamics")
async def admin_dynamics(cb: CallbackQuery, db: Database, config: Config) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return

    now = datetime.now(config.timezone).date()
    days = [(now - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    rows = await db.get_daily_dynamics(days)
    max_act = max((r["actions"] for r in rows), default=1) or 1

    lines = ["📈 <b>Oxirgi 7 kunlik dinamika:</b>\n"]
    for r in rows:
        filled = round((r["actions"] / max_act) * 8) if r["actions"] else 0
        bar = "█" * filled + "░" * (8 - filled)
        lines.append(
            f"<code>{r['date'][5:]} | {bar}</code> "
            f"Amal: <b>{r['actions']}</b> | AI: <b>{r['ai_queries']}</b> | Yangi: <b>+{r['new_users']}</b>"
        )

    await cb.message.edit_text("\n".join(lines), reply_markup=await _get_admin_kb(db))
    await cb.answer()


@router.callback_query(F.data == "admin:features")
async def admin_features(cb: CallbackQuery, db: Database, config: Config) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return

    now = datetime.now(config.timezone)
    week_ago = (now - timedelta(days=7)).isoformat()
    all_time = await db.get_top_features()
    last_7d = await db.get_top_features(week_ago)

    if not all_time:
        await cb.message.edit_text(
            "🔥 Hozircha funksiyalar bo'yicha faollik qayd etilmagan.",
            reply_markup=await _get_admin_kb(db),
        )
        await cb.answer()
        return

    total_all = sum(r["cnt"] for r in all_time) or 1
    lines = ["🔥 <b>Eng ko'p ishlatiladigan funksiyalar (Jami):</b>\n"]
    for r in all_time:
        pct = (r["cnt"] / total_all) * 100
        filled = max(1, round(pct / 10))
        bar = "█" * filled + "░" * (10 - filled)
        lines.append(f"• <b>{r['feature']}</b>: {r['cnt']} marta ({pct:.1f}%)\n  <code>{bar}</code>")

    if last_7d:
        lines.append("\n📅 <b>Oxirgi 7 kun top-3:</b>")
        for r in last_7d[:3]:
            lines.append(f"  • {r['feature']}: {r['cnt']} marta")

    await cb.message.edit_text("\n".join(lines), reply_markup=await _get_admin_kb(db))
    await cb.answer()


@router.callback_query(F.data == "admin:system")
async def admin_system(
    cb: CallbackQuery, db: Database, config: Config, started_at: datetime
) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return

    now = datetime.now(config.timezone)
    uptime = now - started_at
    hours, rem = divmod(int(uptime.total_seconds()), 3600)
    minutes, seconds = divmod(rem, 60)

    db_size_kb = (
        os.path.getsize(config.db_path) / 1024 if os.path.exists(config.db_path) else 0.0
    )
    maint = (await db.get_app_setting("maintenance_mode", "0")) == "1"

    text = (
        "🩺 <b>Tizim holati</b>\n\n"
        f"⏱ <b>Uptime:</b> {hours} soat {minutes} daq {seconds} son\n"
        f"💾 <b>Baza hajmi:</b> {db_size_kb:.1f} KB\n"
        f"🛠 <b>Texnik rejim:</b> {'Yoqilgan' if maint else 'O‘chiq'}\n"
        f"🤖 <b>AI model:</b> <code>{html.escape(config.gemini_model)}</code>\n"
        f"🐍 <b>Python:</b> {platform.python_version()}\n"
        f"🌍 <b>Vaqt mintaqasi:</b> {config.timezone}"
    )
    await cb.message.edit_text(text, reply_markup=await _get_admin_kb(db))
    await cb.answer()


@router.callback_query(F.data == "admin:maintenance")
async def admin_toggle_maintenance(
    cb: CallbackQuery, db: Database, config: Config
) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    cur = await db.get_app_setting("maintenance_mode", "0")
    new_val = "0" if cur == "1" else "1"
    await db.set_app_setting("maintenance_mode", new_val)
    await cb.message.edit_reply_markup(reply_markup=await _get_admin_kb(db))
    await cb.answer(
        "🛠 Texnik rejim YOQILDI! Foydalanuvchilarga xabar yuborilmoqda..."
        if new_val == "1"
        else "✅ Texnik rejim O'CHIRILDI! Foydalanuvchilarga xabar yuborilmoqda...",
        show_alert=True,
    )

    notify_text = (
        "🛠 <b>Texnik ishlar boshlandi.</b>\nBotda yangilanish ishlari olib borilmoqda, birozdan so'ng qayta ishga tushadi."
        if new_val == "1"
        else "✅ <b>Texnik ishlar yakunlandi!</b>\nBotdan yana odatdagidek foydalanishingiz mumkin."
    )

    async def notify_users() -> None:
        user_ids = await db.get_all_user_ids()
        for uid in user_ids:
            if uid in config.admin_ids:
                continue
            with suppress(Exception):
                await cb.bot.send_message(uid, notify_text)
            await asyncio.sleep(0.05)

    asyncio.create_task(notify_users())


@router.callback_query(F.data == "admin:cleanup")
async def admin_cleanup(cb: CallbackQuery, db: Database, config: Config) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    cutoff = (datetime.now(config.timezone) - timedelta(days=30)).isoformat()
    res = await db.cleanup_old_logs(cutoff)
    db_size_kb = (
        os.path.getsize(config.db_path) / 1024 if os.path.exists(config.db_path) else 0.0
    )
    await cb.answer("🧹 Baza tozalandi!", show_alert=True)
    await cb.message.edit_text(
        "🧹 <b>Baza tozalash yakunlandi (30 kundan eski yozuvlar):</b>\n\n"
        f"• Faollik loglari o'chirildi: <b>{res['activity_deleted']}</b> ta\n"
        f"• Eski AI suhbatlar o'chirildi: <b>{res['ai_deleted']}</b> ta\n"
        f"• Yangi baza hajmi: <b>{db_size_kb:.1f} KB</b>",
        reply_markup=await _get_admin_kb(db),
    )


@router.callback_query(F.data == "admin:backup")
async def admin_backup(cb: CallbackQuery, config: Config) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return

    if not os.path.exists(config.db_path):
        await cb.answer("Baza fayli topilmadi", show_alert=True)
        return

    await cb.answer("💾 Baza yuborilmoqda...")
    now_str = datetime.now(config.timezone).strftime("%Y-%m-%d_%H-%M")
    await cb.message.answer_document(
        document=FSInputFile(config.db_path, filename=f"assistant_backup_{now_str}.db"),
        caption="💾 SQLite ma'lumotlar bazasi zaxira nusxasi",
    )


@router.callback_query(F.data == "admin:broadcast")
async def admin_broadcast_start(
    cb: CallbackQuery, state: FSMContext, config: Config
) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    await state.set_state(AdminStates.waiting_broadcast)
    await cb.message.answer(
        "📢 Barcha foydalanuvchilarga yuboriladigan xabar matnini yozing:",
        reply_markup=cancel_kb(),
    )
    await cb.answer()


@router.message(AdminStates.waiting_broadcast)
async def admin_broadcast_preview(
    message: Message, state: FSMContext, db: Database, config: Config
) -> None:
    if not is_admin(message.from_user.id, config):
        await state.clear()
        return
    text = (message.text or "").strip()
    if not text:
        await message.answer("Iltimos, xabar matnini yuboring.")
        return

    total = len(await db.get_all_user_ids())
    await state.update_data(broadcast_text=text)
    await message.answer(
        f"📢 <b>Xabar ko'rinishi ({total} ta foydalanuvchiga yuboriladi):</b>\n\n{html.escape(text)}",
        reply_markup=admin_broadcast_confirm_kb(),
    )


@router.callback_query(F.data == "admin:broadcast:send")
async def admin_broadcast_send(
    cb: CallbackQuery, state: FSMContext, db: Database, config: Config
) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return

    data = await state.get_data()
    text = data.get("broadcast_text", "")
    await state.clear()
    if not text:
        await cb.answer("Xabar topilmadi", show_alert=True)
        return

    user_ids = await db.get_all_user_ids()
    await cb.message.edit_text(f"⏳ {len(user_ids)} ta foydalanuvchiga yuborilmoqda...")
    await cb.answer()

    sent, failed = 0, 0
    for uid in user_ids:
        try:
            await cb.bot.send_message(uid, f"📢 <b>Admin xabari:</b>\n\n{html.escape(text)}")
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)

    with suppress(Exception):
        await cb.message.answer(
            f"✅ Xabar tarqatish tugadi!\n• Yetkazildi: <b>{sent}</b>\n• Yetkazilmadi (bloklagan): <b>{failed}</b>",
            reply_markup=main_menu_kb(),
        )

@router.callback_query(F.data.startswith("admin:tickets:"))
async def admin_tickets_list(cb: CallbackQuery, db: Database, config: Config) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    status = cb.data.split(":")[-1]
    items = await db.get_tickets(status=status)
    title = "📩 <b>Ochiq murojaatlar:</b>" if status == "open" else "🗂 <b>Yopilgan murojaatlar:</b>"
    if not items:
        await cb.message.edit_text(
            f"{title}\n\nHozircha bu bo'lim bo'sh.",
            reply_markup=admin_tickets_kb([], status),
        )
    else:
        await cb.message.edit_text(
            f"{title}\nKo'rish uchun murojaatni tanlang:",
            reply_markup=admin_tickets_kb(items, status),
        )
    await cb.answer()


@router.callback_query(F.data.startswith("admin:ticket:view:"))
async def admin_ticket_view(cb: CallbackQuery, db: Database, config: Config) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    ticket_id = int(cb.data.split(":")[-1])
    t = await db.get_ticket(ticket_id)
    if not t:
        await cb.answer("Murojaat topilmadi", show_alert=True)
        return
    uname = f"@{html.escape(t['username'])}" if t.get("username") else "username yo'q"
    fname = html.escape(t.get("full_name") or "Nomsiz")
    is_open = t["status"] == "open"
    st_lbl = "🟢 Ochiq" if is_open else "🔒 Yopilgan"
    text = (
        f"📩 <b>Murojaat #{t['id']}</b> ({st_lbl})\n"
        f"👤 <b>Kimdan:</b> {fname} ({uname}) | <code>{t['user_id']}</code>\n"
        f"📂 <b>Turi:</b> {html.escape(t['category'])}\n"
        f"🕒 {t['created_at'][:16].replace('T', ' ')}\n\n"
        f"💬 <b>Xabar:</b>\n{html.escape(t['message'])}"
    )
    if t.get("admin_reply"):
        text += f"\n\n✉️ <b>Admin javobi:</b>\n{html.escape(t['admin_reply'])}"
    await cb.message.edit_text(
        text, reply_markup=admin_ticket_detail_kb(ticket_id, is_open)
    )
    await cb.answer()


@router.callback_query(F.data.startswith("admin:ticket:reply:"))
async def admin_ticket_reply_start(
    cb: CallbackQuery, state: FSMContext, config: Config
) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    ticket_id = int(cb.data.split(":")[-1])
    await state.update_data(reply_ticket_id=ticket_id)
    await state.set_state(AdminStates.waiting_ticket_reply)
    await cb.message.answer(
        f"✉️ <b>Murojaat #{ticket_id}</b> uchun javob matnini yozing:",
        reply_markup=cancel_kb(),
    )
    await cb.answer()


@router.message(AdminStates.waiting_ticket_reply)
async def admin_ticket_reply_send(
    message: Message, state: FSMContext, db: Database, config: Config
) -> None:
    if not is_admin(message.from_user.id, config):
        await state.clear()
        return
    data = await state.get_data()
    ticket_id = data.get("reply_ticket_id")
    reply_text = (message.text or "").strip()
    await state.clear()
    if not ticket_id or not reply_text:
        await message.answer("Bekor qilindi.", reply_markup=main_menu_kb())
        return

    t = await db.get_ticket(ticket_id)
    if not t:
        await message.answer("Murojaat topilmadi.", reply_markup=main_menu_kb())
        return

    await db.reply_ticket(ticket_id, reply_text)
    try:
        await message.bot.send_message(
            t["user_id"],
            f"📩 <b>Murojaatingizga (#{ticket_id}) admin javob berdi:</b>\n\n{html.escape(reply_text)}",
        )
        await message.answer(
            f"✅ Javob #{ticket_id} murojaat egasiga yuborildi va murojaat yopildi.",
            reply_markup=main_menu_kb(),
        )
    except Exception as exc:
        await message.answer(
            f"⚠️ Javob bazaga saqlandi, lekin foydalanuvchiga yuborilmadi: {html.escape(str(exc))}",
            reply_markup=main_menu_kb(),
        )


@router.callback_query(F.data.startswith("admin:ticket:close:"))
async def admin_ticket_close(
    cb: CallbackQuery, db: Database, config: Config
) -> None:
    if not is_admin(cb.from_user.id, config):
        await cb.answer("⛔ Ruxsat yo'q", show_alert=True)
        return
    ticket_id = int(cb.data.split(":")[-1])
    await db.close_ticket(ticket_id)
    items = await db.get_tickets(status="open")
    await cb.message.edit_text(
        "📩 <b>Ochiq murojaatlar:</b>",
        reply_markup=admin_tickets_kb(items, "open"),
    )
    await cb.answer("✅ Murojaat yopildi")
