from aiogram.types import ReplyKeyboardMarkup
from aiogram.utils.keyboard import KeyboardButton, ReplyKeyboardBuilder


def get_schedule_fetcher_keyboard(titles: list[str]) -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    
    for i, title in enumerate(titles, start=1):
        builder.button(text=f"{i}. {title}")
        
    builder.button(text="Скасувати")

    builder.adjust(1)
    
    return builder.as_markup(resize_keyboard=True)

def get_queue_select_keyboard(queues: list) -> ReplyKeyboardMarkup | None:
    if not queues:
        return None

    builder = ReplyKeyboardBuilder()
    
    for queue in queues:
        builder.button(text=queue)
    builder.adjust(2)
    
    builder.row(KeyboardButton(text="Скасувати"))
    
    return builder.as_markup()