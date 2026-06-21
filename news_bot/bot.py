import asyncio
from dataclasses import dataclass

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import get_config
from db import Database
from parse_news import parse_news_svodka
from criteria import validate_news_item
from postgen import generate_post
from publisher import publish_to_group


@dataclass
class PendingDraft:
    post_ids: list[int]


# In-memory FSM (minimal) — for учебного проекта.
# For production you would persist states.
PENDING = {}  # (user_id) -> dict with last_action


def _keyboard_for_admin(post_id: int) -> InlineKeyboardBuilder:
    kb = InlineKeyboardBuilder()

    kb.button(text='Одобрить и опубликовать', callback_data=f'approve:{post_id}')
    kb.button(text='Редактировать', callback_data=f'edit:{post_id}')
    kb.button(text='На доработку', callback_data=f'fix:{post_id}')
    kb.button(text='Отклонить', callback_data=f'reject:{post_id}')

    kb.adjust(1)
    return kb


def _is_allowed(user_id: int, admin_ids: set[int], editor_ids: set[int]) -> str | None:
    if user_id in admin_ids:
        return 'admin'
    if user_id in editor_ids:
        return 'editor'
    return None


async def cmd_start(message: Message, bot: Bot, dp: Dispatcher):
    cfg = get_config()
    db = dp['db']

    role = _is_allowed(message.from_user.id, cfg.admin_ids, cfg.editor_ids)
    if not role:
        await message.answer('У вас нет доступа к боту. (Вы не являетесь редактором/администратором)')
        return

    db.upsert_user(message.from_user.id, role=role, name=message.from_user.full_name)

    await message.answer(
        'Привет!\n'
        'Я бот для проверки новостной сводки и согласования постов.\n\n'
        'Команды:\n'
        '/new_post — начать создание постов из сводки\n'
        '/status — статусы ваших черновиков\n'
        '/history — последние публикации/попытки'
    )


async def cmd_help(message: Message):
    await message.answer(
        'Формат сводки (пример):\n\n'
        'Новость 1:\n'
        'Название: День открытых дверей\n'
        'Дата: 25 июня\n'
        'Время: 12:00\n'
        'Место: актовый зал\n'
        'Описание: ...\n'
        'Ссылка: https://example.ru\n\n'
        'Команды:\n'
        '/new_post — отправьте сводку текстом сразу после команды\n'
        'Кнопки согласования обрабатываются администратором в личных сообщениях.'
    )


async def cmd_new_post(message: Message, bot: Bot, dp: Dispatcher):
    cfg = get_config()
    db: Database = dp['db']

    role = _is_allowed(message.from_user.id, cfg.admin_ids, cfg.editor_ids)
    if role != 'editor':
        await message.answer('Команда доступна только редакторам.')
        return

    text = message.text or ''
    # If editor uses /new_post and then sends svodka as next message, we could store state.
    # To keep minimal: require that svodka is included after command.
    payload = text.split(maxsplit=1)
    if len(payload) < 2:
        await message.answer('Отправьте сводку текстом после команды /new_post. Например: /new_post Новость 1: ...')
        return

    svodka = payload[1].strip()
    items = parse_news_svodka(svodka)
    if not items:
        await message.answer('Сводка пустая или не распознана. Проверьте формат.')
        return

    # Process each news item into its own post preview.
    preview_posts: list[int] = []

    for item in items:
        validation = validate_news_item(db, item)
        post_text = generate_post(item)

        status_map = {
            'ready': 'waiting_approval',
            'needs_fix': 'needs_fix',
            'reject': 'error',
        }
        new_status = status_map[validation.overall_status]

        # If needs_fix or reject: we still create a record; admin won't be asked.
        post_id = db.create_post(
            author_id=message.from_user.id,
            raw_input=svodka,
            status=new_status,
            text=post_text,
        )
        preview_posts.append(post_id)

        if validation.reasons or validation.warnings:
            if validation.overall_status == 'ready':
                # For ready we don't fail; but we can attach minor warnings.
                minor = '\n'.join(validation.warnings) if validation.warnings else ''
                if minor:
                    post_text_with_notes = post_text + f"\n\nЗамечания бота (можно учесть):\n{minor}"
                    db.update_post_text(post_id, post_text_with_notes)
            else:
                # needs_fix or reject
                reasons = []
                if validation.reasons:
                    reasons.append('Жесткие замечания (нужно исправить/отклонить):')
                    reasons.extend(validation.reasons)
                if validation.warnings:
                    reasons.append('Замечания (рекомендуется исправить):')
                    reasons.extend(validation.warnings)
                msg = '\n'.join(reasons) if reasons else 'Нужно исправить.'
                db.update_post_status(post_id, new_status, last_error=msg)

                await message.answer(f'Пост #{post_id}: не прошёл проверку.\n\n{msg}')

    # If all posts are waiting_approval, send preview to admin.
    waiting = [pid for pid in preview_posts if db.get_post(pid) and db.get_post(pid).status == 'waiting_approval']

    if not waiting:
        return

    admin_ids = cfg.admin_ids
    if not admin_ids:
        await message.answer('В конфиге нет ADMIN_IDS. Невозможно отправить предпросмотр.')
        return

    for pid in waiting:
        post = db.get_post(pid)
        kb = _keyboard_for_admin(pid)
        # отправляем в личку (первому администратору)
        # В ТЗ предполагается один ответственный. Оставим рассылку всем админам.
        for admin_id in admin_ids:
            preview = (
                'Предпросмотр поста для согласования:\n\n'
                f'{post.text}'
            )
            sent = await bot.send_message(
                chat_id=admin_id,
                text=preview,
                reply_markup=kb.as_markup(),
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=False,
            )
            db.set_preview_message_id(pid, sent.message_id)

        # Notify editor about preview
        await message.answer(f'Пост #{pid} сформирован и отправлен администратору на утверждение.')


async def cmd_status(message: Message, dp: Dispatcher):
    db: Database = dp['db']
    cfg = get_config()

    role = _is_allowed(message.from_user.id, cfg.admin_ids, cfg.editor_ids)
    if not role:
        await message.answer('Нет доступа.')
        return

    posts = db.list_posts_by_author(message.from_user.id, limit=20)
    if not posts:
        await message.answer('У вас пока нет записей.')
        return

    lines = ['Ваши черновики/попытки:']
    for p in posts:
        lines.append(f'#{p.id}: {p.status} (создано: {p.created_at})')
    await message.answer('\n'.join(lines))


async def cmd_history(message: Message, dp: Dispatcher):
    db: Database = dp['db']
    cfg = get_config()

    role = _is_allowed(message.from_user.id, cfg.admin_ids, cfg.editor_ids)
    if not role:
        await message.answer('Нет доступа.')
        return

    posts = db.history_latest_by_author(message.from_user.id, limit=10)
    if not posts:
        await message.answer('История пуста.')
        return

    lines = ['Последние записи:']
    for p in posts:
        lines.append(f'#{p.id}: {p.status} (публиковано: {p.published_at or "-"})')
    await message.answer('\n'.join(lines))


async def handle_admin_callback(callback: CallbackQuery, bot: Bot, dp: Dispatcher):
    cfg = get_config()
    db: Database = dp['db']

    data = callback.data or ''
    if ':' not in data:
        await callback.answer('Неверная команда.', show_alert=True)
        return
    action, post_id_str = data.split(':', 1)
    try:
        post_id = int(post_id_str)
    except Exception:
        await callback.answer('Некорректный ID.', show_alert=True)
        return

    user_id = callback.from_user.id
    role = _is_allowed(user_id, cfg.admin_ids, cfg.editor_ids)
    if role != 'admin':
        await callback.answer('Доступ только администратору.', show_alert=True)
        return

    post = db.get_post(post_id)
    if not post:
        await callback.answer('Пост не найден.', show_alert=True)
        return

    if action == 'approve':
        if post.status not in ('waiting_approval', 'approved'):
            await callback.answer(f'Нельзя опубликовать из статуса: {post.status}')
            return

        db.mark_approved(post_id, admin_id=user_id, comment='approved')

        try:
            sent = await publish_to_group(bot, cfg.group_id, post.text)
            db.set_group_message_id_and_publish_time(post_id, sent.message_id)
            db.update_post_status(post_id, 'published', last_error=None)
            await callback.answer('Опубликовано ✅', show_alert=False)

            # notify editor
            await bot.send_message(post.author_id, f'Ваш пост #{post_id} опубликован в группе.')
        except Exception as e:
            msg = f'Ошибка публикации: {e}'
            db.update_post_status(post_id, 'error', last_error=msg)
            await callback.answer('Ошибка публикации. Статус: error', show_alert=True)
            await bot.send_message(post.author_id, f'Ошибка публикации поста #{post_id}.\n{msg}')

    elif action == 'reject':
        await callback.answer('Отклонено. Введите причину в сообщении администратору.', show_alert=False)
        # store pending admin comment
        PENDING[user_id] = {'mode': 'admin_comment', 'post_id': post_id, 'decision': 'rejected'}

    elif action == 'fix':
        await callback.answer('На доработку. Введите причину в сообщении администратору.', show_alert=False)
        PENDING[user_id] = {'mode': 'admin_comment', 'post_id': post_id, 'decision': 'needs_fix'}

    elif action == 'edit':
        await callback.answer('Редактирование: отправьте исправленный текст администратором.', show_alert=False)
        PENDING[user_id] = {'mode': 'admin_edit', 'post_id': post_id}

    else:
        await callback.answer('Неизвестное действие.', show_alert=True)


async def handle_admin_text(message: Message, bot: Bot, dp: Dispatcher):
    cfg = get_config()
    db: Database = dp['db']

    st = PENDING.get(message.from_user.id)
    if not st:
        return

    mode = st.get('mode')
    post_id = st.get('post_id')
    if not post_id:
        return

    post = db.get_post(post_id)
    if not post:
        PENDING.pop(message.from_user.id, None)
        await message.answer('Пост не найден.')
        return

    if mode == 'admin_comment':
        decision = st.get('decision')
        comment = (message.text or '').strip()
        if not comment:
            comment = 'Без комментария.'

        if decision == 'rejected':
            db.mark_rejected(post_id, admin_id=message.from_user.id, comment=comment)
        else:
            db.mark_needs_fix(post_id, admin_id=message.from_user.id, comment=comment)

        PENDING.pop(message.from_user.id, None)
        await bot.send_message(post.author_id, f'Администратор отклонил/отправил на доработку пост #{post_id}.\nПричина: {comment}')
        await message.answer('Готово.')

    elif mode == 'admin_edit':
        new_text = (message.text or '').strip()
        if not new_text:
            await message.answer('Текст пуст.')
            return

        db.update_post_text(post_id, new_text)
        db.update_post_status(post_id, 'waiting_approval', last_error=None)

        # resend preview to admins (to simplify)
        cfg2 = get_config()
        kb = _keyboard_for_admin(post_id)
        for admin_id in cfg2.admin_ids:
            await bot.send_message(
                chat_id=admin_id,
                text=f'Исправленный предпросмотр поста #{post_id}:\n\n{new_text}',
                reply_markup=kb.as_markup(),
            )

        PENDING.pop(message.from_user.id, None)
        await message.answer('Текст обновлён. Жду новое подтверждение админа.')
        await bot.send_message(post.author_id, f'Текст поста #{post_id} обновлён администратором. Нужна повторная проверка/одобрение.')


async def main():
    cfg = get_config()
    db = Database(cfg.db_path)

    bot = Bot(token=cfg.bot_token)
    dp = Dispatcher()
    dp['db'] = db

    dp.message.register(cmd_start, CommandStart())
    dp.message.register(cmd_help, Command('help'))
    dp.message.register(lambda m, bot=bot, dp=dp: cmd_new_post(m, bot, dp), Command('new_post'))
    dp.message.register(lambda m, dp=dp: cmd_status(m, dp), Command('status'))
    dp.message.register(lambda m, dp=dp: cmd_history(m, dp), Command('history'))

    dp.callback_query.register(lambda c, bot=bot, dp=dp: handle_admin_callback(c, bot, dp), F.data.regexp(r'^(approve|edit|fix|reject):\d+$'))

    # capture admin follow-up text for comment/edit
    dp.message.register(lambda m, bot=bot, dp=dp: handle_admin_text(m, bot, dp), F.text)

    await dp.start_polling(bot)


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass

