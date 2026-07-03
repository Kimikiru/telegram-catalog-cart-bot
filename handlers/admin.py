"""Хендлеры админ-панели: список новых заказов, смена статуса, экспорт в CSV."""
import csv
import io
import logging

from aiogram import F, Router
from aiogram.filters import BaseFilter, Command
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from database.crud import get_all_orders, get_order, get_orders_by_status, is_admin, update_order_status
from database.models import OrderStatus
from keyboards.admin import (
    STATUS_LABELS,
    AdminMenuCallback,
    AdminOrderStatusCallback,
    admin_menu_keyboard,
    order_status_keyboard,
)

logger = logging.getLogger(__name__)
router = Router(name="admin")


class IsAdminFilter(BaseFilter):
    """Пропускает апдейт только если отправитель есть в таблице Admin."""

    async def __call__(self, event: Message | CallbackQuery, session: AsyncSession) -> bool:
        telegram_id = event.from_user.id
        admin = await is_admin(session, telegram_id)
        return admin is not None


router.message.filter(IsAdminFilter())
router.callback_query.filter(IsAdminFilter())


def _format_order_details(order) -> str:
    """Формирует текст с деталями заказа для админа."""
    lines = [
        f"Заказ #{order.id} — {STATUS_LABELS[order.status]}",
        f"Клиент: {order.user.full_name} (id {order.user.telegram_id})",
        f"Телефон: {order.phone}",
        f"Адрес: {order.delivery_address}",
        f"Оплата: {order.payment_method}",
        "Состав:",
    ]
    for item in order.items:
        lines.append(f"  • {item.product.name} × {item.quantity} = {float(item.price_at_order) * item.quantity:.2f} ₽")
    lines.append(f"Итого: {order.total_price} ₽")
    return "\n".join(lines)


@router.message(Command("admin"))
async def admin_start(message: Message) -> None:
    """Показывает главное меню админ-панели."""
    await message.answer("Админ-панель:", reply_markup=admin_menu_keyboard())


@router.callback_query(AdminMenuCallback.filter(F.action == "new_orders"))
async def show_new_orders(callback: CallbackQuery, session: AsyncSession) -> None:
    """Показывает список новых заказов отдельными сообщениями с кнопками смены статуса."""
    try:
        orders = await get_orders_by_status(session, OrderStatus.NEW)
    except Exception:
        logger.exception("Ошибка получения новых заказов")
        await callback.answer("Не удалось загрузить заказы", show_alert=True)
        return

    await callback.answer()
    if not orders:
        await callback.message.answer("Новых заказов нет.")
        return

    for order in orders:
        await callback.message.answer(_format_order_details(order), reply_markup=order_status_keyboard(order))


@router.callback_query(AdminOrderStatusCallback.filter())
async def change_order_status(callback: CallbackQuery, callback_data: AdminOrderStatusCallback, session: AsyncSession) -> None:
    """Меняет статус заказа и обновляет сообщение."""
    try:
        new_status = OrderStatus(callback_data.status)
        await update_order_status(session, callback_data.order_id, new_status)
        order = await get_order(session, callback_data.order_id)
    except Exception:
        logger.exception("Ошибка смены статуса заказа %s", callback_data.order_id)
        await callback.answer("Не удалось изменить статус", show_alert=True)
        return

    if order is None:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    await callback.message.edit_text(_format_order_details(order), reply_markup=order_status_keyboard(order))
    await callback.answer("Статус обновлён")


@router.callback_query(AdminMenuCallback.filter(F.action == "export_csv"))
async def export_orders_csv(callback: CallbackQuery, session: AsyncSession) -> None:
    """Экспортирует все заказы в CSV-файл и отправляет его в чат."""
    try:
        orders = await get_all_orders(session)
    except Exception:
        logger.exception("Ошибка экспорта заказов в CSV")
        await callback.answer("Не удалось выгрузить заказы", show_alert=True)
        return

    await callback.answer()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["order_id", "created_at", "status", "customer", "telegram_id", "phone", "address", "payment_method", "total_price", "items"]
    )
    for order in orders:
        items_str = "; ".join(f"{item.product.name} x{item.quantity}" for item in order.items)
        writer.writerow(
            [
                order.id,
                order.created_at,
                order.status.value,
                order.user.full_name,
                order.user.telegram_id,
                order.phone,
                order.delivery_address,
                order.payment_method,
                order.total_price,
                items_str,
            ]
        )

    file = BufferedInputFile(buffer.getvalue().encode("utf-8-sig"), filename="orders_export.csv")
    await callback.message.answer_document(file, caption=f"Экспорт заказов: {len(orders)} шт.")
    logger.info("Админ %s выгрузил CSV с заказами (%s шт.)", callback.from_user.id, len(orders))
