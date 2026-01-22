from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import cast

from telegram import Update, ReplyKeyboardRemove
from telegram.ext import (
    ContextTypes,
    MessageHandler,
    CommandHandler,
    CallbackQueryHandler,
    filters,
)

from src.bot.messages import (
    MSG_START,
    MSG_HELP,
    MSG_STATUS_ERROR,
    MSG_COURSE_PICK,
    MSG_COURSE_ASK,
    MSG_COURSE_SET,
    MSG_COURSETYPE_ASK,
    MSG_COURSETYPE_SET,
    MSG_COURSE_REQUIRED,
    MSG_DRAFT_FOUND,
    MSG_UPLOAD_NEW,
    MSG_DRAFT_RETRY,
    MSG_DRAFT_DELETED,
    MSG_DRAFT_ALREADY_PROCESSING,
    MSG_AUDIO_RECEIVED,
    MSG_RETRY_ASK,
    MSG_RETRY_STARTED,
    MSG_RETRY_CANCELLED,
    MSG_ALREADY_READY,
    MSG_ALREADY_PROCESSING,
    MSG_LANGMODE_USAGE,
    MSG_LANGMODE_SET,
    MSG_LANGMODE_NOTE,
    MSG_LECTURE_NUMBER_ASK,
    MSG_LECTURE_TITLE_ASK,
    MSG_LECTURE_ENQUEUED,
    MSG_CANCELLED,
    MSG_LIST_EMPTY,
    MSG_GET_USAGE,
    MSG_NOT_READY,
    MSG_NOT_FOUND,
)
from src.bot.keyboards import (
    skip_keyboard,
    result_keyboard,
    course_keyboard,
    yes_no_keyboard,
    coursetype_keyboard,
    draft_choice_keyboard,
)
from src.bot.states import CourseStates, LectureStates
from src.db.repo import Repo
from src.utils.text import to_int_or_none

logger = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)
    repo.get_or_create_user(update.effective_user, update.effective_chat)
    await update.message.reply_text(MSG_START)
    await update.message.reply_text(MSG_HELP)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(MSG_HELP)
    await update.message.reply_text(MSG_LANGMODE_NOTE)


async def langmode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args or context.args[0].lower() not in {"auto", "it", "en"}:
        await update.message.reply_text(MSG_LANGMODE_USAGE)
        return
    mode = context.args[0].lower()
    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)
    user = repo.get_or_create_user(update.effective_user, update.effective_chat)
    repo.set_user_lang_mode(user.id, mode)
    await update.message.reply_text(MSG_LANGMODE_SET.format(mode=mode))


async def course(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if context.args:
        title = " ".join(context.args).strip()
        settings = context.bot_data["settings"]
        repo = Repo(settings.database_url)
        user = repo.get_or_create_user(update.effective_user, update.effective_chat)
        course = repo.get_or_create_course(user.id, title)
        repo.set_current_course(user.id, course.id)
        await update.message.reply_text(MSG_COURSE_SET.format(title=course.title))
        return CourseStates.END

    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)
    user = repo.get_or_create_user(update.effective_user, update.effective_chat)
    courses = repo.list_courses(user.id)
    if courses:
        titles = [course.title for course in courses]
        await update.message.reply_text(MSG_COURSE_PICK, reply_markup=course_keyboard(titles))
    else:
        await update.message.reply_text(MSG_COURSE_ASK)
    return CourseStates.WAIT_TITLE


async def coursetype(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)
    user = repo.get_or_create_user(update.effective_user, update.effective_chat)
    current_course = repo.get_current_course(user.id)
    if current_course is None:
        await update.message.reply_text(MSG_COURSE_REQUIRED)
        return CourseStates.END

    if context.args:
        raw = " ".join(context.args).strip().lower()
        course_type = "business_english" if "business" in raw else "standard"
        repo.set_course_type(current_course.id, course_type)
        label = "Business English" if course_type == "business_english" else "Standard"
        await update.message.reply_text(MSG_COURSETYPE_SET.format(course_type=label))
        return CourseStates.END

    await update.message.reply_text(MSG_COURSETYPE_ASK, reply_markup=coursetype_keyboard())
    return CourseStates.WAIT_TYPE


async def course_title(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    title = update.message.text.strip()
    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)
    user = repo.get_or_create_user(update.effective_user, update.effective_chat)
    course = repo.get_or_create_course(user.id, title)
    repo.set_current_course(user.id, course.id)
    await update.message.reply_text(MSG_COURSE_SET.format(title=course.title), reply_markup=ReplyKeyboardRemove())
    return CourseStates.END


async def coursetype_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    choice = update.message.text.strip().lower()
    course_type = "business_english" if "business" in choice else "standard"

    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)
    user = repo.get_or_create_user(update.effective_user, update.effective_chat)
    current_course = repo.get_current_course(user.id)
    if current_course is None:
        await update.message.reply_text(MSG_COURSE_REQUIRED, reply_markup=ReplyKeyboardRemove())
        return CourseStates.END

    repo.set_course_type(current_course.id, course_type)
    label = "Business English" if course_type == "business_english" else "Standard"
    await update.message.reply_text(MSG_COURSETYPE_SET.format(course_type=label), reply_markup=ReplyKeyboardRemove())
    return CourseStates.END


async def upload_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)
    user = repo.get_or_create_user(update.effective_user, update.effective_chat)
    current_course = repo.get_current_course(user.id)
    if current_course is None:
        await update.message.reply_text(MSG_COURSE_REQUIRED)
        return LectureStates.END

    draft = repo.get_latest_unfinished_lecture(user.id, current_course.id, days=7)
    if draft:
        await update.message.reply_text(MSG_DRAFT_FOUND, reply_markup=draft_choice_keyboard(draft.id))
        return LectureStates.WAIT_UPLOAD_CHOICE

    await update.message.reply_text(MSG_UPLOAD_NEW)
    return LectureStates.END


async def draft_choice_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    data = query.data or ""
    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)

    parts = data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    lecture_id = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None

    if action == "new":
        await query.message.reply_text(MSG_UPLOAD_NEW)
        return LectureStates.END

    if lecture_id is None:
        return LectureStates.END

    lecture = repo.get_lecture(lecture_id)
    if not lecture:
        return LectureStates.END

    if action == "delete":
        repo.delete_lecture(lecture_id)
        for path in [lecture.docx_path, lecture.pdf_path]:
            if path:
                try:
                    Path(path).unlink(missing_ok=True)
                except Exception:
                    logger.warning("Impossibile eliminare il file: %s", path)
        await query.message.reply_text(MSG_DRAFT_DELETED)
        return LectureStates.END

    if action == "retry":
        if lecture.status in {"transcribing", "summarizing", "exporting"}:
            await query.message.reply_text(MSG_DRAFT_ALREADY_PROCESSING)
            return LectureStates.END
        repo.update_lecture_status(lecture_id, "uploaded", None, None)
        if lecture.number is not None:
            queue = cast("asyncio.Queue", context.bot_data["queue"])
            await queue.put(lecture_id)
            await query.message.reply_text(MSG_DRAFT_RETRY)
            return LectureStates.END
        context.user_data["lecture_id"] = lecture_id
        await query.message.reply_text(MSG_LECTURE_NUMBER_ASK)
        return LectureStates.WAIT_NUMBER

    return LectureStates.END


async def audio_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)
    user = repo.get_or_create_user(update.effective_user, update.effective_chat)

    current_course = repo.get_current_course(user.id)
    if current_course is None:
        await update.message.reply_text(MSG_COURSE_ASK + " Usa /course per impostarlo.")
        return LectureStates.END

    message = update.message
    tg_file = message.audio or message.voice or message.document

    existing = repo.get_lecture_by_file(
        user_id=user.id,
        course_id=current_course.id,
        file_unique_id=getattr(tg_file, "file_unique_id", None),
        telegram_file_id=tg_file.file_id,
    )
    if existing:
        if existing.status == "ready":
            await update.message.reply_text(MSG_ALREADY_READY)
            return LectureStates.END
        if existing.status in {"transcribing", "summarizing", "exporting"}:
            await update.message.reply_text(MSG_ALREADY_PROCESSING)
            return LectureStates.END
        context.user_data["retry_lecture_id"] = existing.id
        await update.message.reply_text(MSG_RETRY_ASK, reply_markup=yes_no_keyboard())
        return LectureStates.WAIT_RETRY

    lecture = repo.create_lecture(
        user_id=user.id,
        course_id=current_course.id,
        telegram_file_id=tg_file.file_id,
        file_unique_id=getattr(tg_file, "file_unique_id", None),
        file_name=getattr(tg_file, "file_name", None),
        mime_type=getattr(tg_file, "mime_type", None),
        file_size=getattr(tg_file, "file_size", None),
    )

    context.user_data["lecture_id"] = lecture.id

    await update.message.reply_text(MSG_AUDIO_RECEIVED)
    await update.message.reply_text(MSG_LECTURE_NUMBER_ASK)
    return LectureStates.WAIT_NUMBER


async def retry_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    choice = update.message.text.strip().lower()
    if choice not in {"si", "no"}:
        await update.message.reply_text("Rispondi con Si o No.")
        return LectureStates.WAIT_RETRY

    lecture_id = context.user_data.get("retry_lecture_id")
    if choice == "no":
        await update.message.reply_text(MSG_RETRY_CANCELLED, reply_markup=ReplyKeyboardRemove())
        return LectureStates.END

    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)
    lecture = repo.get_lecture(lecture_id)
    if lecture and lecture.status in {"transcribing", "summarizing", "exporting"}:
        await update.message.reply_text(MSG_DRAFT_ALREADY_PROCESSING, reply_markup=ReplyKeyboardRemove())
        return LectureStates.END
    repo.update_lecture_status(lecture_id, "uploaded", None, None)
    if lecture and lecture.number is not None:
        queue = cast("asyncio.Queue", context.bot_data["queue"])
        await queue.put(lecture_id)
        await update.message.reply_text(MSG_RETRY_STARTED, reply_markup=ReplyKeyboardRemove())
        return LectureStates.END

    context.user_data["lecture_id"] = lecture_id
    await update.message.reply_text(MSG_LECTURE_NUMBER_ASK, reply_markup=ReplyKeyboardRemove())
    return LectureStates.WAIT_NUMBER


async def lecture_number(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    number = to_int_or_none(update.message.text)
    if number is None or number <= 0:
        await update.message.reply_text("Inserisci un numero di lezione valido.")
        return LectureStates.WAIT_NUMBER

    context.user_data["lecture_number"] = number
    await update.message.reply_text(MSG_LECTURE_TITLE_ASK, reply_markup=skip_keyboard())
    return LectureStates.WAIT_TITLE


async def lecture_title(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    title = update.message.text.strip()
    if title.lower() == "salta":
        title = None

    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)

    lecture_id = context.user_data.get("lecture_id")
    lecture_number = context.user_data.get("lecture_number")

    repo.set_lecture_meta(lecture_id, lecture_number, title)

    queue = cast("asyncio.Queue", context.bot_data["queue"])
    await queue.put(lecture_id)

    await update.message.reply_text(MSG_LECTURE_ENQUEUED, reply_markup=ReplyKeyboardRemove())
    return LectureStates.END


async def list_lectures(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)
    user = repo.get_or_create_user(update.effective_user, update.effective_chat)

    current_course = repo.get_current_course(user.id)
    message = update.effective_message
    if current_course is None:
        if message:
            await message.reply_text(MSG_COURSE_ASK)
        return

    lectures = repo.list_lectures(current_course.id)
    if not lectures:
        if message:
            await message.reply_text(MSG_LIST_EMPTY)
        return

    lines = [f"Corso: {current_course.title}", "Lezioni:"]
    for lec in lectures:
        title = f" - {lec.title}" if lec.title else ""
        date = lec.lecture_date.strftime("%Y-%m-%d") if lec.lecture_date else "n.d."
        lines.append(f"{lec.number}. {date} | {lec.status}{title}")

    if message:
        await message.reply_text("\n".join(lines))


async def get_lecture(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text(MSG_GET_USAGE)
        return

    number = to_int_or_none(context.args[0])
    if not number:
        await update.message.reply_text(MSG_GET_USAGE)
        return

    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)
    user = repo.get_or_create_user(update.effective_user, update.effective_chat)
    current_course = repo.get_current_course(user.id)

    if current_course is None:
        await update.message.reply_text(MSG_COURSE_ASK)
        return

    lecture = repo.get_lecture_by_number(current_course.id, number)
    if lecture is None:
        await update.message.reply_text(MSG_NOT_FOUND)
        return

    if lecture.status != "ready":
        if lecture.status == "error":
            await update.message.reply_text(
                MSG_STATUS_ERROR.format(details=lecture.error_message or "dettagli non disponibili")
            )
        else:
            await update.message.reply_text(MSG_NOT_READY.format(status=lecture.status))
        return

    if lecture.summary_short:
        await update.message.reply_text(lecture.summary_short)
    if lecture.docx_path:
        with open(lecture.docx_path, "rb") as f:
            await update.message.reply_document(document=f)
    if lecture.pdf_path:
        with open(lecture.pdf_path, "rb") as f:
            await update.message.reply_document(document=f)
    await update.message.reply_text("Azioni:", reply_markup=result_keyboard(lecture.id))


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(MSG_CANCELLED, reply_markup=ReplyKeyboardRemove())
    return CourseStates.END


async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data or ""
    settings = context.bot_data["settings"]
    repo = Repo(settings.database_url)

    if data == "list":
        await list_lectures(update, context)
        return

    if data.startswith("artifact:"):
        _, artifact_type, lecture_id_str = data.split(":", 2)
        try:
            lecture_id = int(lecture_id_str)
        except ValueError:
            return
        lecture = repo.get_lecture(lecture_id)
        if not lecture or lecture.status != "ready":
            status = getattr(lecture, "status", "unknown")
            if status == "error":
                await query.message.reply_text(
                    MSG_STATUS_ERROR.format(details=getattr(lecture, "error_message", None) or "dettagli non disponibili")
                )
            else:
                await query.message.reply_text(MSG_NOT_READY.format(status=status))
            return
        if artifact_type == "pdf" and lecture.pdf_path:
            with open(lecture.pdf_path, "rb") as f:
                await query.message.reply_document(document=f)
        if artifact_type == "docx" and lecture.docx_path:
            with open(lecture.docx_path, "rb") as f:
                await query.message.reply_document(document=f)


start_handler = CommandHandler("start", start)
help_handler = CommandHandler("help", help_command)
langmode_handler = CommandHandler("langmode", langmode)
coursetype_handler = CommandHandler("coursetype", coursetype)
upload_handler = CommandHandler(["upload", "new"], upload_command)
course_handler = CommandHandler("course", course)
course_title_handler = MessageHandler(filters.TEXT & ~filters.COMMAND, course_title)
coursetype_choice_handler = MessageHandler(filters.TEXT & ~filters.COMMAND, coursetype_choice)


audio_handler = MessageHandler(
    filters.AUDIO | filters.VOICE | filters.Document.AUDIO,
    audio_received,
)
lecture_number_handler = MessageHandler(filters.TEXT & ~filters.COMMAND, lecture_number)
lecture_title_handler = MessageHandler(filters.TEXT & ~filters.COMMAND, lecture_title)
retry_handler = MessageHandler(filters.TEXT & ~filters.COMMAND, retry_choice)

list_handler = CommandHandler("list", list_lectures)
get_handler = CommandHandler("get", get_lecture)

cancel_handler = CommandHandler("cancel", cancel)

callback_handler = CallbackQueryHandler(callback_router)
fallback_text_handler = MessageHandler(filters.TEXT & ~filters.COMMAND, help_command)