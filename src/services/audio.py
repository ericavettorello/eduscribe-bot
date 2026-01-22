from pathlib import Path
from typing import List
from pydub import AudioSegment


def get_duration_seconds(path: Path) -> int:
    audio = AudioSegment.from_file(path)
    return int(audio.duration_seconds)


def split_audio(path: Path, max_seconds: int) -> List[Path]:
    audio = AudioSegment.from_file(path)
    duration = audio.duration_seconds
    if duration <= max_seconds:
        return [path]

    ext = path.suffix.lower().lstrip(".")
    fmt = "mp4" if ext == "m4a" else ext
    if not fmt:
        fmt = "wav"

    parts: List[Path] = []
    chunk_ms = max_seconds * 1000
    for idx, start in enumerate(range(0, len(audio), chunk_ms), start=1):
        segment = audio[start : start + chunk_ms]
        part_path = path.with_name(f"{path.stem}_part{idx}{path.suffix}")
        segment.export(part_path, format=fmt)
        parts.append(part_path)
    return parts
