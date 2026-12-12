from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def get_queue_select_keyboard(queues: list, callback_prefix: str) -> InlineKeyboardMarkup | None:
    if not queues:
        return None

    builder = InlineKeyboardBuilder()
    
    for queue in queues:
        builder.button(text=queue, callback_data=f"{callback_prefix}_{queue}")
    builder.adjust(2)
    
    builder.row(InlineKeyboardButton(text="Скасувати", callback_data="cancel"))
    
    return builder.as_markup()