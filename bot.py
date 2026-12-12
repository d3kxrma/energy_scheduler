import asyncio
import sys
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.bot import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums.parse_mode import ParseMode

sys.path.append(str(Path(__file__).parent.parent))

from base.general import General
from handlers import (
    admin,
    chat_member,
    energy_schedule,
    energy_schedule_callbacks,
    main_menu,
    queue_fetcher,
    schedule_viewer,
)
from middlewares import admin_middleware
from services.scheduler_checker import SchedulerChecker


async def main():
    general = General(logger_name="bot")
    await general.async_setup()
    
    session = AiohttpSession(proxy=general.config.proxy)
    properties = DefaultBotProperties(parse_mode=ParseMode.HTML)
    
    bot = Bot(token=general.config.bot_token, default=properties, session=session)
    dp = Dispatcher()

    admin.router.message.middleware(admin_middleware.AdminMiddleware())
    
    dp.include_router(main_menu.router)
    dp.include_router(energy_schedule.router)
    dp.include_router(energy_schedule_callbacks.router)
    dp.include_router(queue_fetcher.router)
    dp.include_router(schedule_viewer.router)
    dp.include_router(admin.router)
    dp.include_router(chat_member.router)

    scheduler_checker = SchedulerChecker(bot)
    await scheduler_checker.run()

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())