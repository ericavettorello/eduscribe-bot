import logging
from datetime import date
from pathlib import Path

from src.config import Settings


class DailyFileHandler(logging.FileHandler):
    def __init__(self, log_dir: Path, base_name: str) -> None:
        self._log_dir = log_dir
        self._base_name = base_name
        self._current_date = date.today()
        super().__init__(self._build_filename(self._current_date), encoding="utf-8")

    def _build_filename(self, day: date) -> str:
        return str(self._log_dir / f"{self._base_name}_{day.isoformat()}.log")

    def emit(self, record: logging.LogRecord) -> None:
        today = date.today()
        if today != self._current_date:
            self._current_date = today
            self.baseFilename = self._build_filename(today)
            if self.stream:
                self.stream.close()
                self.stream = None
        if self.stream is None:
            self.stream = self._open()
        super().emit(record)


def setup_logging(settings: Settings) -> None:
    log_dir = Path("data/logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    base_name = f"{settings.app_name.lower()}_bot"
    file_handler = DailyFileHandler(log_dir, base_name)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            file_handler,
            logging.StreamHandler(),
        ],
    )

    # Reduce noise from HTTP polling
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("telegram").setLevel(logging.INFO)
    logging.getLogger("telegram.ext").setLevel(logging.INFO)
