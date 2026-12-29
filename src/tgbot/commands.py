from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand, BotCommandScopeChat

from config import ADMIN_IDS
from db.database import Database
from db.repositories.admin import get_extra_admins

USER_COMMANDS = [
    BotCommand(command="start", description="🏠 Начать"),
    BotCommand(command="apply", description="📝 Сделать новую заявку"),
    BotCommand(command="status", description="📋 Статус моих заявок"),
]

ADMIN_COMMANDS = [
    *USER_COMMANDS,
    BotCommand(command="admin", description="⚙️ Панель администратора"),
    BotCommand(command="requests", description="📥 Заявки на рассмотрении"),
    BotCommand(command="shelters", description="🏠 Приюты"),
    BotCommand(command="pets", description="🐾 Животные"),
]


async def publish_commands(bot: Bot, db: Database) -> None:
    await bot.set_my_commands(USER_COMMANDS)
    admin_ids = set(ADMIN_IDS)
    async with db.session_factory() as session:
        extras = await get_extra_admins(session)
    admin_ids.update(admin.telegram_id for admin in extras)
    for telegram_id in admin_ids:
        await publish_admin_commands(bot, telegram_id)


async def publish_admin_commands(bot: Bot, telegram_id: int) -> None:
    try:
        await bot.set_my_commands(
            ADMIN_COMMANDS,
            scope=BotCommandScopeChat(chat_id=telegram_id),
        )
    except TelegramAPIError:
        return


async def clear_admin_commands(bot: Bot, telegram_id: int) -> None:
    try:
        await bot.delete_my_commands(
            scope=BotCommandScopeChat(chat_id=telegram_id),
        )
    except TelegramAPIError:
        return
