"""Хендлеры просмотра каталога: категории → товары → карточка товара."""
import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from database.crud import add_to_cart, get_categories, get_category, get_product, get_products_page
from database.models import User
from keyboards.catalog import (
    PAGE_SIZE,
    AddToCartCallback,
    CategoryCallback,
    NavCallback,
    ProductCallback,
    ProductListCallback,
    QtyCallback,
    categories_keyboard,
    product_card_keyboard,
    products_keyboard,
)
from keyboards.common import main_menu_keyboard

logger = logging.getLogger(__name__)
router = Router(name="catalog")


@router.callback_query(F.data == "menu:catalog")
async def show_categories_from_menu(callback: CallbackQuery, session: AsyncSession) -> None:
    """Показывает список категорий из главного меню."""
    await _render_categories(callback, session)


@router.callback_query(NavCallback.filter(F.target == "categories"))
async def show_categories(callback: CallbackQuery, session: AsyncSession) -> None:
    """Показывает список категорий (кнопка 'К категориям')."""
    await _render_categories(callback, session)


async def _render_categories(callback: CallbackQuery, session: AsyncSession) -> None:
    """Общая логика отрисовки списка категорий."""
    try:
        categories = await get_categories(session)
    except Exception:
        logger.exception("Ошибка получения категорий")
        await callback.answer("Не удалось загрузить каталог, попробуйте позже", show_alert=True)
        return

    if not categories:
        await callback.message.edit_text("Каталог пока пуст.", reply_markup=main_menu_keyboard())
        await callback.answer()
        return

    await callback.message.edit_text("Выберите категорию:", reply_markup=categories_keyboard(categories))
    await callback.answer()


@router.callback_query(CategoryCallback.filter())
async def show_products(callback: CallbackQuery, callback_data: CategoryCallback, session: AsyncSession) -> None:
    """Показывает первую страницу товаров выбранной категории."""
    await _render_products_page(callback, session, callback_data.category_id, page=0)


@router.callback_query(ProductListCallback.filter())
async def paginate_products(callback: CallbackQuery, callback_data: ProductListCallback, session: AsyncSession) -> None:
    """Переключает страницу списка товаров категории."""
    await _render_products_page(callback, session, callback_data.category_id, callback_data.page)


async def _render_products_page(callback: CallbackQuery, session: AsyncSession, category_id: int, page: int) -> None:
    """Общая логика отрисовки страницы товаров категории."""
    try:
        category = await get_category(session, category_id)
        products, total_pages = await get_products_page(session, category_id, page, PAGE_SIZE)
    except Exception:
        logger.exception("Ошибка получения товаров категории %s", category_id)
        await callback.answer("Не удалось загрузить товары, попробуйте позже", show_alert=True)
        return

    if category is None:
        await callback.answer("Категория не найдена", show_alert=True)
        return

    if not products:
        await callback.message.edit_text(
            f"В категории «{category.name}» пока нет товаров.",
            reply_markup=products_keyboard([], category_id, 0, 1),
        )
        await callback.answer()
        return

    text = f"Категория «{category.name}», стр. {page + 1}/{total_pages}:"
    await callback.message.edit_text(text, reply_markup=products_keyboard(products, category_id, page, total_pages))
    await callback.answer()


@router.callback_query(ProductCallback.filter())
async def show_product_card(callback: CallbackQuery, callback_data: ProductCallback, session: AsyncSession) -> None:
    """Показывает карточку товара с описанием, ценой и выбором количества."""
    try:
        product = await get_product(session, callback_data.product_id)
    except Exception:
        logger.exception("Ошибка получения товара %s", callback_data.product_id)
        await callback.answer("Не удалось загрузить товар", show_alert=True)
        return

    if product is None or not product.is_active:
        await callback.answer("Товар не найден", show_alert=True)
        return

    text = f"<b>{product.name}</b>\n\n{product.description}\n\nЦена: {product.price} ₽"
    keyboard = product_card_keyboard(product.id, callback_data.category_id, callback_data.page, qty=1)
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()


@router.callback_query(QtyCallback.filter())
async def change_quantity(callback: CallbackQuery, callback_data: QtyCallback) -> None:
    """Изменяет количество товара на карточке (кнопки +/-), не трогая корзину."""
    new_qty = callback_data.qty + (1 if callback_data.action == "inc" else -1)
    new_qty = max(1, new_qty)

    keyboard = product_card_keyboard(
        callback_data.product_id, callback_data.category_id, callback_data.page, new_qty
    )
    try:
        await callback.message.edit_reply_markup(reply_markup=keyboard)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(AddToCartCallback.filter())
async def add_product_to_cart(
    callback: CallbackQuery, callback_data: AddToCartCallback, session: AsyncSession, db_user: User
) -> None:
    """Добавляет выбранное количество товара в корзину пользователя."""
    try:
        await add_to_cart(session, db_user.id, callback_data.product_id, callback_data.qty)
    except Exception:
        logger.exception("Ошибка добавления товара %s в корзину пользователя %s", callback_data.product_id, db_user.id)
        await callback.answer("Не удалось добавить товар в корзину", show_alert=True)
        return

    logger.info("Пользователь %s добавил товар %s (x%s) в корзину", db_user.telegram_id, callback_data.product_id, callback_data.qty)
    await callback.answer("Добавлено в корзину ✅")
