"""Middleware, открывающий сессию БД на каждый апдейт и прокидывающий пользователя."""
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import async_sessionmaker

from database.crud import get_or_create_user


class DbSessionMiddleware(BaseMiddleware):
    """Открывает AsyncSession на время обработки апдейта и кладёт в data['session']."""

    def __init__(self, session_maker: async_sessionmaker):
        self.session_maker = session_maker

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with self.session_maker() as session:
            data["session"] = session
            return await handler(event, data)


class UserMiddleware(BaseMiddleware):
    """Гарантирует, что для отправителя апдейта есть запись User, и кладёт её в data['db_user']."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        telegram_user = data.get("event_from_user")
        if telegram_user is None:
            return await handler(event, data)

        session = data["session"]
        db_user = await get_or_create_user(
            session, telegram_id=telegram_user.id, full_name=telegram_user.full_name
        )
        data["db_user"] = db_user
        return await handler(event, data)
