from src.config import get_settings
from src.logging_setup import setup_logging
from src.bot.app import build_app

def main() -> None:
    settings = get_settings()
    setup_logging(settings)

    app = build_app(settings)
    app.run_polling(allowed_updates=["message", "callback_query"])  # type: ignore[arg-type]


if __name__ == "__main__":
    main()
