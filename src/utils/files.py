from pathlib import Path
from src.utils.text import slugify


def safe_filename(course_title: str, lecture_number: int | None, date_str: str, suffix: str | None = None) -> str:
    course_slug = slugify(course_title)
    number = lecture_number or 0
    base = f"{course_slug}_lezione_{number}_{date_str}"
    return f"{base}_{suffix}" if suffix else base


def pick_extension(file_name: str | None, mime_type: str | None) -> str:
    if file_name and Path(file_name).suffix:
        return Path(file_name).suffix
    if mime_type:
        if "audio/mpeg" in mime_type:
            return ".mp3"
        if "audio/ogg" in mime_type:
            return ".ogg"
        if "audio/wav" in mime_type:
            return ".wav"
        if "audio/webm" in mime_type:
            return ".webm"
        if "audio/mp4" in mime_type or "audio/x-m4a" in mime_type:
            return ".m4a"
    return ".bin"
