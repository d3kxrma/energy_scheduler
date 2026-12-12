from aiogram.types import ReplyKeyboardMarkup
from aiogram.utils.keyboard import ReplyKeyboardBuilder


def get_queue_fetcher_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text="Скасувати")
    
    builder.adjust(1)
    
    return builder.as_markup(resize_keyboard=True)
