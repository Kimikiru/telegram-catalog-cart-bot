"""Callback-фабрики и клавиатуры для оформления заказа (чекаут)."""
from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

PAYMENT_METHODS = {"cash": "Наличные", "transfer": "Перевод"}


class PaymentCallback(CallbackData, prefix="pay"):
    method: str  # "cash" | "transfer"


class ConfirmCallback(CallbackData, prefix="confirm"):
    action: str  # "yes" | "no"


def phone_request_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура с кнопкой отправки контакта (плюс можно ввести телефон текстом)."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Поделиться контактом", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def remove_keyboard() -> ReplyKeyboardRemove:
    """Убирает reply-клавиатуру."""
    return ReplyKeyboardRemove()


def payment_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора способа оплаты."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="💵 Наличные", callback_data=PaymentCallback(method="cash").pack()),
                InlineKeyboardButton(text="💳 Перевод", callback_data=PaymentCallback(method="transfer").pack()),
            ]
        ]
    )


def confirm_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура подтверждения заказа."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Подтвердить", callback_data=ConfirmCallback(action="yes").pack()),
                InlineKeyboardButton(text="❌ Отменить", callback_data=ConfirmCallback(action="no").pack()),
            ]
        ]
    )
