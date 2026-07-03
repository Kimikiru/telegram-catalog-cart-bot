"""Скрипт наполнения БД демонстрационными данными: категории, товары, админы."""
import asyncio
import logging

from sqlalchemy import delete, select

from config import load_config
from database.db import get_session_maker, init_db
from database.models import Admin, AdminRole, Category, Product

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

CATEGORIES = ["Десерты", "Ароматические свечи", "Мыло ручной работы"]

PRODUCTS: dict[str, list[tuple[str, str, float]]] = {
    "Десерты": [
        ("Медовик", "Классический медовый торт с заварным кремом, 1.2 кг", 1800.0),
        ("Чизкейк Нью-Йорк", "Нежный чизкейк на песочной основе, 900 г", 1500.0),
        ("Шоколадный брауни", "Влажный шоколадный брауни с грецким орехом, набор 6 шт.", 700.0),
        ("Эклеры ассорти", "6 эклеров: ваниль, шоколад, карамель", 900.0),
    ],
    "Ароматические свечи": [
        ("Соевая свеча «Лаванда»", "Ручная работа, натуральный соевый воск, 200 г", 650.0),
        ("Свеча в бетонном кашпо", "Аромат сандала, многоразовое кашпо из бетона", 950.0),
        ("Набор свечей-таблеток", "10 шт., без запаха, для декора", 400.0),
    ],
    "Мыло ручной работы": [
        ("Мыло с алоэ вера", "Увлажняющее мыло холодной варки, 100 г", 350.0),
        ("Мыло-скраб с кофе", "Отшелушивающее мыло с молотым кофе, 100 г", 380.0),
        ("Детское мыло с чередой", "Гипоаллергенное мыло без отдушек, 100 г", 320.0),
    ],
}


async def seed() -> None:
    """Очищает и заново наполняет каталог тестовыми данными; добавляет админов из ADMIN_IDS."""
    config = load_config()
    await init_db(config.db_path)
    session_maker = get_session_maker(config.db_path)

    async with session_maker() as session:
        await session.execute(delete(Product))
        await session.execute(delete(Category))
        await session.commit()

        for sort_order, category_name in enumerate(CATEGORIES):
            category = Category(name=category_name, sort_order=sort_order)
            session.add(category)
            await session.flush()

            for name, description, price in PRODUCTS[category_name]:
                session.add(
                    Product(
                        category_id=category.id,
                        name=name,
                        description=description,
                        price=price,
                        photo_url=None,
                        is_active=True,
                    )
                )

        await session.commit()
        logger.info("Каталог наполнен: %s категорий, %s товаров", len(CATEGORIES), sum(len(v) for v in PRODUCTS.values()))

        for telegram_id in config.admin_ids:
            result = await session.execute(select(Admin).where(Admin.telegram_id == telegram_id))
            if result.scalar_one_or_none() is not None:
                continue
            session.add(Admin(telegram_id=telegram_id, role=AdminRole.OWNER))
            logger.info("Добавлен админ telegram_id=%s (owner)", telegram_id)

        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed())
