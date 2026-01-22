from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    openai_api_key: str
    database_url: str
    export_dir: Path
    tmp_dir: Path
    stt_model: str
    llm_model: str
    app_name: str
    max_segment_minutes: int


_BASE_DIR = Path(__file__).resolve().parents[1]


def get_settings() -> Settings:
    load_dotenv()

    export_dir = Path(os.getenv("EXPORT_DIR", "data/exports"))
    tmp_dir = Path(os.getenv("TMP_DIR", "data/audio_tmp"))

    if not export_dir.is_absolute():
        export_dir = _BASE_DIR / export_dir
    if not tmp_dir.is_absolute():
        tmp_dir = _BASE_DIR / tmp_dir

    return Settings(
        telegram_bot_token=os.environ["TELEGRAM_BOT_TOKEN"],
        openai_api_key=os.environ["OPENAI_API_KEY"],
        database_url=os.environ["DATABASE_URL"],
        export_dir=export_dir,
        tmp_dir=tmp_dir,
        stt_model=os.getenv("STT_MODEL", "gpt-4o-transcribe"),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        app_name=os.getenv("APP_NAME", "LectureFlow"),
        max_segment_minutes=int(os.getenv("MAX_SEGMENT_MINUTES", "25")),
    )
