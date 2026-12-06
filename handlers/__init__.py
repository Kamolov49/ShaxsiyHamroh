from aiogram import Router
from .start import router as start_router
from .tasks import router as tasks_router
from .reminders import router as reminders_router
from .notes import router as notes_router
from .finance import router as finance_router
from .habits_focus import router as habits_router
from .settings import router as settings_router
from .support import router as support_router
from .ai_assistant import router as ai_router
from .admin import router as admin_router


def setup_routers() -> Router:
    root = Router()
    root.include_routers(
        start_router,
        admin_router,
        settings_router,
        support_router,
        tasks_router,
        reminders_router,
        notes_router,
        finance_router,
        habits_router,
        ai_router,
    )
    return root
