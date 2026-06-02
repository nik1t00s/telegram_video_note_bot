# Telegram Video Note Bot

Telegram-бот на Python, который принимает обычное видео и возвращает его как Telegram-кружок/video note.

Бот:

- принимает `video`;
- принимает `document`, если внутри видеофайл `mp4`, `mov`, `mkv` или `webm`;
- принимает `animation/gif`, если Telegram прислал файл как animation;
- обрезает ролики длиннее 60 секунд до первых 60 секунд;
- обрезает кадр по центру до квадрата без черных полей;
- масштабирует видео до `640x640`;
- сохраняет MP4 с H.264, `yuv420p`, `faststart` и AAC-звуком, если звук есть.

## Создание бота

1. Откройте Telegram и найдите `@BotFather`.
2. Отправьте команду `/newbot`.
3. Укажите имя и username бота.
4. Скопируйте токен, который выдаст BotFather.

## Установка

Нужен Python 3.11 или новее.

```bash
cd telegram_video_note_bot
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

macOS/Linux:

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

## Настройка токена

Создайте файл `.env` рядом с `bot.py`:

```env
BOT_TOKEN=your_telegram_bot_token_here
```

Токен нельзя хранить прямо в коде или публиковать в репозитории.

## Установка FFmpeg

### Windows

Через winget:

```powershell
winget install Gyan.FFmpeg
```

Или скачайте сборку вручную с сайта FFmpeg/gyan.dev, распакуйте архив и добавьте папку `bin` в переменную `PATH`.

Проверка:

```powershell
ffmpeg -version
ffprobe -version
```

### macOS

```bash
brew install ffmpeg
```

### Linux

Ubuntu/Debian:

```bash
sudo apt update
sudo apt install ffmpeg
```

## Запуск

```bash
python bot.py
```

После запуска отправьте боту видео. Он скачает файл, обработает его через FFmpeg и вернет результат как Telegram-кружок.

## Ограничения

- Telegram video note поддерживает видео до 60 секунд.
- Если видео длиннее 60 секунд, бот берет первые 60 секунд.
- Лучше присылать вертикальные или квадратные видео: при преобразовании кадр обрезается по центру до квадрата.
- Черные поля не добавляются: используется `crop`, а не `pad`.
- Если в исходном видео нет звука, бот не падает и отправляет кружок без аудио.
- Очень большие файлы могут не скачаться или не отправиться из-за ограничений Telegram.
