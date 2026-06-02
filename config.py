from __future__ import annotations

import os

from dotenv import load_dotenv


load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise RuntimeError(
        "Не найден BOT_TOKEN. Создайте файл .env рядом с bot.py и добавьте строку "
        "BOT_TOKEN=ваш_токен_бота"
    )
