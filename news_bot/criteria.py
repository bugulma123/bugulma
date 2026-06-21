import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from .db import Database
from .parse_news import NewsItem


@dataclass
class CriterionResult:
    status: str  # "ready" | "needs_fix" | "reject"
    notes: str


@dataclass
class ValidationResult:
    overall_status: str  # ready|needs_fix|reject
    reasons: list[str]
    warnings: list[str]


def _try_parse_date_ru(date_str: Optional[str]) -> Optional[datetime]:
    if not date_str:
        return None

    s = date_str.strip().lower()

    # Accept formats like "25 июня" or "10 июня".
    m = re.match(r'^(\d{1,2})\s+([а-яё]+)$', s)
    if not m:
        return None

    day = int(m.group(1))
    month_name = m.group(2)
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
    month = months.get(month_name)
    if not month:
        return None

    # Assume current year.
    year = datetime.utcnow().year
    try:
        return datetime(year=year, month=month, day=day)
    except Exception:
        return None


def _has_emails_or_phones(text: str) -> bool:
    if re.search(r'[\w\.-]+@[\w\.-]+\.[a-zA-Z]{2,}', text or ''):
        return True
    # crude phone pattern
    if re.search(r'\b\+?\d[\d\s\-\(\)]{7,}\b', text or ''):
        return True
    return False


def _has_password_like(text: str) -> bool:
    t = (text or '').lower()
    return 'парол' in t or 'password' in t or 'login' in t


def _count_bad_caps(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    uppers = [c for c in letters if c.isupper()]
    ratio = len(uppers) / max(1, len(letters))
    return ratio > 0.6 and len(letters) > 40


def _bad_slang(text: str) -> bool:
    # minimal list of rude slang; can be extended
    bad = ['блин', 'дичь', 'сраный', 'хрень', 'пипец', 'ужасно']
    t = (text or '').lower()
    return any(w in t for w in bad)


def _emoji_count(text: str) -> int:
    # broad emoji range
    return len(re.findall(r'[\U0001F300-\U0001FAFF\u2600-\u27BF]', text or ''))


def _tokenize_words(text: str) -> set[str]:
    return set(re.findall(r'[а-яёa-z0-9]{3,}', (text or '').lower()))


def _similarity(a: str, b: str) -> float:
    ta = _tokenize_words(a)
    tb = _tokenize_words(b)
    if not ta or not tb:
        return 0.0
    inter = len(ta & tb)
    union = len(ta | tb)
    return inter / union


def validate_news_item(db: Database, item: NewsItem) -> ValidationResult:
    raw = item.raw_text or ''
    title = item.title or ''
    description = item.description or ''
    link = item.source_link or ''

    reasons: list[str] = []
    warnings: list[str] = []

    statuses: list[str] = []

    # 1) Актуальность
    dt = _try_parse_date_ru(item.date)
    if dt is None:
        warnings.append('Не распознана дата события — добавьте дату в формате “25 июня”.')
        statuses.append('needs_fix')
    else:
        # allow today/future; if in past -> reject (except “итоги”)
        now = datetime.utcnow()
        is_summary = 'итог' in (title + ' ' + description).lower() or 'итоги' in (title + ' ' + description).lower()
        if dt.date() < now.date() and not is_summary:
            reasons.append('Новость выглядит устаревшей: дата в прошлом. Уточните/исправьте.')
            statuses.append('reject')
        else:
            statuses.append('ready')

    # 2) Полнота
    missing_fields = []
    if not item.title:
        missing_fields.append('Название')
    if not item.date:
        missing_fields.append('Дата')
    if not item.place and not description:
        missing_fields.append('Место или подробное описание')
    if not (item.source_link or 'https://' in raw.lower()):
        missing_fields.append('Ссылка/источник')

    if missing_fields:
        warnings.append('Неполные данные: ' + ', '.join(missing_fields) + '.')
        statuses.append('needs_fix')
    else:
        statuses.append('ready')

    # 3) Целевая аудитория
    audience_keywords = ['студент', 'преподав', 'абитури', 'участник', 'учеб', 'направлен', 'хакатон']
    t = (raw + ' ' + title + ' ' + description).lower()
    if not any(k in t for k in audience_keywords):
        warnings.append('Новость может быть не адресована аудитории группы. Добавьте, для кого это (студенты/абитуриенты/преподаватели).')
        statuses.append('needs_fix')
    else:
        statuses.append('ready')

    # 4) Дубликаты
    published = db.list_published_texts(limit=200)
    is_dup = False
    best_sim = 0.0
    for prev in published:
        sim = _similarity(raw, prev)
        if sim > best_sim:
            best_sim = sim
        if sim >= 0.65:
            is_dup = True
            break

    if is_dup:
        reasons.append(f'Похоже на уже опубликованную новость (схожесть ~{best_sim:.2f}). Уточните формулировку/данные.')
        statuses.append('reject')
    else:
        statuses.append('ready')

    # 5) Стиль
    if _bad_slang(raw):
        warnings.append('Есть разговорные/грубые формулировки. Перепишите в официальном стиле.')
        statuses.append('needs_fix')
    else:
        statuses.append('ready')

    # 6) Грамотность (эвристики)
    if _bad_slang(raw):
        # already covered
        pass

    # Excess emojis
    ecount = _emoji_count(raw)
    if ecount >= 8:
        warnings.append(f'Слишком много эмодзи ({ecount}). Уменьшите.')
        statuses.append('needs_fix')
    else:
        statuses.append('ready')

    # Bad caps
    if _count_bad_caps(raw):
        warnings.append('Слишком много текста в ВЕРХНЕМ РЕГИСТРЕ. Перепроверьте стиль.')
        statuses.append('needs_fix')
    else:
        statuses.append('ready')

    # multiple spaces
    if re.search(r'\s{3,}', raw):
        warnings.append('Есть лишние пробелы. Уберите.')
        statuses.append('needs_fix')
    else:
        statuses.append('ready')

    # 7) Длина
    clen = len((title + ' ' + description + ' ' + raw).strip())
    if clen < 200:
        warnings.append('Текст слишком короткий. Добавьте детали (что, где, когда, для кого).')
        statuses.append('needs_fix')
    elif clen > 3000:
        warnings.append('Текст слишком длинный. Сократите и оставьте самое важное.')
        statuses.append('needs_fix')
    else:
        statuses.append('ready')

    # 8) Безопасность
    security_reject = False
    if _has_password_like(raw):
        security_reject = True
        reasons.append('В тексте есть признаки паролей/учетных данных. Удалите.')
    if _has_emails_or_phones(raw):
        security_reject = True
        reasons.append('В тексте обнаружены персональные контакты (email/телефон). Удалите или замените на общий контакт.')

    # closed links
    if 'vk.com/' in raw.lower() and 'https://vk.com' not in raw.lower():
        # just heuristic, doesn't matter.
        pass

    if security_reject:
        statuses.append('reject')
    else:
        statuses.append('ready')

    # 9) Источники
    if not link and 'https://' not in raw.lower():
        warnings.append('Нет ссылки/источника. Добавьте ссылку или поясните, откуда информация.')
        statuses.append('needs_fix')
    else:
        statuses.append('ready')

    # 10) CTA
    cta_keywords = ['зарегистр', 'прийти', 'перейти', 'запис', 'подать', 'участвовать', 'подробнее', 'по ссылке', 'вступить', 'задайте']
    if not any(k in (raw.lower()) for k in cta_keywords):
        warnings.append('Нет понятного призыва к действию. Добавьте, что должен сделать читатель (зарегистрироваться/прийти/перейти по ссылке).')
        statuses.append('needs_fix')
    else:
        statuses.append('ready')

    # Overall status
    if 'reject' in statuses:
        overall = 'reject'
    elif 'needs_fix' in statuses:
        overall = 'needs_fix'
    else:
        overall = 'ready'

    return ValidationResult(
        overall_status=overall,
        reasons=reasons,
        warnings=warnings,
    )

