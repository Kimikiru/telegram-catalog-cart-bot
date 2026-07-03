"""Инициализация асинхронного движка SQLAlchemy и фабрики сессий."""
import logging

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from database.models import Base

logger = logging.getLogger(__name__)

_engine = None
_session_maker: async_sessionmaker[AsyncSession] | None = None


def get_engine(db_path: str = "bot.db"):
    """Возвращает (создавая при необходимости) асинхронный engine для SQLite."""
    global _engine
    if _engine is None:
        _engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", echo=False)
    return _engine


def get_session_maker(db_path: str = "bot.db") -> async_sessionmaker[AsyncSession]:
    """Возвращает (создавая при необходимости) фабрику асинхронных сессий."""
    global _session_maker
    if _session_maker is None:
        _session_maker = async_sessionmaker(get_engine(db_path), expire_on_commit=False)
    return _session_maker


async def init_db(db_path: str = "bot.db") -> None:
    """Создаёт все таблицы в БД, если они ещё не существуют."""
    engine = get_engine(db_path)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("База данных инициализирована: %s", db_path)
