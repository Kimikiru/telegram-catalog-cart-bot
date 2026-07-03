"""Общие хендлеры: приветствие /start, главное меню, история заказов /myorders."""
import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from database.crud import get_user_orders
from database.models import User
from keyboards.admin import STATUS_LABELS
from keyboards.catalog import NavCallback
from keyboards.common import main_menu_keyboard

logger = logging.getLogger(__name__)
router = Router(name="common")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, db_user: User) -> None:
    """Приветствует пользователя и показывает главное меню."""
    await state.clear()
    await message.answer(
        f"Здравствуйте, {db_user.full_name}! 👋\n\nЭто витрина небольшого хендмейд/фуд-производства на дому. "
        "Здесь можно посмотреть каталог, собрать заказ в корзину и оформить доставку.",
        reply_markup=main_menu_keyboard(),
    )


@router.callback_query(NavCallback.filter(F.target == "main_menu"))
async def back_to_main_menu(callback: CallbackQuery) -> None:
    """Возвращает пользователя в главное меню из каталога."""
    await callback.message.edit_text("Главное меню:", reply_markup=main_menu_keyboard())
    await callback.answer()


def _format_order_summary(order) -> str:
    """Формирует краткую сводку по одному заказу для истории пользователя."""
    lines = [f"Заказ #{order.id} от {order.created_at:%d.%m.%Y %H:%M} — {STATUS_LABELS[order.status]}"]
    for item in order.items:
        lines.append(f"  • {item.product.name} × {item.quantity}")
    lines.append(f"Сумма: {order.total_price} ₽")
    return "\n".join(lines)


async def _render_orders(session: AsyncSession, db_user: User) -> str:
    """Строит текст истории заказов пользователя."""
    try:
        orders = await get_user_orders(session, db_user.id)
    except Exception:
        logger.exception("Ошибка получения истории заказов пользователя %s", db_user.id)
        return "Не удалось загрузить историю заказов, попробуйте позже."

    if not orders:
        return "У вас пока нет заказов."

    return "\n\n".join(_format_order_summary(order) for order in orders)


@router.message(Command("myorders"))
async def cmd_myorders(message: Message, session: AsyncSession, db_user: User) -> None:
    """Показывает историю заказов пользователя со статусами."""
    text = await _render_orders(session, db_user)
    await message.answer(text)


@router.callback_query(F.data == "menu:myorders")
async def show_myorders_from_menu(callback: CallbackQuery, session: AsyncSession, db_user: User) -> None:
    """Показывает историю заказов из главного меню."""
    text = await _render_orders(session, db_user)
    await callback.message.edit_text(text, reply_markup=main_menu_keyboard())
    await callback.answer()
