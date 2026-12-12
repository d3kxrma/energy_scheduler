import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import asyncpg


class PGDB:
    _pool: asyncpg.Pool | None = None

    def __init__(self, logger: logging.Logger):
        self.logger = logger

    @classmethod
    async def init_pool(cls, host: str, port: int, user: str, password: str, database: str):
        if cls._pool is None:
            dsn = f"postgresql://{user}:{password}@{host}:{port}/{database}"
            cls._pool = await asyncpg.create_pool(
                dsn=dsn,
                min_size=1,
                max_size=10
            )

    @classmethod
    async def close_pool(cls):
        if cls._pool:
            await cls._pool.close()
            cls._pool = None

    @asynccontextmanager
    async def get_connection(self) -> AsyncIterator[asyncpg.Connection]:
        if self._pool is None:
            self.logger.error("Database connection pool is not initialized. Call 'init_pool' first.")
            raise RuntimeError("Database connection pool is not initialized. Call 'init_pool' first.")

        async with self._pool.acquire() as connection:
            self.logger.debug("Acquired PostgreSQL connection from pool")
            yield connection

    async def get_user_subscriptions(self, chat_id: int):
        async with self.get_connection() as conn:
            query = "SELECT queues FROM users WHERE chat_id = $1"
            try:
                row = await conn.fetch(query, chat_id)
                return row[0]["queues"] if row else []
            except Exception as e:
                self.logger.error("Error fetching user subscriptions for chat_id=%s: %s", chat_id, e)
                return False

    async def add_user_subscription(self, chat_id: int, username: str, queue_name: str):
        async with self.get_connection() as conn:
            queues = await self.get_user_subscriptions(chat_id)
            if queues is False:
                return False

            if queue_name not in queues:
                queues.append(queue_name)
            else:
                self.logger.warning("Queue %s already exists for chat_id=%s", queue_name, chat_id)

            query = "INSERT INTO users (chat_id, username, queues) VALUES ($1, $2, $3) ON CONFLICT (chat_id) DO UPDATE SET queues = $3, username = $2, updated_at = NOW()"

            try:
                await conn.execute(query, chat_id, username, list(set(queues)))
                self.logger.info("Subscription added for chat_id=%s, queue=%s, total_queues=%s", chat_id, queue_name, len(queues))
                return True
            except Exception as e:
                self.logger.error("Error adding subscription for chat_id=%s, queue=%s: %s", chat_id, queue_name, e)
                return False

    async def remove_user_subscription(self, chat_id: int, username: str, queue_name: str):
        async with self.get_connection() as conn:
            queues = await self.get_user_subscriptions(chat_id)
            if queues is False:
                return False

            if queue_name in queues:
                queues.remove(queue_name)
                query = "INSERT INTO users (chat_id, username, queues) VALUES ($1, $2, $3) ON CONFLICT (chat_id) DO UPDATE SET queues = $3, username = $2, updated_at = NOW()"

                try:
                    await conn.execute(query, chat_id, username, list(set(queues)))
                    self.logger.info("Subscription removed for chat_id=%s, queue=%s, remaining_queues=%s", chat_id, queue_name, len(queues))
                    return True
                except Exception as e:
                    self.logger.error("Error removing subscription for chat_id=%s, queue=%s: %s", chat_id, queue_name, e)
                    return False
            else:
                self.logger.warning("Queue %s not found for user %s", queue_name, chat_id)
                return False

    async def get_users_grouped_by_queue(self):
        async with self.get_connection() as conn:
            query = """
                SELECT queue_name, array_agg(chat_id) AS chat_ids
                FROM users, unnest(queues) AS queue_name
                WHERE bot_blocked = FALSE
                GROUP BY queue_name;
            """
            try:
                rows = await conn.fetch(query)
                return {row['queue_name']: row['chat_ids'] for row in rows}
            except Exception as e:
                self.logger.error("Error fetching grouped users: %s", e)
                return {}

    async def get_last_schedule(self):
        async with self.get_connection() as conn:
            query = "SELECT news_id, title FROM schedule ORDER BY id DESC LIMIT 1"
            try:
                row = await conn.fetchrow(query)
                if row is not None:
                    self.logger.info("Latest schedule found: news_id=%s, title=%s", row["news_id"], row["title"])
                else:
                    self.logger.warning("No schedule entries found")
                return row
            except Exception as e:
                self.logger.error("Error fetching last schedule: %s", e)
                return None

    async def save_schedule(self, news_id: str, title: str, date: str, schedule: dict, messages: list, url: str):
        async with self.get_connection() as conn:
            query = "INSERT INTO schedule (news_id, title, published_at, schedule, messages, url) VALUES ($1, $2, $3, $4, $5, $6)"
            try:
                await conn.execute(query, news_id, title, date, json.dumps(schedule, ensure_ascii=False), json.dumps(messages, ensure_ascii=False), url)
                return True
            except Exception as e:
                self.logger.error("Error saving schedule for news_id=%s: %s", news_id, e)
                return False

    async def get_last_schedules(self, limit: int = 3):
        async with self.get_connection() as conn:
            query = "SELECT id, title, schedule, url FROM schedule ORDER BY id DESC LIMIT $1"
            try:
                rows = await conn.fetch(query, limit)
                return [{"id": row["id"], "title": row["title"], "schedule": json.loads(row["schedule"]), "url": row["url"]} for row in rows]
            except Exception as e:
                self.logger.error("Error fetching last schedules: %s", e)
                return []

    async def get_all_users(self):
        async with self.get_connection() as conn:
            query = "SELECT chat_id FROM users"
            try:
                rows = await conn.fetch(query)
                return [row["chat_id"] for row in rows]
            except Exception as e:
                self.logger.error("Error fetching all users: %s", e)
                return []

    async def get_statistics(self):
        async with self.get_connection() as conn:
            query = """
                SELECT 
                    (SELECT COUNT(*) FROM users) AS total_users,
                    (SELECT COALESCE(SUM(COALESCE(cardinality(queues), 0)), 0) FROM users) AS total_subscriptions,
                    (SELECT COUNT(*) FROM schedule) AS total_schedules;
            """
            try:
                return await conn.fetchrow(query)
            except Exception as e:
                self.logger.error("Error fetching statistics: %s", e)
                return {"total_users": 0, "total_subscriptions": 0}

    async def is_admin(self, chat_id: int):
        async with self.get_connection() as conn:
            query = "SELECT 1 FROM admins WHERE chat_id = $1"
            try:
                row = await conn.fetchrow(query, chat_id)
                is_admin = row is not None
                self.logger.info("Admin check for chat_id=%s: %s", chat_id, is_admin)
                return is_admin
            except Exception as e:
                self.logger.error("Error checking admin status for chat_id=%s: %s", chat_id, e)
                return False

    async def get_all_admins(self):
        async with self.get_connection() as conn:
            query = "SELECT chat_id FROM admins"
            try:
                rows = await conn.fetch(query)
                return [row["chat_id"] for row in rows]
            except Exception as e:
                self.logger.error("Error fetching all admins: %s", e)
                return []

    async def add_admin(self, chat_id: int, username: str):
        async with self.get_connection() as conn:
            query = "INSERT INTO admins (chat_id, username) VALUES ($1, $2) ON CONFLICT (chat_id) DO UPDATE SET username = $2, updated_at = NOW()"
            try:
                await conn.execute(query, chat_id, username)
                self.logger.info("Admin added successfully: chat_id=%s", chat_id)
                return True
            except Exception as e:
                self.logger.error("Error adding admin chat_id=%s: %s", chat_id, e)
                return False

    async def remove_admin(self, chat_id: int):
        async with self.get_connection() as conn:
            query = "DELETE FROM admins WHERE chat_id = $1"
            try:
                await conn.execute(query, chat_id)
                self.logger.info("Admin removed successfully: chat_id=%s", chat_id)
                return True
            except Exception as e:
                self.logger.error("Error removing admin chat_id=%s: %s", chat_id, e)
                return False
    
    async def set_bot_blocked(self, chat_id:int):
        async with self.get_connection() as conn:
            query = "UPDATE users SET bot_blocked = TRUE, updated_at = NOW() WHERE chat_id = $1"
            try:
                await conn.execute(query, chat_id)
                self.logger.info("User marked as bot blocked: chat_id=%s", chat_id)
                return True
            except Exception as e:
                self.logger.error("Error marking user as bot blocked chat_id=%s: %s", chat_id, e)
                return False
            
    async def set_bot_unblocked(self, chat_id:int):
        async with self.get_connection() as conn:
            query = "UPDATE users SET bot_blocked = FALSE, updated_at = NOW() WHERE chat_id = $1"
            try:
                await conn.execute(query, chat_id)
                self.logger.info("User marked as bot unblocked: chat_id=%s", chat_id)
                return True
            except Exception as e:
                self.logger.error("Error marking user as bot unblocked chat_id=%s: %s", chat_id, e)
                return False