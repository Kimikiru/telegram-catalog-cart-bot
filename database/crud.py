"""Функции доступа к данным (CRUD), используемые хендлерами."""
import logging
import math

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database.models import (
    Admin,
    CartItem,
    Category,
    Order,
    OrderItem,
    OrderStatus,
    Product,
    User,
)

logger = logging.getLogger(__name__)


async def get_or_create_user(session: AsyncSession, telegram_id: int, full_name: str) -> User:
    """Возвращает существующего пользователя по telegram_id или создаёт нового."""
    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(telegram_id=telegram_id, full_name=full_name)
        session.add(user)
        await session.commit()
        await session.refresh(user)
        logger.info("Создан новый пользователь telegram_id=%s", telegram_id)
    return user


async def update_user_contact(session: AsyncSession, user_id: int, phone: str) -> None:
    """Сохраняет телефон пользователя."""
    user = await session.get(User, user_id)
    if user is not None:
        user.phone = phone
        await session.commit()


async def get_categories(session: AsyncSession) -> list[Category]:
    """Возвращает список категорий, отсортированных по sort_order."""
    result = await session.execute(select(Category).order_by(Category.sort_order))
    return list(result.scalars().all())


async def get_category(session: AsyncSession, category_id: int) -> Category | None:
    """Возвращает категорию по id."""
    return await session.get(Category, category_id)


async def get_products_page(
    session: AsyncSession, category_id: int, page: int, page_size: int = 5
) -> tuple[list[Product], int]:
    """Возвращает товары категории для заданной страницы и общее число страниц."""
    count_result = await session.execute(
        select(func.count(Product.id)).where(Product.category_id == category_id, Product.is_active.is_(True))
    )
    total_count = count_result.scalar_one()
    total_pages = max(1, math.ceil(total_count / page_size))

    result = await session.execute(
        select(Product)
        .where(Product.category_id == category_id, Product.is_active.is_(True))
        .order_by(Product.id)
        .offset(page * page_size)
        .limit(page_size)
    )
    return list(result.scalars().all()), total_pages


async def get_product(session: AsyncSession, product_id: int) -> Product | None:
    """Возвращает товар по id."""
    return await session.get(Product, product_id)


async def get_cart_items(session: AsyncSession, user_id: int) -> list[CartItem]:
    """Возвращает позиции корзины пользователя вместе с товарами."""
    result = await session.execute(
        select(CartItem).where(CartItem.user_id == user_id).options(selectinload(CartItem.product))
    )
    return list(result.scalars().all())


async def get_cart_item(session: AsyncSession, item_id: int) -> CartItem | None:
    """Возвращает позицию корзины по id вместе с товаром."""
    result = await session.execute(
        select(CartItem).where(CartItem.id == item_id).options(selectinload(CartItem.product))
    )
    return result.scalar_one_or_none()


async def add_to_cart(session: AsyncSession, user_id: int, product_id: int, qty: int) -> CartItem:
    """Добавляет товар в корзину или увеличивает количество, если он уже там есть."""
    result = await session.execute(
        select(CartItem).where(CartItem.user_id == user_id, CartItem.product_id == product_id)
    )
    item = result.scalar_one_or_none()
    if item is None:
        item = CartItem(user_id=user_id, product_id=product_id, quantity=qty)
        session.add(item)
    else:
        item.quantity += qty
    await session.commit()
    await session.refresh(item)
    return item


async def update_cart_item_qty(session: AsyncSession, item_id: int, delta: int) -> CartItem | None:
    """Изменяет количество позиции корзины; удаляет позицию, если количество опускается до 0."""
    item = await session.get(CartItem, item_id)
    if item is None:
        return None
    item.quantity += delta
    if item.quantity <= 0:
        await session.delete(item)
        await session.commit()
        return None
    await session.commit()
    await session.refresh(item)
    return item


async def remove_cart_item(session: AsyncSession, item_id: int) -> None:
    """Удаляет позицию корзины."""
    item = await session.get(CartItem, item_id)
    if item is not None:
        await session.delete(item)
        await session.commit()


async def clear_cart(session: AsyncSession, user_id: int) -> None:
    """Полностью очищает корзину пользователя."""
    items = await get_cart_items(session, user_id)
    for item in items:
        await session.delete(item)
    await session.commit()


def cart_total(items: list[CartItem]) -> float:
    """Считает суммарную стоимость позиций корзины."""
    return sum(float(item.product.price) * item.quantity for item in items)


async def create_order(
    session: AsyncSession,
    user_id: int,
    delivery_address: str,
    phone: str,
    payment_method: str,
    items: list[CartItem],
) -> Order:
    """Создаёт заказ и его позиции на основе текущей корзины, фиксируя цены."""
    total = cart_total(items)
    order = Order(
        user_id=user_id,
        status=OrderStatus.NEW,
        delivery_address=delivery_address,
        phone=phone,
        payment_method=payment_method,
        total_price=total,
    )
    session.add(order)
    await session.flush()

    for item in items:
        session.add(
            OrderItem(
                order_id=order.id,
                product_id=item.product_id,
                quantity=item.quantity,
                price_at_order=item.product.price,
            )
        )

    await session.commit()
    await session.refresh(order)
    logger.info("Создан заказ #%s пользователем user_id=%s на сумму %s", order.id, user_id, total)
    return order


async def get_user_orders(session: AsyncSession, user_id: int) -> list[Order]:
    """Возвращает историю заказов пользователя, от новых к старым."""
    result = await session.execute(
        select(Order)
        .where(Order.user_id == user_id)
        .options(selectinload(Order.items).selectinload(OrderItem.product))
        .order_by(Order.created_at.desc())
    )
    return list(result.scalars().all())


async def is_admin(session: AsyncSession, telegram_id: int) -> Admin | None:
    """Проверяет, есть ли пользователь в таблице администраторов."""
    result = await session.execute(select(Admin).where(Admin.telegram_id == telegram_id))
    return result.scalar_one_or_none()


async def get_all_admins(session: AsyncSession) -> list[Admin]:
    """Возвращает всех администраторов (для рассылки уведомлений о новых заказах)."""
    result = await session.execute(select(Admin))
    return list(result.scalars().all())


async def get_orders_by_status(session: AsyncSession, status: OrderStatus) -> list[Order]:
    """Возвращает заказы с заданным статусом вместе с пользователем и позициями."""
    result = await session.execute(
        select(Order)
        .where(Order.status == status)
        .options(
            selectinload(Order.user),
            selectinload(Order.items).selectinload(OrderItem.product),
        )
        .order_by(Order.created_at)
    )
    return list(result.scalars().all())


async def get_order(session: AsyncSession, order_id: int) -> Order | None:
    """Возвращает заказ по id вместе с пользователем и позициями."""
    result = await session.execute(
        select(Order)
        .where(Order.id == order_id)
        .options(
            selectinload(Order.user),
            selectinload(Order.items).selectinload(OrderItem.product),
        )
    )
    return result.scalar_one_or_none()


async def update_order_status(session: AsyncSession, order_id: int, status: OrderStatus) -> Order | None:
    """Обновляет статус заказа."""
    order = await session.get(Order, order_id)
    if order is None:
        return None
    order.status = status
    await session.commit()
    await session.refresh(order)
    logger.info("Заказ #%s переведён в статус %s", order_id, status.value)
    return order


async def get_all_orders(session: AsyncSession) -> list[Order]:
    """Возвращает все заказы вместе с пользователем и позициями (для экспорта в CSV)."""
    result = await session.execute(
        select(Order)
        .options(
            selectinload(Order.user),
            selectinload(Order.items).selectinload(OrderItem.product),
        )
        .order_by(Order.created_at)
    )
    return list(result.scalars().all())
