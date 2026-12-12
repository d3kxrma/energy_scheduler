import sys
from pathlib import Path

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from aiogram.types.link_preview_options import LinkPreviewOptions

sys.path.append(str(Path(__file__).parent.parent))

from base.general import General
from keyboards.main_menu import get_main_menu_keyboard
from keyboards.viewer import get_queue_select_keyboard, get_schedule_fetcher_keyboard

router = Router()
general = General(logger_name="schedule_viewer")

class ViewSchedule(StatesGroup):
    selected_schedule = State()
    queue_number = State()

    titles = State()

@router.message(F.text == "📅 Переглянути розклад 📅")
async def cmd_queue(message: Message, state: FSMContext):
    await state.set_state(ViewSchedule.selected_schedule)

    titles = await general.pgdb.get_last_schedules(limit=3)
    await state.update_data(titles=titles)

    keyboard = get_schedule_fetcher_keyboard([title['title'] for title in titles])
    await message.answer("Оберіть розклад для перегляду:", reply_markup=keyboard)

@router.message(ViewSchedule.selected_schedule)
async def process_schedule_title(message: Message, state: FSMContext):
    selected_title = message.text.strip()

    data = await state.get_data()
    titles = data.get('titles', [])

    if selected_title == "":
        await message.answer("Будь ласка, оберіть розклад із запропонованого списку.")
        return

    try:
        num, title = selected_title.split(".", 1)
    except ValueError:
        general.logger.warning("Malformed schedule title selection for chat_id=%s: %s", message.chat.id, selected_title)
        await message.answer("Будь ласка, оберіть розклад із запропонованого списку.")
        return

    if title.strip() not in [title['title'] for title in titles]:
        general.logger.warning("Selected title not found in available schedules for chat_id=%s: %s", message.chat.id, selected_title)
        await message.answer("Будь ласка, оберіть розклад із запропонованого списку.")
        return
    try:
        schedule: dict = titles[int(num) - 1]
    except (ValueError, IndexError):
        general.logger.error("Failed to resolve selected schedule index for chat_id=%s: %s", message.chat.id, selected_title)
        await message.answer("Виникла помилка при обробці вибору розкладу. Будь ласка, спробуйте ще раз.", reply_markup=get_main_menu_keyboard())
        await state.clear()
        return

    if not schedule:
        general.logger.error("Empty schedule object selected for chat_id=%s", message.chat.id)
        await message.answer("Виникла помилка при отриманні розкладу. Будь ласка, спробуйте ще раз.", reply_markup=get_main_menu_keyboard())
        await state.clear()
        return

    await state.update_data(selected_schedule=schedule)
    queues = list(schedule.get("schedule", {}).keys())

    if not queues:
        general.logger.warning("Schedule has no queues for chat_id=%s: %s", message.chat.id, schedule.get('title'))
        await message.answer("Для цього розкладу немає доступних черг.")
        await state.clear()
        return

    keyboard = get_queue_select_keyboard(queues)

    await state.set_state(ViewSchedule.queue_number)
    await message.answer("Оберіть чергу для перегляду:", reply_markup=keyboard)

@router.message(ViewSchedule.queue_number)
async def process_queue_selection(message: Message, state: FSMContext):
    selected_queue = message.text.strip()

    data = await state.get_data()
    schedule = data.get('selected_schedule', {})

    if not schedule:
        general.logger.error("Missing selected schedule while processing queue choice for chat_id=%s", message.chat.id)
        await message.answer("Виникла помилка при отриманні розкладу. Будь ласка, спробуйте ще раз.", reply_markup=get_main_menu_keyboard())
        await state.clear()
        return

    queues = list(schedule.get("schedule", {}).keys())

    if selected_queue not in queues:
        general.logger.warning("Invalid queue selection for chat_id=%s: %s not in %s", message.chat.id, selected_queue, queues)
        await message.answer("Будь ласка, оберіть чергу із запропонованого списку.")
        return

    queue_schedule = schedule["schedule"].get(selected_queue, {})

    if not queue_schedule:
        general.logger.warning("No schedule data for selected queue %s in chat_id=%s", selected_queue, message.chat.id)
        await message.answer("Для цієї черги немає доступного розкладу.")
        await state.clear()
        return

    off_times = queue_schedule.get("off_time", [])
    total_time = queue_schedule.get("total", "0:00")

    off_times_str = "\n".join(off_times) if off_times else "Немає відключень"

    msg = f"<a href=\"{schedule.get('url')}\"><b>{schedule.get('title')}</b></a>\nЧерга <b>№{selected_queue}</b>\n\n{off_times_str}\n\nКількість годин без світла: <b>{total_time}</b>"

    await message.answer(msg, reply_markup=get_main_menu_keyboard(), link_preview_options=LinkPreviewOptions(is_disabled=True))
    await state.clear()