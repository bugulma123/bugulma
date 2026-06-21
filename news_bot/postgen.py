import re
from datetime import datetime
from typing import Optional

from .parse_news import NewsItem


def _ru_month_to_num(m: str) -> Optional[int]:
    m = (m or '').strip().lower()
    months = {
        'января': 1,
        'февраля': 2,
        'марта': 3,
        'апреля': 4,
        'мая': 5,
        'июня': 6,
        'июля': 7,
        'августа': 8,
        'сентября': 9,
        'октября': 10,
        'ноября': 11,
        'декабря': 12,
    }
    return months.get(m)


def _format_date(date_str: Optional[str]) -> Optional[str]:
    if not date_str:
        return None
    s = date_str.strip()
    # Keep as-is but try to normalize spaces
    s = re.sub(r'\s+', ' ', s)
    return s


def generate_post(item: NewsItem) -> str:
    """Генерирует пост в едином стиле.

    Формат: 
    <Название>
    <Дата> в <Время> ...
    Место: ...
    Описание...
    Регистрация: <Ссылка> (если есть)
    CTA + хэштеги
    """
    title = item.title.strip() if item.title else 'Новость'

    date_fmt = _format_date(item.date)
    time_fmt = (item.time or '').strip()
    place = (item.place or '').strip()
    desc = (item.description or '').strip()
    link = (item.source_link or '').strip()

    lines: list[str] = []
    lines.append(title)

    # Header line
    header_parts = []
    if date_fmt:
        if time_fmt:
            header_parts.append(f"{date_fmt} в {time_fmt}")
        else:
            header_parts.append(f"{date_fmt}")
    elif time_fmt:
        header_parts.append(f"в {time_fmt}")

    if header_parts:
        if place:
            lines.append(f"{' '.join(header_parts)} приглашаем — {place}.")
        else:
            lines.append(f"{' '.join(header_parts)} приглашаем.")

    if place:
        lines.append(f"Место: {place}.")

    if desc:
        # Ensure sentence spacing
        desc = re.sub(r'\s+', ' ', desc)
        lines.append(desc)

    if link:
        lines.append(f"Регистрация: {link}")

    # CTA template
    if any(k in (desc + ' ' + title).lower() for k in ['зарегистр', 'прийти', 'перейти', 'запис', 'участв']):
        # Keep as is
        pass
    else:
        lines.append('Приходите и участвуйте — будет полезно и интересно!')

    # Simple hashtags heuristic
    tags: list[str] = []
    t = (title + ' ' + desc).lower()
    if 'абитури' in t:
        tags.append('#анонс')
        tags.append('#абитуриентам')
    if 'хакатон' in t:
        tags.append('#хакатон')
    if 'день открытых дверей' in t:
        tags.append('#деньоткрытыхдверей')
    if not tags:
        tags = ['#анонс']

    lines.append(' '.join(tags))

    return '\n'.join(lines).strip()

