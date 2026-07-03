"""Хендлеры корзины: просмотр, изменение количества, удаление позиций."""
import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from database.crud import cart_total, clear_cart, get_cart_items, remove_cart_item, update_cart_item_qty
from database.models import User
from keyboards.cart import CartActionCallback, CartItemCallback, cart_keyboard
from keyboards.common import main_menu_keyboard

logger = logging.getLogger(__name__)
router = Router(name="cart")


def _format_cart_text(items: list) -> str:
    """Формирует текст сообщения корзины с позициями и итогом."""
    if not items:
        return "Ваша корзина пуста."

    lines = ["🛒 Ваша корзина:\n"]
    for item in items:
        subtotal = float(item.product.price) * item.quantity
        lines.append(f"• {item.product.name} — {item.quantity} шт. × {item.product.price} ₽ = {subtotal:.2f} ₽")
    lines.append(f"\nИтого: {cart_total(items):.2f} ₽")
    return "\n".join(lines)


async def _render_cart(callback: CallbackQuery, session: AsyncSession, db_user: User) -> None:
    """Общая логика отрисовки состояния корзины."""
    try:
        items = await get_cart_items(session, db_user.id)
    except Exception:
        logger.exception("Ошибка получения корзины пользователя %s", db_user.id)
        await callback.answer("Не удалось загрузить корзину", show_alert=True)
        return

    await callback.message.edit_text(_format_cart_text(items), reply_markup=cart_keyboard(items))
    await callback.answer()


@router.callback_query(F.data == "menu:cart")
async def show_cart(callback: CallbackQuery, session: AsyncSession, db_user: User) -> None:
    """Показывает корзину пользователя из главного меню."""
    await _render_cart(callback, session, db_user)


@router.callback_query(CartItemCallback.filter())
async def change_cart_item(callback: CallbackQuery, callback_data: CartItemCallback, session: AsyncSession, db_user: User) -> None:
    """Изменяет количество позиции корзины или удаляет её."""
    try:
        if callback_data.action == "remove":
            await remove_cart_item(session, callback_data.item_id)
        else:
            delta = 1 if callback_data.action == "inc" else -1
            await update_cart_item_qty(session, callback_data.item_id, delta)
    except Exception:
        logger.exception("Ошибка изменения позиции корзины %s", callback_data.item_id)
        await callback.answer("Не удалось изменить корзину", show_alert=True)
        return

    await _render_cart(callback, session, db_user)


@router.callback_query(CartActionCallback.filter(F.action == "clear"))
async def clear_cart_handler(callback: CallbackQuery, session: AsyncSession, db_user: User) -> None:
    """Полностью очищает корзину пользователя."""
    try:
        await clear_cart(session, db_user.id)
    except Exception:
        logger.exception("Ошибка очистки корзины пользователя %s", db_user.id)
        await callback.answer("Не удалось очистить корзину", show_alert=True)
        return

    logger.info("Пользователь %s очистил корзину", db_user.telegram_id)
    await _render_cart(callback, session, db_user)


@router.callback_query(CartActionCallback.filter(F.action == "back"))
async def back_to_menu(callback: CallbackQuery) -> None:
    """Возвращает пользователя в главное меню."""
    await callback.message.edit_text("Главное меню:", reply_markup=main_menu_keyboard())
    await callback.answer()
