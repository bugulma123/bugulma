import os
from dataclasses import dataclass
from dotenv import load_dotenv


load_dotenv()


def _parse_ids(s: str) -> set[int]:
    if not s:
        return set()
    out: set[int] = set()
    for part in s.split(','):
        part = part.strip()
        if not part:
            continue
        out.add(int(part))
    return out


@dataclass(frozen=True)
class Config:
    bot_token: str
    group_id: int
    admin_ids: set[int]
    editor_ids: set[int]
    db_path: str


def get_config() -> Config:
    bot_token = os.getenv('BOT_TOKEN', '').strip()
    if not bot_token:
        raise RuntimeError('BOT_TOKEN is empty. Fill .env')

    group_id_raw = os.getenv('GROUP_ID', '').strip()
    if not group_id_raw:
        raise RuntimeError('GROUP_ID is empty. Fill .env')
    group_id = int(group_id_raw)

    admin_ids = _parse_ids(os.getenv('ADMIN_IDS', ''))
    editor_ids = _parse_ids(os.getenv('EDITOR_IDS', ''))

    db_path = os.getenv('DB_PATH', 'instance/news_moderation.db').strip()
    return Config(
        bot_token=bot_token,
        group_id=group_id,
        admin_ids=admin_ids,
        editor_ids=editor_ids,
        db_path=db_path,
    )

