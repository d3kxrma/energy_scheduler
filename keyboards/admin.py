from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def get_spam_keyboard() -> InlineKeyboardMarkup | None:

    builder = InlineKeyboardBuilder()
    builder.button(text="Надіслати", callback_data="spam_yes")
    builder.button(text="Надіслати з головним меню", callback_data="spam_menu")
    builder.adjust(2)
    
    builder.row(InlineKeyboardButton(text="Скасувати", callback_data="spam_no"))
    
    return builder.as_markup()