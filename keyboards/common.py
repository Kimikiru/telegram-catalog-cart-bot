"""Клавиатура главного меню."""
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Возвращает inline-клавиатуру главного меню."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📖 Каталог", callback_data="menu:catalog")],
            [InlineKeyboardButton(text="🛒 Корзина", callback_data="menu:cart")],
            [InlineKeyboardButton(text="📦 Мои заказы", callback_data="menu:myorders")],
        ]
    )
