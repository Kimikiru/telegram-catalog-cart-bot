"""Хендлеры оформления заказа: пошаговый FSM (адрес → телефон → оплата → подтверждение)."""
import logging

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from database.crud import (
    cart_total,
    clear_cart,
    create_order,
    get_all_admins,
    get_cart_items,
    update_user_contact,
)
from database.models import User
from keyboards.cart import CartActionCallback
from keyboards.checkout import (
    PAYMENT_METHODS,
    ConfirmCallback,
    PaymentCallback,
    confirm_keyboard,
    payment_keyboard,
    phone_request_keyboard,
    remove_keyboard,
)
from keyboards.common import main_menu_keyboard

logger = logging.getLogger(__name__)
router = Router(name="checkout")


class CheckoutStates(StatesGroup):
    waiting_address = State()
    waiting_phone = State()
    waiting_payment = State()
    confirm = State()


@router.callback_query(CartActionCallback.filter(F.action == "checkout"))
async def start_checkout(callback: CallbackQuery, session: AsyncSession, db_user: User, state: FSMContext) -> None:
    """Начинает оформление заказа, если корзина не пуста."""
    try:
        items = await get_cart_items(session, db_user.id)
    except Exception:
        logger.exception("Ошибка получения корзины при старте чекаута для %s", db_user.id)
        await callback.answer("Не удалось начать оформление заказа", show_alert=True)
        return

    if not items:
        await callback.answer("Корзина пуста", show_alert=True)
        return

    await state.set_state(CheckoutStates.waiting_address)
    await callback.message.edit_text("Введите адрес доставки:")
    await callback.answer()


@router.message(CheckoutStates.waiting_address, F.text)
async def process_address(message: Message, state: FSMContext) -> None:
    """Сохраняет адрес доставки и запрашивает телефон."""
    address = message.text.strip()
    if not address:
        await message.answer("Адрес не может быть пустым. Введите адрес доставки:")
        return

    await state.update_data(address=address)
    await state.set_state(CheckoutStates.waiting_phone)
    await message.answer(
        "Укажите номер телефона или поделитесь контактом:",
        reply_markup=phone_request_keyboard(),
    )


@router.message(CheckoutStates.waiting_phone, F.contact)
async def process_phone_contact(message: Message, state: FSMContext) -> None:
    """Сохраняет телефон, полученный через кнопку 'поделиться контактом'."""
    phone = message.contact.phone_number
    await _save_phone_and_ask_payment(message, state, phone)


@router.message(CheckoutStates.waiting_phone, F.text)
async def process_phone_text(message: Message, state: FSMContext) -> None:
    """Сохраняет телефон, введённый вручную текстом."""
    phone = message.text.strip()
    if not phone:
        await message.answer("Введите номер телефона или поделитесь контактом:")
        return
    await _save_phone_and_ask_payment(message, state, phone)


async def _save_phone_and_ask_payment(message: Message, state: FSMContext, phone: str) -> None:
    """Общая логика сохранения телефона и перехода к выбору оплаты."""
    await state.update_data(phone=phone)
    await state.set_state(CheckoutStates.waiting_payment)
    await message.answer("Телефон сохранён ✅", reply_markup=remove_keyboard())
    await message.answer("Выберите способ оплаты:", reply_markup=payment_keyboard())


@router.callback_query(CheckoutStates.waiting_payment, PaymentCallback.filter())
async def process_payment(
    callback: CallbackQuery, callback_data: PaymentCallback, state: FSMContext, session: AsyncSession, db_user: User
) -> None:
    """Сохраняет способ оплаты и показывает подтверждение заказа."""
    await state.update_data(payment_method=PAYMENT_METHODS[callback_data.method])
    await state.set_state(CheckoutStates.confirm)

    data = await state.get_data()
    try:
        items = await get_cart_items(session, db_user.id)
    except Exception:
        logger.exception("Ошибка получения корзины при подтверждении заказа для %s", db_user.id)
        await callback.answer("Не удалось загрузить корзину", show_alert=True)
        return

    if not items:
        await callback.message.edit_text("Корзина пуста, оформление отменено.")
        await state.clear()
        await callback.answer()
        return

    lines = ["Проверьте заказ:\n"]
    for item in items:
        subtotal = float(item.product.price) * item.quantity
        lines.append(f"• {item.product.name} × {item.quantity} = {subtotal:.2f} ₽")
    lines.append(f"\nАдрес: {data['address']}")
    lines.append(f"Телефон: {data['phone']}")
    lines.append(f"Оплата: {data['payment_method']}")
    lines.append(f"\nИтого: {cart_total(items):.2f} ₽")

    await callback.message.edit_text("\n".join(lines), reply_markup=confirm_keyboard())
    await callback.answer()


@router.callback_query(CheckoutStates.confirm, ConfirmCallback.filter(F.action == "no"))
async def cancel_checkout(callback: CallbackQuery, state: FSMContext) -> None:
    """Отменяет оформление заказа."""
    await state.clear()
    await callback.message.edit_text("Оформление заказа отменено.", reply_markup=main_menu_keyboard())
    await callback.answer()


@router.callback_query(CheckoutStates.confirm, ConfirmCallback.filter(F.action == "yes"))
async def confirm_checkout(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, db_user: User, bot: Bot
) -> None:
    """Создаёт заказ, очищает корзину и уведомляет админов."""
    data = await state.get_data()
    try:
        items = await get_cart_items(session, db_user.id)
        if not items:
            await callback.message.edit_text("Корзина пуста, оформление отменено.")
            await state.clear()
            await callback.answer()
            return

        order = await create_order(
            session,
            user_id=db_user.id,
            delivery_address=data["address"],
            phone=data["phone"],
            payment_method=data["payment_method"],
            items=items,
        )
        await update_user_contact(session, db_user.id, data["phone"])
        await clear_cart(session, db_user.id)
        admins = await get_all_admins(session)
    except Exception:
        logger.exception("Ошибка оформления заказа для пользователя %s", db_user.id)
        await callback.answer("Не удалось оформить заказ, попробуйте позже", show_alert=True)
        return

    await state.clear()
    await callback.message.edit_text(
        f"Заказ #{order.id} оформлен! Мы свяжемся с вами для подтверждения. Спасибо за заказ! 🎉",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer()

    notification = (
        f"🆕 Новый заказ #{order.id}\n"
        f"Клиент: {db_user.full_name} (id {db_user.telegram_id})\n"
        f"Телефон: {order.phone}\n"
        f"Адрес: {order.delivery_address}\n"
        f"Оплата: {order.payment_method}\n"
        f"Сумма: {order.total_price} ₽"
    )
    for admin in admins:
        try:
            await bot.send_message(admin.telegram_id, notification)
        except Exception:
            logger.warning("Не удалось отправить уведомление админу %s", admin.telegram_id)
