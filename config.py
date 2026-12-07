"""Secrets are read only on explicit CLI start, never on module import."""
import os
from pathlib import Path
from dotenv import dotenv_values

def load_token():
    value=os.getenv('BOT_TOKEN')
    if not value:value=dotenv_values(Path(__file__).resolve().parent/'.env').get('BOT_TOKEN')
    if not value:raise ValueError('Укажите BOT_TOKEN или настройте токен в панели приложения.')
    return value
