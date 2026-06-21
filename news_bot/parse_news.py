import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class NewsItem:
    title: str
    date: Optional[str]
    time: Optional[str]
    place: Optional[str]
    description: Optional[str]
    source_link: Optional[str]
    raw_text: str


_FIELD_RE = re.compile(r'^(Название|Дата|Время|Место|Описание|Ссылка)\s*:\s*(.*)\s*$', re.IGNORECASE)


def _normalize_key(key: str) -> str:
    key = key.strip().lower()
    mapping = {
        'название': 'title',
        'дата': 'date',
        'время': 'time',
        'место': 'place',
        'описание': 'description',
        'ссылка': 'source_link',
    }
    return mapping.get(key, key)


def parse_news_svodka(text: str) -> list[NewsItem]:
    """Парсит сводку на новости.

    Ожидается формат:
    Новость 1:
    Название: ...
    Дата: ...
    ...
    
    Если заголовки "Новость N:" не найдены, пытаемся сделать одну новость целиком.
    """
    text = (text or '').strip()
    if not text:
        return []

    # Split by "Новость N:" (case-insensitive)
    parts = re.split(r'\n?\s*(?:Новость)\s*\d+\s*:\s*', text, flags=re.IGNORECASE)
    if len(parts) <= 1:
        # fallback: single item
        return [parse_single_item(text)]

    items: list[NewsItem] = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        items.append(parse_single_item(p))

    return items


def parse_single_item(block: str) -> NewsItem:
    title = ''
    date = None
    time = None
    place = None
    description = None
    source_link = None

    lines = [ln.rstrip() for ln in block.splitlines()]
    for ln in lines:
        m = _FIELD_RE.match(ln)
        if not m:
            continue
        key, val = m.group(1), m.group(2)
        val = val.strip()
        mapped = _normalize_key(key)
        if mapped == 'title':
            title = val
        elif mapped == 'date':
            date = val
        elif mapped == 'time':
            time = val
        elif mapped == 'place':
            place = val
        elif mapped == 'description':
            description = val
        elif mapped == 'source_link':
            source_link = val

    # if title wasn't parsed, use first non-empty line as title
    if not title:
        for ln in lines:
            if ln.strip():
                title = ln.strip()[:120]
                break

    return NewsItem(
        title=title or 'Без названия',
        date=date,
        time=time,
        place=place,
        description=description,
        source_link=source_link,
        raw_text=block,
    )

