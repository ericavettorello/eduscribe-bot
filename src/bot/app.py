from __future__ import annotations

import asyncio
import logging
from typing import cast

from telegram.ext import Application, ConversationHandler, CallbackQueryHandler

from src.config import Settings
from src.bot.handlers import (
    start_handler,
    course_handler,
    course_title_handler,
    coursetype_handler,
    coursetype_choice_handler,
    upload_handler,
    draft_choice_callback,
    audio_handler,
    lecture_number_handler,
    lecture_title_handler,
    retry_handler,
    list_handler,
    get_handler,
    cancel_handler,
    help_handler,
    langmode_handler,
    callback_handler,
    fallback_text_handler,
)
from src.bot.states import CourseStates, LectureStates
from src.services.pipeline import run_worker

logger = logging.getLogger(__name__)


def build_app(settings: Settings) -> Application:
    application = Application.builder().token(settings.telegram_bot_token).build()

    application.bot_data["settings"] = settings
    application.bot_data["queue"] = asyncio.Queue()

    course_conv = ConversationHandler(
        entry_points=[course_handler],
        states={CourseStates.WAIT_TITLE: [course_title_handler]},
        fallbacks=[cancel_handler],
    )

    coursetype_conv = ConversationHandler(
        entry_points=[coursetype_handler],
        states={CourseStates.WAIT_TYPE: [coursetype_choice_handler]},
        fallbacks=[cancel_handler],
    )

    lecture_conv = ConversationHandler(
        entry_points=[audio_handler, upload_handler],
        states={
            LectureStates.WAIT_NUMBER: [lecture_number_handler],
            LectureStates.WAIT_TITLE: [lecture_title_handler],
            LectureStates.WAIT_RETRY: [retry_handler],
            LectureStates.WAIT_UPLOAD_CHOICE: [CallbackQueryHandler(draft_choice_callback, pattern="^draft:")],
        },
        fallbacks=[cancel_handler],
    )

    application.add_handler(start_handler)
    application.add_handler(help_handler)
    application.add_handler(langmode_handler)
    application.add_handler(coursetype_conv)
    application.add_handler(course_conv)
    application.add_handler(list_handler)
    application.add_handler(get_handler)
    application.add_handler(lecture_conv)
    application.add_handler(callback_handler)
    application.add_handler(fallback_text_handler)

    async def _post_init(app: Application) -> None:
        queue = cast(asyncio.Queue, app.bot_data["queue"])
        task = asyncio.create_task(run_worker(app, queue), name="lectureflow-worker")
        app.bot_data["worker_task"] = task
        logger.info("Worker avviato")

    async def _post_shutdown(app: Application) -> None:
        task = app.bot_data.get("worker_task")
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    application.post_init = _post_init
    application.post_shutdown = _post_shutdown
    return application
