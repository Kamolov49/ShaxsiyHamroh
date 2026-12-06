import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from config import Config
from database import Database


AI_TOOLS = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="create_task",
            description="Foydalanuvchi uchun yangi vazifa (To-Do) qo'shish.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "title": types.Schema(
                        type=types.Type.STRING,
                        description="Vazifa nomi",
                    ),
                    "priority": types.Schema(
                        type=types.Type.STRING,
                        description="Muhimlik darajasi: high, medium yoki low",
                        enum=["high", "medium", "low"],
                    ),
                },
                required=["title"],
            ),
        ),
        types.FunctionDeclaration(
            name="create_reminder",
            description="Aniq sana va vaqt uchun eslatma yaratish.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "text": types.Schema(
                        type=types.Type.STRING,
                        description="Eslatma matni",
                    ),
                    "remind_at": types.Schema(
                        type=types.Type.STRING,
                        description="ISO formatdagi vaqt: YYYY-MM-DDTHH:MM:SS (masalan 2026-12-06T10:00:00)",
                    ),
                    "repeat_type": types.Schema(
                        type=types.Type.STRING,
                        description="Takrorlanish: none (bir marta), daily (har kuni), weekly (har hafta), monthly (har oy)",
                        enum=["none", "daily", "weekly", "monthly"],
                    ),
                },
                required=["text", "remind_at"],
            ),
        ),
        types.FunctionDeclaration(
            name="add_finance_entry",
            description="Xarajat yoki daromadni moliya bo'limiga yozish.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "tx_type": types.Schema(
                        type=types.Type.STRING,
                        description="Tranzaksiya turi: expense (xarajat) yoki income (daromad)",
                        enum=["expense", "income"],
                    ),
                    "amount": types.Schema(
                        type=types.Type.NUMBER,
                        description="Summa (so'mda, musbat son, masalan 45000)",
                    ),
                    "category": types.Schema(
                        type=types.Type.STRING,
                        description="Kategoriya (masalan: Oziq-ovqat, Transport, Uy-joy, Sog'lik, O'qish, Maosh, Frilans, Boshqa)",
                    ),
                    "note": types.Schema(
                        type=types.Type.STRING,
                        description="Qisqa izoh",
                    ),
                },
                required=["tx_type", "amount", "category"],
            ),
        ),
        types.FunctionDeclaration(
            name="create_note",
            description="Yangi qayd yoki g'oya saqlash.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "title": types.Schema(
                        type=types.Type.STRING,
                        description="Qayd sarlavhasi",
                    ),
                    "content": types.Schema(
                        type=types.Type.STRING,
                        description="Qayd matni",
                    ),
                    "tag": types.Schema(
                        type=types.Type.STRING,
                        description="Teg (masalan: ish, goya, umumiy)",
                    ),
                },
                required=["title", "content"],
            ),
        ),
        types.FunctionDeclaration(
            name="delete_tasks",
            description="Vazifalarni ID bo'yicha o'chirish (bitta yoki bir nechta).",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "task_ids": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.INTEGER),
                        description="O'chiriladigan vazifa ID lari ro'yxati",
                    ),
                },
                required=["task_ids"],
            ),
        ),
        types.FunctionDeclaration(
            name="delete_reminders",
            description="Eslatmalarni ID bo'yicha o'chirish (bitta yoki bir nechta).",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "reminder_ids": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.INTEGER),
                        description="O'chiriladigan eslatma ID lari ro'yxati",
                    ),
                },
                required=["reminder_ids"],
            ),
        ),
        types.FunctionDeclaration(
            name="delete_notes",
            description="Qaydlarni ID bo'yicha o'chirish (bitta yoki bir nechta).",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "note_ids": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.INTEGER),
                        description="O'chiriladigan qayd ID lari ro'yxati",
                    ),
                },
                required=["note_ids"],
            ),
        ),
        types.FunctionDeclaration(
            name="delete_habits",
            description="Odatlarni ID bo'yicha o'chirish (bitta yoki bir nechta).",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "habit_ids": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.INTEGER),
                        description="O'chiriladigan odat ID lari ro'yxati",
                    ),
                },
                required=["habit_ids"],
            ),
        ),
    ]
)


class AIService:
    """Google AI Studio (Gemini) API: suhbat, tahlil, ovozli xabar va Function Calling."""

    def __init__(self, db: Database, config: Config) -> None:
        self.db = db
        self.config = config
        self._client: Optional[genai.Client] = (
            genai.Client(api_key=config.gemini_api_key)
            if config.gemini_api_key
            else None
        )

    @property
    def is_configured(self) -> bool:
        return self._client is not None

    async def _build_user_context(self, user_id: int) -> str:
        now = datetime.now(self.config.timezone)
        today_str = now.date().isoformat()
        start_today = f"{today_str}T00:00:00"
        start_month = f"{now.year:04d}-{now.month:02d}-01T00:00:00"
        end_now = now.isoformat()

        tasks = await self.db.get_tasks(user_id, include_done=True)
        active_tasks = [t for t in tasks if not t["is_done"]]
        done_tasks = [t for t in tasks if t["is_done"]]
        reminders = await self.db.get_pending_reminders(user_id)
        notes = await self.db.get_notes(user_id)
        fin_today = await self.db.get_finance_summary(user_id, start_today, end_now)
        fin_month = await self.db.get_finance_summary(user_id, start_month, end_now)
        habits = await self.db.get_habits_with_status(user_id, today_str)

        lines = [
            f"Joriy sana va vaqt: {now.strftime('%Y-%m-%d %H:%M:%S')} (ISO: {now.isoformat()})",
            f"\n[VAZIFALAR] Faol: {len(active_tasks)} ta, Bajarilgan: {len(done_tasks)} ta",
        ]
        for t in active_tasks[:30]:
            lines.append(f"- [ID:{t['id']}] ({t['priority']}) {t['title']}")

        lines.append(f"\n[ESLATMALAR] Kutilayotgan: {len(reminders)} ta")
        for r in reminders[:30]:
            lines.append(f"- [ID:{r['id']}] {r['remind_at'][:16].replace('T', ' ')}: {r['text']}")

        lines.append(f"\n[QAYDLAR] Oxirgi {min(len(notes), 20)} ta qayd:")
        for n in notes[:20]:
            lines.append(f"- [ID:{n['id']}] #{n['tag']} | {n['title']}: {n['content'][:120]}")

        lines.append(
            f"\n[MOLIYA - BUGUN] Daromad: {fin_today['income']:,.0f} so'm, "
            f"Xarajat: {fin_today['expense']:,.0f} so'm"
        )
        lines.append(
            f"[MOLIYA - SHU OY] Daromad: {fin_month['income']:,.0f} so'm, "
            f"Xarajat: {fin_month['expense']:,.0f} so'm, "
            f"Qoldiq: {fin_month['income'] - fin_month['expense']:,.0f} so'm"
        )
        if fin_month["categories"]:
            cats = ", ".join(
                f"{c['category']}: {c['total']:,.0f} so'm"
                for c in fin_month["categories"]
            )
            lines.append(f"Oylik xarajat kategoriyalari: {cats}")

        lines.append(f"\n[ODATLAR] Jami: {len(habits)} ta")
        for h in habits:
            status = "bajarildi" if h["done_today"] else "bajarilmadi"
            lines.append(f"- [ID:{h['id']}] {h['name']}: bugun {status}, seriya {h['streak']} kun")

        return "\n".join(lines)

    async def _execute_tool(
        self, user_id: int, name: str, args: Dict[str, Any]
    ) -> Dict[str, Any]:
        now = datetime.now(self.config.timezone)
        now_iso = now.isoformat()

        if name == "create_task":
            title = str(args.get("title", "")).strip()
            prio = str(args.get("priority", "medium")).lower()
            if prio not in ("high", "medium", "low"):
                prio = "medium"
            if not title:
                return {"status": "error", "message": "Vazifa nomi bo'sh"}
            task_id = await self.db.add_task(user_id, title, prio, now_iso)
            return {"status": "ok", "task_id": task_id, "title": title, "priority": prio}

        if name == "create_reminder":
            text = str(args.get("text", "")).strip()
            raw_dt = str(args.get("remind_at", "")).strip()
            try:
                parsed = datetime.fromisoformat(raw_dt)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=self.config.timezone)
                remind_iso = parsed.isoformat()
            except ValueError:
                return {"status": "error", "message": f"Noto'g'ri vaqt formati: {raw_dt}"}
            rep = str(args.get("repeat_type", "none")).lower()
            if rep not in ("none", "daily", "weekly", "monthly"):
                rep = "none"
            rem_id = await self.db.add_reminder(
                user_id, text, remind_iso, now_iso, repeat_type=rep
            )
            return {
                "status": "ok",
                "reminder_id": rem_id,
                "text": text,
                "remind_at": parsed.strftime("%d.%m.%Y %H:%M"),
                "repeat_type": rep,
            }

        if name == "add_finance_entry":
            tx_type = str(args.get("tx_type", "expense")).lower()
            if tx_type not in ("expense", "income"):
                tx_type = "expense"
            try:
                amount = float(args.get("amount", 0))
            except (TypeError, ValueError):
                amount = 0.0
            if amount <= 0:
                return {"status": "error", "message": "Summa musbat bo'lishi kerak"}
            category = str(args.get("category", "Boshqa")).strip() or "Boshqa"
            note = str(args.get("note", "")).strip()
            tx_id = await self.db.add_transaction(
                user_id, tx_type, amount, category, note, now_iso
            )
            return {
                "status": "ok",
                "tx_id": tx_id,
                "tx_type": tx_type,
                "amount": amount,
                "category": category,
            }

        if name == "create_note":
            title = str(args.get("title", "Qayd")).strip() or "Qayd"
            content = str(args.get("content", "")).strip()
            tag = str(args.get("tag", "umumiy")).strip().lstrip("#") or "umumiy"
            note_id = await self.db.add_note(user_id, title, content, tag, now_iso)
            return {"status": "ok", "note_id": note_id, "title": title, "tag": tag}

        if name == "delete_tasks":
            ids = [int(x) for x in (args.get("task_ids") or [])]
            for tid in ids:
                await self.db.delete_task(user_id, tid)
            return {"status": "ok", "deleted_count": len(ids), "task_ids": ids}

        if name == "delete_reminders":
            ids = [int(x) for x in (args.get("reminder_ids") or [])]
            for rid in ids:
                await self.db.delete_reminder(user_id, rid)
            return {"status": "ok", "deleted_count": len(ids), "reminder_ids": ids}

        if name == "delete_notes":
            ids = [int(x) for x in (args.get("note_ids") or [])]
            for nid in ids:
                await self.db.delete_note(user_id, nid)
            return {"status": "ok", "deleted_count": len(ids), "note_ids": ids}

        if name == "delete_habits":
            ids = [int(x) for x in (args.get("habit_ids") or [])]
            for hid in ids:
                await self.db.delete_habit(user_id, hid)
            return {"status": "ok", "deleted_count": len(ids), "habit_ids": ids}

        return {"status": "error", "message": f"Noma'lum funksiya: {name}"}

    async def _generate_with_fallback(
        self, contents: List[types.Content], gen_config: types.GenerateContentConfig
    ):
        models_to_try = [self.config.gemini_model]
        for fallback in ("gemini-2.5-flash-lite", "gemini-2.0-flash"):
            if fallback not in models_to_try:
                models_to_try.append(fallback)

        last_exc: Optional[Exception] = None
        for model_name in models_to_try:
            for attempt in range(2):
                try:
                    return await self._client.aio.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=gen_config,
                    )
                except genai_errors.APIError as exc:
                    last_exc = exc
                    if getattr(exc, "code", None) in (429, 500, 503, 504):
                        await asyncio.sleep(1.5 * (attempt + 1))
                        continue
                    raise
        if last_exc:
            raise last_exc
        raise RuntimeError("AI modeliga ulanib bo'lmadi")

    async def ask(
        self,
        user_id: int,
        prompt: Optional[str] = None,
        audio_bytes: Optional[bytes] = None,
        audio_mime: str = "audio/ogg",
        use_history: bool = True,
        enable_tools: bool = True,
    ) -> str:
        if not self._client:
            return (
                "⚠️ AI xizmati hali sozlanmagan.\n"
                ".env fayliga aistudio.google.com saytidan olingan "
                "GEMINI_API_KEY qiymatini kiriting."
            )

        user_context = await self._build_user_context(user_id)
        system_instruction = (
            "Sen Telegramdagi aqlli Shaxsiy Yordamchi botsan. "
            "Foydalanuvchi bilan o'zbek tilida (agar u boshqa tilda yozsa/gapirsa, o'sha tilda) "
            "samimiy, aniq va foydali muloqot qil. "
            "Agar foydalanuvchi matn yoki ovozli xabar orqali vazifa qo'shish, eslatma belgilash, "
            "xarajat/daromad yozish yoki qayd saqlashni so'rasa, albatta mos funksiyani (tool) chaqir! "
            "Masalan: 'Ertaga soat 10:00 da uchrashuvni eslat' -> create_reminder; "
            "'Tushlikka 45 ming sarfladim' -> add_finance_entry; "
            "'Kitob o'qishni vazifalarga qo'sh' -> create_task. "
            "Shuningdek, foydalanuvchi vazifa, eslatma, qayd yoki odatni o'chirishni so'rasa "
            "(masalan: 'ertangi eslatmalarimni o'chir', '7:00 dagi eslatmani o'chir', 'shu vazifani o'chir'), "
            "quyidagi ro'yxatdagi mos [ID:...] raqamlarini topib delete_tasks, delete_reminders, "
            "delete_notes yoki delete_habits funksiyalarini chaqir. "
            "MUHIM: Moliya (kirim-chiqim) yozuvlari va Kunlik xulosani o'chirish taqiqlangan — "
            "agar foydalanuvchi ularni o'chirishni so'rasa, xavfsizlik sababli buni AI orqali o'chirib bo'lmasligini muloyim tushuntir. "
            "Eslatma vaqtini hisoblashda quyidagi joriy sana va vaqtga tayan. "
            "Javobni oddiy matn yoki Telegram HTML teglari (faqat <b>, <i>, <code>) bilan yoz; "
            "Markdown belgilarini (**, ##, ```) ishlatma.\n\n"
            f"=== FOYDALANUVCHI MA'LUMOTLARI ===\n{user_context}"
        )

        contents: List[types.Content] = []
        if use_history:
            history = await self.db.get_ai_history(user_id, limit=10)
            for msg in history:
                contents.append(
                    types.Content(
                        role=msg["role"],
                        parts=[types.Part.from_text(text=msg["content"])],
                    )
                )

        user_parts: List[types.Part] = []
        if audio_bytes:
            user_parts.append(
                types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime)
            )
            user_parts.append(
                types.Part.from_text(
                    text=prompt
                    or "Ushbu ovozli xabarni tingla. Agar buyruq bo'lsa mos funksiyani bajar, aks holda savolga javob ber."
                )
            )
        else:
            user_parts.append(types.Part.from_text(text=prompt or ""))

        contents.append(types.Content(role="user", parts=user_parts))

        gen_config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.5,
            tools=[AI_TOOLS] if enable_tools else None,
        )

        try:
            response = await self._generate_with_fallback(contents, gen_config)
        except genai_errors.APIError as exc:
            if getattr(exc, 'code', None) in (429, 500, 503, 504):
                return "⏳ AI serveri hozir vaqtincha band (yuqori yuklama). Iltimos, bir necha soniyadan so'ng qayta urinib ko'ring."
            raise

        # Function Calling sikli (maksimum 3 bosqich)
        for _ in range(3):
            fcalls = getattr(response, "function_calls", None)
            if not fcalls:
                break

            if response.candidates and response.candidates[0].content:
                contents.append(response.candidates[0].content)

            tool_parts: List[types.Part] = []
            for fc in fcalls:
                result = await self._execute_tool(
                    user_id, fc.name, dict(fc.args or {})
                )
                tool_parts.append(
                    types.Part.from_function_response(name=fc.name, response=result)
                )

            contents.append(types.Content(role="user", parts=tool_parts))
            response = await self._generate_with_fallback(contents, gen_config)

        answer = (response.text or "").strip() or "Bajarildi!"

        if use_history:
            now_iso = datetime.now(self.config.timezone).isoformat()
            hist_user_text = prompt if prompt else "[🎙 Ovozli xabar]"
            await self.db.add_ai_message(user_id, "user", hist_user_text, now_iso)
            await self.db.add_ai_message(user_id, "model", answer, now_iso)

        return answer