from aiogram.types import ReplyKeyboardMarkup
from aiogram.utils.keyboard import ReplyKeyboardBuilder


def get_main_menu_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text="⚡ Відключення світла ⚡")
    builder.button(text="➕ Додаткові функції ➕")
    builder.button(text="📝 Довідка 📝")
    
    builder.adjust(1)
    
    return builder.as_markup(resize_keyboard=True)

def get_additional_features_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text="🔎 Дізнатись номер черги 🔍")
    builder.button(text="📅 Переглянути розклад 📅")
    builder.button(text="🔙 В головне меню 🔙")
    
    builder.adjust(1)
    
    return builder.as_markup(resize_keyboard=True)


def get_subscription_keyboard(is_subscribed: bool, is_subscription_full: bool) -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    if not is_subscription_full:
        builder.button(text="🔔 Підписатися на оновлення 🔔")
    
    if is_subscribed:
        builder.button(text="🔕 Відписатися від оновлень 🔕")
        builder.button(text="📄 Переглянути підписки 📄")
        
    builder.button(text="🔙 В головне меню 🔙")
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)