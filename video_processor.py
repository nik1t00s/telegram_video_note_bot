from __future__ import annotations

import json
import logging
import math
import shutil
import subprocess
from pathlib import Path


logger = logging.getLogger(__name__)


class VideoProcessingError(RuntimeError):
    """Ошибка обработки видео через FFmpeg/ffprobe."""


def _ensure_tool_available(tool_name: str) -> None:
    if shutil.which(tool_name) is None:
        raise VideoProcessingError(
            f"Не найден {tool_name}. Установите FFmpeg и убедитесь, что команда "
            f"{tool_name} доступна в PATH."
        )


def _run_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError as exc:
        raise VideoProcessingError(
            "FFmpeg/ffprobe не найден. Установите FFmpeg и добавьте его в PATH."
        ) from exc
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.strip() if exc.stderr else "stderr пуст"
        logger.error("Команда завершилась ошибкой: %s\n%s", " ".join(command), stderr)
        raise VideoProcessingError(
            "FFmpeg не смог обработать файл. Возможно, формат поврежден или не поддерживается."
        ) from exc


def get_video_duration(path: Path) -> float:
    _ensure_tool_available("ffprobe")
    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(path),
    ]
    result = _run_command(command)

    try:
        data = json.loads(result.stdout)
        duration = float(data["format"]["duration"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        logger.error("Не удалось прочитать длительность ffprobe: %s", result.stdout)
        raise VideoProcessingError("Не удалось определить длительность видео.") from exc

    if not math.isfinite(duration) or duration <= 0:
        raise VideoProcessingError("Видео имеет некорректную длительность.")

    return duration


def has_audio_stream(path: Path) -> bool:
    _ensure_tool_available("ffprobe")
    command = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=index",
        "-of",
        "json",
        str(path),
    ]
    result = _run_command(command)

    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        logger.error("Не удалось прочитать аудиопотоки ffprobe: %s", result.stdout)
        raise VideoProcessingError("Не удалось проверить наличие звука в видео.") from exc

    return bool(data.get("streams"))


def convert_to_video_note(
    input_path: Path,
    output_path: Path,
    max_duration: int = 60,
    size: int = 640,
    crf: int = 20,
) -> None:
    if max_duration <= 0 or size <= 0 or size % 2 or not 0 <= crf <= 51:
        raise VideoProcessingError("Нужны положительная длительность, чётный размер и CRF от 0 до 51.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    _ensure_tool_available("ffmpeg")
    duration = get_video_duration(input_path)
    input_has_audio = has_audio_stream(input_path)

    video_filter = (
        f"crop='min(iw,ih)':'min(iw,ih)',"
        f"scale={size}:{size}:flags=lanczos,"
        "fps=fps=min(source_fps\\,30)"
    )

    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
    ]

    if duration > max_duration:
        command.extend(["-t", str(max_duration)])

    command.extend(
        [
            "-vf",
            video_filter,
            "-map",
            "0:v:0",
        ]
    )

    if input_has_audio:
        command.extend(["-map", "0:a:0?", "-c:a", "aac", "-b:a", "128k"])
    else:
        command.append("-an")

    command.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    )

    _run_command(command)

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise VideoProcessingError("FFmpeg не создал итоговый файл.")


def cleanup_files(*paths: Path) -> None:
    for path in paths:
        try:
            if path.exists():
                path.unlink()
        except OSError:
            logger.warning("Не удалось удалить временный файл: %s", path, exc_info=True)
