import sys
from pathlib import Path

from aiogram import F, Router
from aiogram.types import CallbackQuery

sys.path.append(str(Path(__file__).parent.parent))

from base.general import General
from keyboards.main_menu import get_main_menu_keyboard

router = Router()
general = General(logger_name="energy_schedule")

@router.callback_query(F.data.startswith("queue_sub_"))
async def queue_subscribe_callback(callback_query: CallbackQuery):
    queue_name = callback_query.data.split("queue_sub_")[1]
    chat_id = callback_query.from_user.id
    username = callback_query.from_user.username
    
    result = await general.pgdb.add_user_subscription(chat_id=chat_id, username=username, queue_name=queue_name)

    await callback_query.message.delete()

    if result is False:
        general.logger.error("Failed to subscribe chat_id=%s to queue=%s", chat_id, queue_name)
        await callback_query.message.answer("Виникла помилка при підписці на чергу. Будь ласка, спробуйте ще раз пізніше.", reply_markup=get_main_menu_keyboard())
    else:
        await callback_query.message.answer(f"Ви успішно підписалися на чергу: {queue_name}", reply_markup=get_main_menu_keyboard())

@router.callback_query(F.data.startswith("queue_unsub_"))
async def queue_unsubscribe_callback(callback_query: CallbackQuery):
    queue_name = callback_query.data.split("queue_unsub_")[1]
    chat_id = callback_query.from_user.id
    username = callback_query.from_user.username

    result = await general.pgdb.remove_user_subscription(chat_id=chat_id, username=username, queue_name=queue_name)

    await callback_query.message.delete()

    if result is False:
        general.logger.error("Failed to unsubscribe chat_id=%s from queue=%s", chat_id, queue_name)
        await callback_query.message.answer("Виникла помилка при відписці від черги. Будь ласка, спробуйте ще раз пізніше.", reply_markup=get_main_menu_keyboard())
    else:
        await callback_query.message.answer(f"Ви успішно відписалися від черги: {queue_name}", reply_markup=get_main_menu_keyboard())

@router.callback_query(F.data == "cancel")
async def queue_cancel_callback(callback_query: CallbackQuery):
    await callback_query.message.delete()
    await callback_query.message.answer("Дію скасовано.", reply_markup=get_main_menu_keyboard())