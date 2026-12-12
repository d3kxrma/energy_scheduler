import asyncio
import sys
from pathlib import Path
from time import perf_counter

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from aiogram.types.link_preview_options import LinkPreviewOptions

sys.path.append(str(Path(__file__).parent.parent))

from base.general import General
from keyboards.admin import get_spam_keyboard
from keyboards.main_menu import get_main_menu_keyboard
from services.scheduler_scraper import SchedulerScraper

router = Router()
general = General(logger_name="admin_handler")
scraper = SchedulerScraper()

@router.message(Command("spam"))
async def cmd_spam(message: Message):
    text = message.text.replace("/spam ", "").strip()
    general.logger.info("Admin spam command received from chat_id=%s: message_length=%s", message.chat.id, len(text))

    await message.answer(text, reply_markup=get_spam_keyboard(), link_preview=LinkPreviewOptions(is_disabled=True))

@router.callback_query(F.data.startswith("spam"))
async def callbacks_num(callback: CallbackQuery):
    general.logger.info("Processing spam callback from chat_id=%s with data=%s", callback.message.chat.id, callback.data)
    await callback.message.edit_reply_markup(None)

    if callback.data == "spam_no":
        general.logger.info("Spam action cancelled by admin chat_id=%s", callback.message.chat.id)
        await callback.message.answer("Дію скасовано.", reply_markup=get_main_menu_keyboard())
        return

    kb = get_main_menu_keyboard() if callback.data == "spam_menu" else None

    users = await general.pgdb.get_all_users()
    general.logger.info("Broadcasting spam to %s users; mode=%s", len(users), "menu" if kb else "plain")

    msgs_to_send = [callback.bot.send_message(chat_id=user, text=callback.message.text, reply_markup=kb, link_preview_options=LinkPreviewOptions(is_disabled=True)) for user in users]
    start = perf_counter()
    sent_results = await send_messages(msgs_to_send)
    elapsed = perf_counter() - start
    general.logger.info("Spam broadcast completed: sent=%s users in %.2f seconds", len(users), elapsed)
    await callback.message.answer(f"Повідомлення надіслано {len(users)} користувачам за {elapsed:.2f} секунд.", reply_markup=get_main_menu_keyboard())
    return sent_results

@router.message(Command("send"))
async def cmd_send(message: Message):
    url = message.text.replace("/send ", "").strip()
    general.logger.info("Schedule send command received by chat_id=%s for URL=%s", message.chat.id, url)

    try:
        news_info = await scraper.fetch_news(fetch_url=url)
    except Exception as e:
        general.logger.error("Error while scraping schedule for URL=%s from chat_id=%s: %s", url, message.chat.id, e)
        await message.answer("Помилка при отриманні розкладу. Перевірте посилання та спробуйте ще раз.", reply_markup=get_main_menu_keyboard())
        return

    if not news_info:
        general.logger.warning("No news info returned for send command from chat_id=%s, URL=%s", message.chat.id, url)
        await message.answer("Не вдалося отримати розклад. Перевірте посилання та спробуйте ще раз.", reply_markup=get_main_menu_keyboard())
        return

    try:
        schedule = await scraper.get_schedule(news_info[0]['url'])
    except Exception as e:
        general.logger.error("Error while scraping schedule details for URL=%s: %s", news_info[0].get('url'), e)
        await message.answer("Помилка при отриманні деталей розкладу. Перевірте посилання та спробуйте ще раз.", reply_markup=get_main_menu_keyboard())
        return

    if not schedule:
        general.logger.warning("Schedule details were empty for URL=%s", news_info[0].get('url'))
        await message.answer("Не вдалося отримати деталі розкладу. Перевірте посилання та спробуйте ще раз.", reply_markup=get_main_menu_keyboard())
        return

    users = await general.pgdb.get_users_grouped_by_queue()
    total_users = sum(len(chat_ids) for chat_ids in users.values())
    general.logger.info("Loaded %s users across %s queues for schedule broadcast.", total_users, len(users))

    msgs_to_send = []
    lpo = LinkPreviewOptions(is_disabled=True)
    for queue, chat_ids in users.items():
        general.logger.info("Preparing messages for queue %s: %s users.", queue, len(chat_ids))
        if schedule:
            status, queue_schedule = await scraper.prettify(schedule, queue)
            if status:
                msg = f"<a href=\"{news_info[0].get('url')}\"><b>{news_info[0].get('title')}</b></a>\nЧерга <b>№{queue}</b>\n\n{queue_schedule}\n\nКількість годин без світла: <b>{schedule[queue]['total']}</b>"
            else:
                msg = f"<a href=\"{news_info[0].get('url')}\"><b>{news_info[0].get('title')}</b></a>\nЧерга <b>№{queue}</b>\n\n{queue_schedule}"
        else:
            msg = f"<a href=\"{news_info[0].get('url')}\"><b>{news_info[0].get('title')}</b></a>\n\nНеможливо прочитати розклад."

        msgs_to_send.extend([message.bot.send_message(user_id, msg, link_preview_options=lpo) for user_id in chat_ids])

    general.logger.info("Prepared %s outgoing messages for schedule broadcast.", len(msgs_to_send))
    start = perf_counter()
    sent_results = await send_messages(msgs_to_send)
    elapsed = perf_counter() - start
    general.logger.info("Schedule broadcast completed for %s recipients in %.2f seconds.", len(msgs_to_send), elapsed)
    await message.answer(f"Повідомлення надіслано {len(users)} користувачам за {elapsed:.2f} секунд.", reply_markup=get_main_menu_keyboard())
    return sent_results

@router.message(Command("stats"))
async def cmd_stats(message: Message):
    general.logger.info("Statistics command received from chat_id=%s", message.chat.id)
    stats = await general.pgdb.get_statistics()

    text = (
        "📊 <b>Статистика бота</b>\n\n"
        f"👤 <b>Користувачів:</b> {stats['total_users']}\n"
        f"🔔 <b>Всього підписок на черги:</b> {stats['total_subscriptions']}\n"
        f"📅 <b>Збережених розкладів:</b> {stats['total_schedules']}"
    )

    general.logger.info("Statistics retrieved for chat_id=%s: %s", message.chat.id, dict(stats))
    await message.answer(text)

@router.message(Command("admin"))
async def cmd_help(message: Message):
    general.logger.info("Help command received from chat_id=%s", message.chat.id)
    text = "<b>Доступні команди:</b>\n\n" \
           "/spam текст - Надіслати повідомлення всім користувачам бота.\n" \
           "/send посилання - Надіслати розклад за посиланням всім користувачам бота.\n" \
           "/stats - Показати статистику бота.\n" \
           "/admin - Показати це повідомлення з доступними командами."
    await message.answer(text)

@router.message(Command("op"))
async def cmd_op(message: Message):
    user_id_text = message.text.replace("/op ", "").strip()
    general.logger.info("Admin promotion request received from chat_id=%s for target_id=%s", message.chat.id, user_id_text)
    if not user_id_text.isdigit():
        general.logger.warning("Invalid admin promotion target format from chat_id=%s: %s", message.chat.id, user_id_text)
        await message.answer("Невірний формат ID користувача. Використовуйте числовий ID.")
        return

    user_id = int(user_id_text)
    existing_admins = await general.pgdb.get_all_admins()

    if user_id in existing_admins:
        general.logger.warning("Admin promotion denied: user_id=%s already admin", user_id)
        await message.answer(f"Користувач з ID {user_id} вже є адміністратором.")
        return

    try:
        chat = await message.bot.get_chat(user_id)
    except Exception as e:
        general.logger.error("Failed to fetch chat info for admin promotion target_id=%s: %s", user_id, e)
        await message.answer(f"Не вдалося отримати інформацію про користувача з ID {user_id}.")
        return

    result = await general.pgdb.add_admin(user_id, chat.username)
    general.logger.info("Admin promotion result for user_id=%s: %s", user_id, result)
    await message.answer(f"Користувач {chat.full_name} (@{chat.username}) доданий як адміністратор.")
    await message.bot.send_message(user_id, "Ви були додані як адміністратор бота. Використовуйте команду /admin для перегляду доступних команд.")

@router.message(Command("deop"))
async def cmd_deop(message: Message):
    user_id_text = message.text.replace("/deop ", "").strip()
    general.logger.info("Admin demotion request received from chat_id=%s for target_id=%s", message.chat.id, user_id_text)
    if not user_id_text.isdigit():
        general.logger.warning("Invalid admin demotion target format from chat_id=%s: %s", message.chat.id, user_id_text)
        await message.answer("Невірний формат ID користувача. Використовуйте числовий ID.")
        return

    user_id = int(user_id_text)
    existing_admins = await general.pgdb.get_all_admins()

    if user_id not in existing_admins:
        general.logger.warning("Admin demotion denied: user_id=%s is not an admin", user_id)
        await message.answer(f"Користувач з ID {user_id} не є адміністратором.")
        return

    result = await general.pgdb.remove_admin(user_id)
    general.logger.info("Admin demotion result for user_id=%s: %s", user_id, result)
    await message.answer(f"Користувач з ID {user_id} видалений з адміністраторів.")
    await message.bot.send_message(user_id, "Ви більше не є адміністратором бота.")

def chunk_list(lst, size):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]

async def send_messages(coroutines: list):
    temp_list: list[Message] = []

    for chunk_index, chunk in enumerate(chunk_list(coroutines, 25), start=1):
        s = perf_counter()
        general.logger.info("Sending message batch %s/%s with %s messages", chunk_index, (len(coroutines) + 24) // 25, len(chunk))

        batch_results = await asyncio.gather(*chunk, return_exceptions=True)
        temp_list.extend(batch_results)

        elapsed = perf_counter() - s
        general.logger.info("Batch %s completed in %.2f seconds; successful=%s, failed=%s", chunk_index, elapsed, sum(1 for item in batch_results if not isinstance(item, Exception)), sum(1 for item in batch_results if isinstance(item, Exception)))
        await asyncio.sleep(max(0.0, 1.1 - elapsed))

    general.logger.info("Total message batch sending completed: %s messages processed", len(temp_list))
    return temp_list
        
