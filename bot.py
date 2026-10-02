from __future__ import annotations

import asyncio
import logging
import tempfile
from pathlib import Path

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile, Message

from config import BOT_TOKEN
from video_processor import get_video_duration, VideoProcessingError, cleanup_files, convert_to_video_note


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)
router = Router()

SUPPORTED_DOCUMENT_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm"}


def _guess_extension(message: Message) -> str:
    if message.video and message.video.file_name:
        return Path(message.video.file_name).suffix or ".mp4"

    if message.document and message.document.file_name:
        return Path(message.document.file_name).suffix or ".mp4"

    if message.animation and message.animation.file_name:
        return Path(message.animation.file_name).suffix or ".mp4"

    return ".mp4"


def _get_file_id(message: Message) -> str | None:
    if message.video:
        return message.video.file_id

    if message.animation:
        return message.animation.file_id

    if message.document:
        suffix = Path(message.document.file_name or "").suffix.lower()
        mime_type = message.document.mime_type or ""
        if suffix in SUPPORTED_DOCUMENT_EXTENSIONS or mime_type.startswith("video/"):
            return message.document.file_id

    return None


@router.message(CommandStart())
async def start_handler(message: Message) -> None:
    await message.answer(
        "Привет! Пришлите мне видео, видеофайл документом или GIF/animation, "
        "а я превращу его в Telegram-кружок.\n\n"
        "Если ролик длиннее 60 секунд, я возьму первые 60 секунд. "
        "Кадр будет обрезан по центру до квадрата без черных полей."
    )


@router.message(F.video | F.document | F.animation)
async def media_handler(message: Message, bot: Bot) -> None:
    file_id = _get_file_id(message)

    if not file_id:
        await message.answer("Пожалуйста, отправьте видеофайл в формате mp4, mov, mkv или webm.")
        return

    status_message = await message.answer("Видео получено, скачиваю...")

    with tempfile.TemporaryDirectory(prefix=f"video_note_{message.from_user.id if message.from_user else 'unknown'}_") as temp_dir:
        temp_path = Path(temp_dir)
        input_path = temp_path / f"input{_guess_extension(message)}"
        output_path = temp_path / "video_note.mp4"

        try:
            await bot.send_chat_action(message.chat.id, ChatAction.UPLOAD_VIDEO)
            telegram_file = await bot.get_file(file_id)
            await bot.download_file(telegram_file.file_path, destination=input_path)

            await status_message.edit_text("Обрабатываю видео...")
            await bot.send_chat_action(message.chat.id, ChatAction.UPLOAD_VIDEO)
            await asyncio.to_thread(convert_to_video_note, input_path, output_path)

            await status_message.edit_text("Отправляю кружок...")
            await bot.send_chat_action(message.chat.id, ChatAction.UPLOAD_VIDEO_NOTE)
            await message.answer_video_note(
                video_note=FSInputFile(output_path),
                length=640,
                duration=min(60, max(1, round(await asyncio.to_thread(get_video_duration, output_path)))),
            )
            await status_message.delete()
        except TelegramBadRequest as exc:
            logger.warning("Telegram API вернул ошибку: %s", exc, exc_info=True)
            await status_message.edit_text(
                "Не удалось скачать или отправить файл через Telegram. "
                "Возможно, файл слишком большой или Telegram временно отклонил загрузку."
            )
        except TelegramNetworkError as exc:
            logger.warning("Сетевая ошибка Telegram: %s", exc, exc_info=True)
            await status_message.edit_text(
                "Telegram не дал скачать или отправить файл из-за сетевой ошибки. "
                "Попробуйте еще раз чуть позже."
            )
        except VideoProcessingError as exc:
            logger.warning("Ошибка обработки видео: %s", exc, exc_info=True)
            await status_message.edit_text(f"Не получилось обработать видео: {exc}")
        except Exception as exc:
            logger.exception("Неожиданная ошибка")
            await status_message.edit_text(
                "Произошла неожиданная ошибка при обработке видео. "
                "Попробуйте другой файл или повторите попытку позже."
            )
        finally:
            cleanup_files(input_path, output_path)


@router.message()
async def unsupported_message_handler(message: Message) -> None:
    await message.answer(
        "Пожалуйста, отправьте обычное видео или видеофайл документом "
        "в формате mp4, mov, mkv или webm."
    )


async def main() -> None:
    bot = Bot(token=BOT_TOKEN)
    dispatcher = Dispatcher()
    dispatcher.include_router(router)

    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
