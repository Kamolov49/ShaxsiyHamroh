# 🤖 ShaxsiyHamroh — Aqlli Shaxsiy Yordamchi Telegram Bot

`aiogram 3`, `aiosqlite` va Google AI Studio (`google-genai` / Gemini) asosida yaratilgan ko'p foydalanuvchili Telegram bot.

## ☁️ Railway ga 24/7 Deploy qilish

1. **GitHub ga yuklang:**
   Loyiha papkasini GitHub repozitoriyga yuklang (`.gitignore` `.env` va `*.db` fayllarini avtomatik yashiradi):
   ```bash
   git init
   git add .
   git commit -m "ShaxsiyHamroh bot"
   git branch -M main
   git remote add origin https://github.com/<username>/<repo>.git
   git push -u origin main
   ```

2. **Railway da loyiha oching:**
   - [railway.com](https://railway.com) ga kiring -> **New Project** -> **Deploy from GitHub repo** ni tanlang.

3. **Volume qo'shing (Ma'lumotlar o'chib ketmasligi uchun):**
   - Loyiha ichida **+ New** -> **Volume** qo'shing va Mount Path ni **`/data`** qilib belgilang.

4. **Variables (Muhit o'zgaruvchilari) ni kiriting:**
   - `BOT_TOKEN` — @BotFather dan olingan token
   - `GEMINI_API_KEY` — aistudio.google.com/apikey dan olingan kalit
   - `GEMINI_MODEL` — `gemini-2.5-flash`
   - `ADMIN_IDS` — o'z Telegram ID raqamingiz (vergul bilan bir nechta yozish mumkin)
   - `TIMEZONE` — `Asia/Tashkent`
   - `BRIEFING_HOUR` — `8`
   - `DB_PATH` — `/data/assistant.db`

5. **Tayyor!** Railway `railway.json` va `Procfile` orqali botni avtomatik `python main.py` bilan 24/7 ishga tushiradi.
