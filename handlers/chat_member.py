from aiogram import Router
from aiogram.filters.chat_member_updated import KICKED, MEMBER, ChatMemberUpdatedFilter
from aiogram.types import ChatMemberUpdated

from base.general import General

router = Router()
general = General(logger_name="chat_member_handler")

@router.my_chat_member(ChatMemberUpdatedFilter(member_status_changed=KICKED))
async def user_blocked_bot(event: ChatMemberUpdated):
    chat_id = event.chat.id
    general.logger.info("Bot was blocked by user %s", chat_id)
    
    await general.pgdb.set_bot_blocked(chat_id=chat_id)

@router.my_chat_member(ChatMemberUpdatedFilter(member_status_changed=MEMBER))
async def user_unblocked_bot(event: ChatMemberUpdated):
    chat_id = event.chat.id
    general.logger.info("Bot was unblocked by user %s", chat_id)
    
    await general.pgdb.set_bot_unblocked(chat_id=chat_id)