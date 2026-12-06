from typing import List, Dict, Any
from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)


def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Vazifalar"), KeyboardButton(text="⏰ Eslatmalar")],
            [KeyboardButton(text="📝 Qaydlar"), KeyboardButton(text="💰 Moliya")],
            [KeyboardButton(text="🔥 Odatlar & Fokus"), KeyboardButton(text="📊 Kunlik xulosa")],
            [KeyboardButton(text="🤖 AI Yordamchi"), KeyboardButton(text="⚙️ Sozlamalar")],
            [KeyboardButton(text="📩 Adminga murojaat")],
        ],
        resize_keyboard=True,
    )


def cancel_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Bekor qilish")]],
        resize_keyboard=True,
    )


def tasks_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Yangi vazifa", callback_data="task:add")],
            [
                InlineKeyboardButton(text="📋 Faol vazifalar", callback_data="task:list:active"),
                InlineKeyboardButton(text="🗂 Barchasi", callback_data="task:list:all"),
            ],
        ]
    )


def task_priority_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔴 Yuqori", callback_data="task:prio:high"),
                InlineKeyboardButton(text="🟡 O'rta", callback_data="task:prio:medium"),
                InlineKeyboardButton(text="🟢 Past", callback_data="task:prio:low"),
            ]
        ]
    )


def task_list_kb(tasks: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    rows = []
    prio_icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}
    for t in tasks[:15]:
        status = "✅" if t["is_done"] else "⬜"
        icon = prio_icon.get(t["priority"], "🟡")
        title = t["title"][:28] + ("..." if len(t["title"]) > 28 else "")
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{status} {icon} {title}",
                    callback_data=f"task:toggle:{t['id']}",
                ),
                InlineKeyboardButton(
                    text="🗑", callback_data=f"task:del:{t['id']}"
                ),
            ]
        )
    rows.append([InlineKeyboardButton(text="➕ Yangi vazifa", callback_data="task:add")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def reminders_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Eslatma qo'shish", callback_data="rem:add")],
            [InlineKeyboardButton(text="⏰ Kutilayotganlar", callback_data="rem:list")],
        ]
    )


def reminder_presets_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⏱ +15 daq", callback_data="rem:preset:15m"),
                InlineKeyboardButton(text="⏱ +1 soat", callback_data="rem:preset:1h"),
                InlineKeyboardButton(text="⏱ +3 soat", callback_data="rem:preset:3h"),
            ],
            [
                InlineKeyboardButton(text="🌅 Ertaga 09:00", callback_data="rem:preset:tom9"),
                InlineKeyboardButton(text="✍️ Vaqtni kiritish", callback_data="rem:preset:custom"),
            ],
        ]
    )


def reminder_list_kb(reminders: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    rows = []
    for r in reminders[:15]:
        short_time = r["remind_at"][5:16].replace("T", " ")
        rep_map = {"daily": "🔁", "weekly": "📅", "monthly": "🗓"}
        rep_icon = rep_map.get(r.get("repeat_type", "none"), "⏰")
        short_text = r["text"][:20] + ("..." if len(r["text"]) > 20 else "")
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{rep_icon} {short_time} | {short_text}",
                    callback_data="rem:noop",
                ),
                InlineKeyboardButton(text="🗑", callback_data=f"rem:del:{r['id']}"),
            ]
        )
    rows.append([InlineKeyboardButton(text="➕ Eslatma qo'shish", callback_data="rem:add")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def notes_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Yangi qayd", callback_data="note:add")],
            [
                InlineKeyboardButton(text="📚 Oxirgi qaydlar", callback_data="note:list"),
                InlineKeyboardButton(text="🔍 Qidirish", callback_data="note:search"),
            ],
        ]
    )


def notes_list_kb(notes: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    rows = []
    for n in notes[:15]:
        title = n["title"][:26] + ("..." if len(n["title"]) > 26 else "")
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"📝 #{n['tag']} | {title}",
                    callback_data=f"note:view:{n['id']}",
                ),
                InlineKeyboardButton(text="🗑", callback_data=f"note:del:{n['id']}"),
            ]
        )
    rows.append([InlineKeyboardButton(text="➕ Yangi qayd", callback_data="note:add")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def finance_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="➖ Xarajat", callback_data="fin:add:expense"),
                InlineKeyboardButton(text="➕ Daromad", callback_data="fin:add:income"),
            ],
            [
                InlineKeyboardButton(text="📅 Bugungi hisobot", callback_data="fin:report:today"),
                InlineKeyboardButton(text="🗓 Oylik hisobot", callback_data="fin:report:month"),
            ],
        ]
    )


def finance_categories_kb(tx_type: str) -> InlineKeyboardMarkup:
    cats = (
        ["Oziq-ovqat", "Transport", "Uy-joy", "Sog'lik", "O'qish", "Boshqa"]
        if tx_type == "expense"
        else ["Maosh", "Frilans", "Sovg'a", "Boshqa"]
    )
    rows = []
    for i in range(0, len(cats), 2):
        row = [
            InlineKeyboardButton(text=c, callback_data=f"fin:cat:{c}")
            for c in cats[i : i + 2]
        ]
        rows.append(row)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def habits_menu_kb(habits: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    rows = []
    for h in habits:
        mark = "✅" if h["done_today"] else "⬜"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{mark} {h['name']} (🔥 {h['streak']} kun)",
                    callback_data=f"hab:toggle:{h['id']}",
                ),
                InlineKeyboardButton(text="🗑", callback_data=f"hab:del:{h['id']}"),
            ]
        )
    rows.append([InlineKeyboardButton(text="➕ Yangi odat", callback_data="hab:add")])
    rows.append(
        [
            InlineKeyboardButton(text="🍅 Fokus 25 daq", callback_data="focus:25"),
            InlineKeyboardButton(text="🍅 Fokus 50 daq", callback_data="focus:50"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def ai_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💬 AI bilan suhbat", callback_data="ai:chat")],
            [
                InlineKeyboardButton(text="📊 Moliyaviy tahlil", callback_data="ai:analyze:finance"),
                InlineKeyboardButton(text="✅ Kunlik reja", callback_data="ai:analyze:plan"),
            ],
            [
                InlineKeyboardButton(text="🔥 Odatlar tahlili", callback_data="ai:analyze:habits"),
                InlineKeyboardButton(text="🧹 Tarixni tozalash", callback_data="ai:clear"),
            ],
        ]
    )


def reminder_repeat_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="1️⃣ Bir marta", callback_data="rem:rep:none"),
                InlineKeyboardButton(text="🔁 Har kuni", callback_data="rem:rep:daily"),
            ],
            [
                InlineKeyboardButton(text="📅 Har hafta", callback_data="rem:rep:weekly"),
                InlineKeyboardButton(text="🗓 Har oy", callback_data="rem:rep:monthly"),
            ],
        ]
    )


def settings_menu_kb(briefing_enabled: bool, briefing_hour: int, budget: float) -> InlineKeyboardMarkup:
    b_icon = "🔔 Yoqilgan" if briefing_enabled else "🔕 O'chirilgan"
    bud_txt = f"{budget:,.0f} so'm" if budget > 0 else "Belgilanmagan"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"Tonggi xulosa: {b_icon}",
                    callback_data="set:toggle_briefing",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"🕒 Tonggi vaqt: {briefing_hour:02d}:00",
                    callback_data="set:briefing_hour",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"💰 Oylik byudjet limiti: {bud_txt}",
                    callback_data="set:budget",
                )
            ],
        ]
    )


def support_category_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⚠️ Shikoyat", callback_data="sup:cat:Shikoyat"),
                InlineKeyboardButton(text="💡 Taklif", callback_data="sup:cat:Taklif"),
            ],
            [
                InlineKeyboardButton(text="❓ Savol / Muammo", callback_data="sup:cat:Savol"),
            ],
        ]
    )


def admin_menu_kb(maintenance: bool = False, open_tickets: int = 0) -> InlineKeyboardMarkup:
    m_label = "🛠 Texnik rejim: YOQILGAN" if maintenance else "🛠 Texnik rejim: O'CHIQ"
    t_label = f"📩 Murojaatlar ({open_tickets})" if open_tickets > 0 else "📩 Murojaatlar"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📊 Statistika", callback_data="admin:stats"),
                InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="admin:users:0"),
            ],
            [
                InlineKeyboardButton(text=t_label, callback_data="admin:tickets:open"),
                InlineKeyboardButton(text="🔍 Qidirish / Ban", callback_data="admin:search"),
            ],
            [
                InlineKeyboardButton(text="📈 Kunlik dinamika", callback_data="admin:dynamics"),
                InlineKeyboardButton(text="🔥 Top funksiyalar", callback_data="admin:features"),
            ],
            [
                InlineKeyboardButton(text="🩺 Tizim holati", callback_data="admin:system"),
                InlineKeyboardButton(text="📢 Xabar tarqatish", callback_data="admin:broadcast"),
            ],
            [
                InlineKeyboardButton(text="💾 Baza nusxasi", callback_data="admin:backup"),
                InlineKeyboardButton(text="🧹 Baza tozalash", callback_data="admin:cleanup"),
            ],
            [
                InlineKeyboardButton(text=m_label, callback_data="admin:maintenance"),
            ],
        ]
    )


def admin_tickets_kb(tickets: List[Dict[str, Any]], status: str) -> InlineKeyboardMarkup:
    rows = []
    for t in tickets[:15]:
        uname = f"@{t['username']}" if t.get("username") else (t.get("full_name") or str(t["user_id"]))
        short_msg = t["message"][:22] + ("..." if len(t["message"]) > 22 else "")
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"#{t['id']} [{t['category']}] {uname}: {short_msg}",
                    callback_data=f"admin:ticket:view:{t['id']}",
                )
            ]
        )
    toggle_btn = (
        InlineKeyboardButton(text="🗂 Yopilganlar", callback_data="admin:tickets:closed")
        if status == "open"
        else InlineKeyboardButton(text="📩 Ochiq murojaatlar", callback_data="admin:tickets:open")
    )
    rows.append([toggle_btn, InlineKeyboardButton(text="🔙 Admin menyu", callback_data="admin:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_ticket_detail_kb(ticket_id: int, is_open: bool) -> InlineKeyboardMarkup:
    rows = []
    if is_open:
        rows.append(
            [
                InlineKeyboardButton(text="✉️ Javob berish", callback_data=f"admin:ticket:reply:{ticket_id}"),
                InlineKeyboardButton(text="✅ Yopish", callback_data=f"admin:ticket:close:{ticket_id}"),
            ]
        )
    rows.append([InlineKeyboardButton(text="🔙 Murojaatlar", callback_data="admin:tickets:open")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_user_manage_kb(target_user_id: int, is_banned: bool) -> InlineKeyboardMarkup:
    ban_btn = (
        InlineKeyboardButton(text="✅ Blokdan chiqarish", callback_data=f"admin:unban:{target_user_id}")
        if is_banned
        else InlineKeyboardButton(text="🚫 Bloklash", callback_data=f"admin:ban:{target_user_id}")
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                ban_btn,
                InlineKeyboardButton(text="✉️ Xabar yuborish", callback_data=f"admin:dm:{target_user_id}"),
            ],
            [InlineKeyboardButton(text="🔙 Admin menyu", callback_data="admin:home")],
        ]
    )


def admin_users_kb(page: int, has_next: bool) -> InlineKeyboardMarkup:
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️ Oldingi", callback_data=f"admin:users:{page - 1}"))
    if has_next:
        nav.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data=f"admin:users:{page + 1}"))
    rows = []
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="🔙 Admin menyu", callback_data="admin:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_broadcast_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Barchaga yuborish", callback_data="admin:broadcast:send"),
                InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin:home"),
            ]
        ]
    )
