"""Callback-фабрики и inline-клавиатуры для каталога товаров."""
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database.models import Category, Product

PAGE_SIZE = 5


class CategoryCallback(CallbackData, prefix="cat"):
    category_id: int


class ProductListCallback(CallbackData, prefix="prodlist"):
    category_id: int
    page: int


class ProductCallback(CallbackData, prefix="prod"):
    product_id: int
    category_id: int
    page: int


class QtyCallback(CallbackData, prefix="qty"):
    product_id: int
    category_id: int
    page: int
    qty: int
    action: str  # "inc" | "dec"


class AddToCartCallback(CallbackData, prefix="addcart"):
    product_id: int
    qty: int


class NavCallback(CallbackData, prefix="nav"):
    target: str  # "main_menu" | "categories"


def categories_keyboard(categories: list[Category]) -> InlineKeyboardMarkup:
    """Строит клавиатуру со списком категорий."""
    buttons = [
        [InlineKeyboardButton(text=category.name, callback_data=CategoryCallback(category_id=category.id).pack())]
        for category in categories
    ]
    buttons.append([InlineKeyboardButton(text="⬅️ В меню", callback_data=NavCallback(target="main_menu").pack())])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def products_keyboard(products: list[Product], category_id: int, page: int, total_pages: int) -> InlineKeyboardMarkup:
    """Строит клавиатуру со списком товаров категории и пагинацией."""
    buttons = [
        [
            InlineKeyboardButton(
                text=f"{product.name} — {product.price} ₽",
                callback_data=ProductCallback(product_id=product.id, category_id=category_id, page=page).pack(),
            )
        ]
        for product in products
    ]

    nav_row = []
    if page > 0:
        nav_row.append(
            InlineKeyboardButton(
                text="⬅️ Назад",
                callback_data=ProductListCallback(category_id=category_id, page=page - 1).pack(),
            )
        )
    if page < total_pages - 1:
        nav_row.append(
            InlineKeyboardButton(
                text="Вперёд ➡️",
                callback_data=ProductListCallback(category_id=category_id, page=page + 1).pack(),
            )
        )
    if nav_row:
        buttons.append(nav_row)

    buttons.append([InlineKeyboardButton(text="⬅️ К категориям", callback_data=NavCallback(target="categories").pack())])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def product_card_keyboard(product_id: int, category_id: int, page: int, qty: int) -> InlineKeyboardMarkup:
    """Строит клавиатуру карточки товара с выбором количества."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="➖",
                    callback_data=QtyCallback(
                        product_id=product_id, category_id=category_id, page=page, qty=qty, action="dec"
                    ).pack(),
                ),
                InlineKeyboardButton(text=str(qty), callback_data="noop"),
                InlineKeyboardButton(
                    text="➕",
                    callback_data=QtyCallback(
                        product_id=product_id, category_id=category_id, page=page, qty=qty, action="inc"
                    ).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🛒 В корзину",
                    callback_data=AddToCartCallback(product_id=product_id, qty=qty).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ К товарам",
                    callback_data=ProductListCallback(category_id=category_id, page=page).pack(),
                )
            ],
        ]
    )
