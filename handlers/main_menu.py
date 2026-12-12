import sys
from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.types.link_preview_options import LinkPreviewOptions

from keyboards.main_menu import (
    get_additional_features_keyboard,
    get_main_menu_keyboard,
    get_subscription_keyboard,
)

sys.path.append(str(Path(__file__).parent.parent))

from base.general import General

router = Router()
general = General(logger_name="main_menu")

@router.message(Command("start"))
async def start(message: Message):
    general.logger.info("Bot started for chat_id=%s, username=%s", message.chat.id, message.from_user.username)
    
    # await general.pgdb.set_bot_unblocked(chat_id=message.chat.id)
    
    await message.answer("Привіт! Я бот, який допомагає вам стежити за графіками відключення електроенергії. Зверніть увагу, що в моїй роботі можуть траплятися помилки. Якщо ви помітите критичну помилку, будь ласка, повідомте про це @d3kxrma. Дякую за розуміння!", reply_markup=get_main_menu_keyboard())

@router.message(F.text == "📝 Довідка 📝")
async def cmd_help(message: Message):
    lpo = LinkPreviewOptions(is_disabled=True)
    await message.answer("Цей бот створений спеціально для відстеження графіків погодинних відключень. Він автоматично отримує інформацію із сайту <a href='https://www.cherkasyoblenergo.com/'>ПАТ 'Черкасиобленерго'</a>. Бот розроблений з ініціативи автора і <b>не має жодного відношення до ПАТ 'Черкасиобленерго'</b>. У роботі бота можуть траплятися помилки. Якщо ви виявили <b>критичну помилку</b>, будь ласка, повідомте про це розробнику: @d3kxrma.", link_preview_options=lpo)

@router.message(F.text == "⚡ Відключення світла ⚡")
async def cmd_schedule(message: Message):
    queues = await general.pgdb.get_user_subscriptions(chat_id=message.chat.id)

    if queues is False:
        general.logger.error("Failed to load user subscriptions for chat_id=%s", message.chat.id)
        await message.answer("Виникла помилка при отриманні ваших підписок. Будь ласка, спробуйте ще раз пізніше.")
        return

    is_subscribed = bool(queues)
    is_subscription_full = len(queues) >= len(general.config.queues)
    await message.answer("Оберіть дію:", reply_markup=get_subscription_keyboard(is_subscribed=is_subscribed, is_subscription_full=is_subscription_full))

@router.message(F.text == "➕ Додаткові функції ➕")
async def cmd_experimental(message: Message):
    await message.answer("Оберіть дію:", reply_markup=get_additional_features_keyboard())

@router.message(F.text == "🔙 В головне меню 🔙")
async def cmd_back(message: Message):
    await message.answer("Головне меню:", reply_markup=get_main_menu_keyboard())

@router.message(F.text == "Скасувати")
async def process_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Дію скасовано!", reply_markup=get_main_menu_keyboard())