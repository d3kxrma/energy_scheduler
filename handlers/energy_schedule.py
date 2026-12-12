import sys
from pathlib import Path

from aiogram import F, Router
from aiogram.types import Message

sys.path.append(str(Path(__file__).parent.parent))

from base.general import General
from keyboards.schedule import get_queue_select_keyboard

router = Router()
general = General(logger_name="energy_schedule")

@router.message(F.text == "🔔 Підписатися на оновлення 🔔")
async def subscribe(message: Message):
    queues = await general.pgdb.get_user_subscriptions(chat_id=message.chat.id)

    if queues is False:
        general.logger.error("Failed to load subscriptions for subscribe menu, chat_id=%s", message.chat.id)
        await message.answer("Виникла помилка при отриманні ваших підписок. Будь ласка, спробуйте ще раз пізніше.")
        return

    queues_to_show = [queue for queue in general.config.queues if queue not in queues]

    keyboard = get_queue_select_keyboard(queues_to_show, "queue_sub")
    if keyboard is False:
        await message.answer("Ви вже підписані на всі доступні черги.")
        return

    await message.answer("Оберіть чергу для підписки:", reply_markup=keyboard)

@router.message(F.text == "🔕 Відписатися від оновлень 🔕")
async def unsubscribe(message: Message):
    queues = await general.pgdb.get_user_subscriptions(chat_id=message.chat.id)

    if queues is False:
        general.logger.error("Failed to load subscriptions for unsubscribe menu, chat_id=%s", message.chat.id)
        await message.answer("Виникла помилка при отриманні ваших підписок. Будь ласка, спробуйте ще раз пізніше.")
        return

    if not queues:
        await message.answer("Ви не підписані на жодну чергу.")
        return

    keyboard = get_queue_select_keyboard(queues, "queue_unsub")
    await message.answer("Оберіть чергу для відписки:", reply_markup=keyboard)

@router.message(F.text == "📄 Переглянути підписки 📄")
async def view_subscriptions(message: Message):
    queues = await general.pgdb.get_user_subscriptions(chat_id=message.chat.id)

    if queues is False:
        general.logger.error("Failed to load subscriptions for view request, chat_id=%s", message.chat.id)
        await message.answer("Виникла помилка при отриманні ваших підписок. Будь ласка, спробуйте ще раз пізніше.")
        return

    if not queues:
        general.logger.info("User chat_id=%s has no subscriptions to view", message.chat.id)
        await message.answer("Ви не підписані на жодну чергу.")
        return

    subscriptions = "\n".join(queues)
    await message.answer(f"Ваші підписки:<b>\n{subscriptions}</b>")