import sys
from pathlib import Path

from aiogram import BaseMiddleware

sys.path.append(str(Path(__file__).parent.parent))

from base.general import General

general = General(logger_name="admin_middleware")


class AdminMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user_id = event.from_user.id
        username = getattr(event.from_user, "username", None)
        general.logger.info("Admin middleware check for user_id=%s, username=%s", user_id, username)

        is_admin = await general.pgdb.is_admin(user_id)

        if not is_admin:
            general.logger.info("Access denied: user_id=%s is not an admin", user_id)
            return

        general.logger.info("Access granted: user_id=%s is an admin", user_id)
        return await handler(event, data)