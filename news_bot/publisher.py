from aiogram import Bot


async def publish_to_group(bot: Bot, group_id: int, text: str):
    # Using send_message as common denominator for groups/channels.
    # If you use a channel, ensure bot has permission to post.
    return await bot.send_message(chat_id=group_id, text=text, disable_web_page_preview=False)

