"""Callback-фабрики и inline-клавиатуры для админ-панели."""
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database.models import Order, OrderStatus

STATUS_LABELS = {
    OrderStatus.NEW: "🆕 Новый",
    OrderStatus.PROCESSING: "⏳ В обработке",
    OrderStatus.DONE: "✅ Выполнен",
    OrderStatus.CANCELLED: "❌ Отменён",
}

# Разрешённые переходы статуса заказа из текущего состояния
_TRANSITIONS: dict[OrderStatus, list[tuple[OrderStatus, str]]] = {
    OrderStatus.NEW: [(OrderStatus.PROCESSING, "▶️ В обработку"), (OrderStatus.CANCELLED, "❌ Отменить")],
    OrderStatus.PROCESSING: [(OrderStatus.DONE, "✅ Готово"), (OrderStatus.CANCELLED, "❌ Отменить")],
    OrderStatus.DONE: [],
    OrderStatus.CANCELLED: [],
}


class AdminOrderStatusCallback(CallbackData, prefix="adminstatus"):
    order_id: int
    status: str


class AdminMenuCallback(CallbackData, prefix="adminmenu"):
    action: str  # "new_orders" | "export_csv"


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура главного меню админки."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🆕 Новые заказы", callback_data=AdminMenuCallback(action="new_orders").pack())],
            [InlineKeyboardButton(text="📊 Экспорт заказов в CSV", callback_data=AdminMenuCallback(action="export_csv").pack())],
        ]
    )


def order_status_keyboard(order: Order) -> InlineKeyboardMarkup | None:
    """Клавиатура смены статуса заказа; None, если статус терминальный."""
    transitions = _TRANSITIONS.get(order.status, [])
    if not transitions:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=AdminOrderStatusCallback(order_id=order.id, status=new_status.value).pack(),
                )
                for new_status, label in transitions
            ]
        ]
    )
