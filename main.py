import asyncio
import logging
from contextlib import suppress
from datetime import datetime
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.filters import ExceptionTypeFilter
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeChat, BotCommandScopeDefault, ErrorEvent

from ai_service import AIService
from config import load_config
from database import Database
from handlers import setup_routers
from middlewares import UserTrackingMiddleware
from scheduler import background_worker

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)




async def setup_bot_commands(bot: Bot, config) -> None:
    user_commands = [
        BotCommand(command="menu", description="Asosiy menyu"),
        BotCommand(command="tasks", description="Vazifalar bo'limi"),
        BotCommand(command="reminders", description="Eslatmalar bo'limi"),
        BotCommand(command="notes", description="Qaydlar bo'limi"),
        BotCommand(command="finance", description="Moliya bo'limi"),
        BotCommand(command="habits", description="Odatlar va Fokus"),
        BotCommand(command="summary", description="Bugungi kunlik xulosa"),
        BotCommand(command="ai", description="AI Yordamchi"),
        BotCommand(command="settings", description="Shaxsiy sozlamalar"),
        BotCommand(command="support", description="Adminga murojaat"),
        BotCommand(command="cancel", description="Joriy amalni bekor qilish"),
        BotCommand(command="help", description="Buyruqlar ro'yxati"),
        BotCommand(command="start", description="Botni qayta boshlash"),
    ]
    await bot.set_my_commands(user_commands, scope=BotCommandScopeDefault())

    for admin_id in config.admin_ids:
        with suppress(Exception):
            await bot.delete_my_commands(scope=BotCommandScopeChat(chat_id=admin_id))


async def main() -> None:
    config = load_config()
    db = Database(config.db_path)
    await db.init()
    ai = AIService(db, config)
    started_at = datetime.now(config.timezone)

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    @dp.errors(ExceptionTypeFilter(TelegramBadRequest))
    async def ignore_not_modified(event: ErrorEvent) -> bool:
        if "message is not modified" in str(event.exception):
            if event.update.callback_query:
                with suppress(Exception):
                    await event.update.callback_query.answer()
            return True
        raise event.exception

    @dp.errors(ExceptionTypeFilter(TelegramNetworkError))
    async def handle_network_error(event: ErrorEvent) -> bool:
        logger.warning("Vaqtinchalik tarmoq uzilishi: %s", event.exception)
        return True

    user_mw = UserTrackingMiddleware(db, config)
    dp.message.middleware(user_mw)
    dp.callback_query.middleware(user_mw)

    dp.include_router(setup_routers())

    await setup_bot_commands(bot, config)

    worker_task = asyncio.create_task(background_worker(bot, db, config))
    try:
        await dp.start_polling(bot, db=db, config=config, ai=ai, started_at=started_at)
    finally:
        worker_task.cancel()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
