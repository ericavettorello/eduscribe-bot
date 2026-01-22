from datetime import datetime


def today_str() -> str:
    return datetime.now().strftime("%Y%m%d")


def format_timecode(seconds: float) -> str:
    seconds = max(0, int(seconds))
    minutes = seconds // 60
    secs = seconds % 60
    return f"{minutes:02d}:{secs:02d}"


def format_time_range(start: float, end: float) -> str:
    return f"{format_timecode(start)}–{format_timecode(end)}"
