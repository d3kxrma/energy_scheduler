import sys
from pathlib import Path

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

sys.path.append(str(Path(__file__).parent.parent))

from base.general import General
from keyboards.main_menu import get_main_menu_keyboard
from keyboards.queue_fetcher import get_queue_fetcher_keyboard
from services.scheduler_scraper import SchedulerScraper

router = Router()
general = General(logger_name="queue_fetcher")

class FindQueue(StatesGroup):
    abon_ls = State()

@router.message(F.text == "🔎 Дізнатись номер черги 🔍")
async def cmd_queue(message: Message, state: FSMContext):
    await state.set_state(FindQueue.abon_ls)

    await message.answer("Введіть номер абонентського рахунку:", reply_markup=get_queue_fetcher_keyboard())

@router.message(FindQueue.abon_ls)
async def process_abon_ls(message: Message, state: FSMContext):
    abon_ls = message.text

    if not abon_ls.startswith("71"):
        await message.answer("Номер абонентського рахунку повинен починатися з 71!")
        return
    if not abon_ls.isdigit():
        await message.answer("Номер абонентського рахунку повинен містити лише цифри!")
        return

    msg = await message.answer("Зачекайте, будь ласка...")

    scraper = SchedulerScraper()
    queue = await scraper.get_queue_number(int(abon_ls))

    await state.clear()
    await msg.delete()
    if queue:
        await message.answer(f"<b>{queue}</b>", reply_markup=get_main_menu_keyboard())
    else:
        general.logger.warning("Queue lookup failed for account %s", abon_ls)
        await message.answer("Чергу не знайдено!", reply_markup=get_main_menu_keyboard())