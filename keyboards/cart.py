"""Callback-фабрики и inline-клавиатуры для корзины."""
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database.models import CartItem


class CartItemCallback(CallbackData, prefix="cartitem"):
    item_id: int
    action: str  # "inc" | "dec" | "remove"


class CartActionCallback(CallbackData, prefix="cartaction"):
    action: str  # "checkout" | "clear" | "back"


def cart_keyboard(items: list[CartItem]) -> InlineKeyboardMarkup:
    """Строит клавиатуру корзины: управление позициями + итоговые действия."""
    buttons: list[list[InlineKeyboardButton]] = []

    for item in items:
        buttons.append(
            [
                InlineKeyboardButton(
                    text="➖", callback_data=CartItemCallback(item_id=item.id, action="dec").pack()
                ),
                InlineKeyboardButton(text=f"{item.product.name} × {item.quantity}", callback_data="noop"),
                InlineKeyboardButton(
                    text="➕", callback_data=CartItemCallback(item_id=item.id, action="inc").pack()
                ),
                InlineKeyboardButton(
                    text="🗑", callback_data=CartItemCallback(item_id=item.id, action="remove").pack()
                ),
            ]
        )

    if items:
        buttons.append(
            [InlineKeyboardButton(text="✅ Оформить заказ", callback_data=CartActionCallback(action="checkout").pack())]
        )
        buttons.append(
            [InlineKeyboardButton(text="🧹 Очистить корзину", callback_data=CartActionCallback(action="clear").pack())]
        )

    buttons.append([InlineKeyboardButton(text="⬅️ В меню", callback_data=CartActionCallback(action="back").pack())])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
