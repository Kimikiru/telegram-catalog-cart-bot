"""Загрузка конфигурации бота из переменных окружения."""
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


def _parse_admin_ids(raw: str) -> list[int]:
    """Парсит строку вида '123,456' в список int (используется как seed-админы)."""
    if not raw:
        return []
    return [int(item.strip()) for item in raw.split(",") if item.strip()]


@dataclass
class Config:
    bot_token: str
    admin_ids: list[int] = field(default_factory=list)
    db_path: str = "bot.db"


def load_config() -> Config:
    """Читает переменные окружения и возвращает объект конфигурации."""
    bot_token = os.getenv("BOT_TOKEN")
    if not bot_token:
        raise RuntimeError("BOT_TOKEN не задан в переменных окружения (.env)")

    return Config(
        bot_token=bot_token,
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS", "")),
        db_path=os.getenv("DB_PATH", "bot.db"),
    )
