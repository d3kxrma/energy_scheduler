import asyncio
import logging
import sys
from datetime import datetime
from pathlib import Path
from time import perf_counter

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import Message
from aiogram.types.link_preview_options import LinkPreviewOptions
from apscheduler.schedulers.asyncio import AsyncIOScheduler

sys.path.append(str(Path(__file__).parent.parent))

from base.general import General
from services.scheduler_scraper import SchedulerScraper


class SchedulerChecker(General):
    def __init__(self, bot: Bot):
        super().__init__(logger_name="scheduler_checker")
        self.bot = bot
        self.scraper = SchedulerScraper()

        self.check_timeout = 180
        self.check_attempts = 2

        self.lpo = LinkPreviewOptions(is_disabled=True)
        self.last_schedule_id = None
        self.last_schedule_title = None

    async def load(self):
        last_schedule = await self.pgdb.get_last_schedule()
        if not last_schedule:
            self.logger.warning("No last schedule found.")
        else:
            self.last_schedule_id = last_schedule["news_id"]
            self.last_schedule_title = last_schedule["title"]

            self.logger.info("Loaded last schedule: ID=%s, Title=%s", self.last_schedule_id, self.last_schedule_title)

    def chunk_list(self, lst, size):
        for i in range(0, len(lst), size):
            yield lst[i:i + size]

    async def send_messages(self, coroutines: list):
        temp_list: list[Message] = []
        total = len(coroutines)
        start = perf_counter()

        for chunk_number, chunk in enumerate(self.chunk_list(coroutines, 25), start=1):
            s = perf_counter()

            results = await asyncio.gather(*chunk, return_exceptions=True)
            failures = []

            for result in results:
                if isinstance(result, Exception):
                    failures.append(result)
                    
                    if isinstance(result, TelegramForbiddenError):
                        user_id = getattr(result.method, 'chat_id', None)
                        if user_id:
                            await self.pgdb.set_bot_blocked(chat_id=user_id)

            temp_list.extend(results)

            if failures:
                self.logger.error(
                    "Message batch %s finished with %s failures: %s",
                    chunk_number,
                    len(failures),
                    ', '.join(type(error).__name__ for error in failures),
                )

            delay = max(0, 1.1 - (perf_counter() - s))
            await asyncio.sleep(delay)

        sent_messages = {x.chat.id: x.message_id for x in temp_list if isinstance(x, Message)}
        self.logger.info("Messages sent: %s/%s in %.1fs", len(sent_messages), total, perf_counter() - start)
        return sent_messages

    async def find_new_schedule(self):
        news = await self.scraper.fetch_news(return_latest=True)    
        if not news:
            self.logger.warning("No schedule articles found on the news page.")
            return None

        article = news[0]
        if (article.get("id") == self.last_schedule_id) and (article.get("title") == self.last_schedule_title):
            return None

        self.logger.info("New article: id=%s title=%r published_at=%s url=%s", article.get("id"), article.get("title"), article.get("date"), article.get("url"))
        schedule = await self.scraper.get_schedule(article.get("url"))
        return article, schedule

    async def check_scheduler(self):
        start = perf_counter()
        try:
            for attempt in range(self.check_attempts):
                try:
                    result = await asyncio.wait_for(self.find_new_schedule(), timeout=self.check_timeout)
                    break
                except TimeoutError:
                    self.logger.error("Schedule check timed out after %ss (attempt %s/%s).", self.check_timeout, attempt + 1, self.check_attempts)
            else:
                self.logger.error("Schedule check failed: all %s attempts timed out.", self.check_attempts)
                return

            if result is None:
                self.logger.info("No new schedule: last id=%s (%.1fs)", self.last_schedule_id, perf_counter() - start)
                return

            article, schedule = result
            article_id = article.get("id")
            article_title = article.get("title")

            users = await self.pgdb.get_users_grouped_by_queue()

            msgs_to_send = []
            missing_queues = []

            for queue, chat_ids in users.items():
                if schedule:
                    status, queue_schedule = await self.scraper.prettify(schedule, queue)
                    if status:
                        msg = f"<a href=\"{article.get('url')}\"><b>{article.get('title')}</b></a>\nЧерга <b>№{queue}</b>\n\n{queue_schedule}\n\nКількість годин без світла: <b>{schedule[queue]['total']}</b>"
                    else:
                        missing_queues.append(queue)
                        msg = f"<a href=\"{article.get('url')}\"><b>{article.get('title')}</b></a>\nЧерга <b>№{queue}</b>\n\n{queue_schedule}"
                else:
                    msg = f"<a href=\"{article.get('url')}\"><b>{article.get('title')}</b></a>\n\nНеможливо прочитати розклад."

                msgs_to_send.extend([self.bot.send_message(user_id, msg, link_preview_options=self.lpo) for user_id in chat_ids])

            self.logger.info("Prepared %s messages for %s queues; schedule available=%s; queues without schedule: %s", len(msgs_to_send), len(users), bool(schedule), missing_queues)
            sent_messages = await self.send_messages(msgs_to_send)

            saved = await self.pgdb.save_schedule(article_id, article_title, article.get("date"), schedule, sent_messages, article.get("url"))

            self.last_schedule_id = article_id
            self.last_schedule_title = article_title
            self.logger.info("New schedule processed: id=%s saved=%s total time %.1fs", article_id, saved, perf_counter() - start)
        except Exception:
            self.logger.exception("Unhandled error while checking the schedule.")
            raise
        
    async def test_models(self):
        results = await self.scraper.test_models()
        self.logger.info("AI model validation results: %s", results)
        
        if not all(results.values()):
            self.logger.error("Some AI models failed validation: %s", {model: status for model, status in results.items() if not status})
            admins = await self.pgdb.get_all_admins()
            for admin_id in admins:
                await self.bot.send_message(admin_id, f"<b>Увага!</b>\n Такі моделі не пройшли перевірку: {', '.join([model for model, status in results.items() if not status])}")
        
    async def run(self):
        await self.load()

        aps_logger = logging.getLogger("apscheduler")
        aps_logger.setLevel(logging.WARNING)
        for handler in self.logger.handlers:
            aps_logger.addHandler(handler)

        scheduler = AsyncIOScheduler()
        scheduler.add_job(self.check_scheduler, 'interval', minutes=2, next_run_time=datetime.now())
        # scheduler.add_job(self.test_models, 'cron', hour=1, minute=0)
        scheduler.start()

        self.logger.info("Scheduler checker started; checks will run every 2 minutes.")