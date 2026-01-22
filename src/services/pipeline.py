from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import cast

from telegram.ext import Application

from src.config import Settings
from src.db.repo import Repo
from src.services.telegram_files import download_file
from src.services.audio import get_duration_seconds, split_audio
from src.services.stt import transcribe_audio
from src.services.summarizer import summarize_transcript, build_business_english_output
from src.services.exporters import export_docx, export_pdf, export_business_docx, export_business_pdf
from src.bot.keyboards import result_keyboard
from src.utils.files import safe_filename, pick_extension
from src.utils.text import build_text_summaries_multilang, build_text_summaries
from src.bot.messages import MSG_BE_SUMMARY, MSG_BE_ENGLISH, MSG_BE_PAIRS, MSG_BE_EXPORT
from src.utils.time import today_str

logger = logging.getLogger(__name__)


async def run_worker(app: Application, queue: asyncio.Queue) -> None:
    settings = cast(Settings, app.bot_data["settings"])
    repo = Repo(settings.database_url)

    while True:
        lecture_id = await queue.get()
        try:
            await process_lecture(app, repo, settings, lecture_id)
        except Exception as exc:
            logger.exception("Errore in pipeline")
            lecture = repo.get_lecture(lecture_id)
            if lecture and lecture.status != "error":
                repo.update_lecture_status(lecture_id, "error", str(exc), "pipeline")
            lecture = repo.get_lecture(lecture_id)
            if lecture:
                user = repo.get_user_by_id(lecture.user_id)
                if user:
                    await app.bot.send_message(
                        chat_id=user.telegram_chat_id,
                        text=f"Errore durante l'elaborazione. Dettagli: {exc}",
                    )
        finally:
            queue.task_done()


async def process_lecture(app: Application, repo: Repo, settings: Settings, lecture_id: int) -> None:
    lecture = repo.get_lecture(lecture_id)
    if lecture is None:
        return

    course = repo.get_course(lecture.course_id)
    user = repo.get_user_by_id(lecture.user_id)
    chat_id = user.telegram_chat_id if user else None

    step = "download"
    tmp_path: Path | None = None
    parts: list[Path] = []
    try:
        step = "transcribing"
        repo.update_lecture_status(lecture_id, "transcribing")
        if chat_id:
            await app.bot.send_message(chat_id=chat_id, text="Trascrizione in corso...")

        ext = pick_extension(lecture.file_name, lecture.mime_type)
        tmp_name = safe_filename(course.title if course else "corso", lecture.number, today_str(), "audio")
        tmp_path = settings.tmp_dir / f"{tmp_name}{ext}"

        download_file(settings.telegram_bot_token, lecture.telegram_file_id, tmp_path)

        duration = get_duration_seconds(tmp_path)
        repo.set_lecture_duration(lecture_id, duration)

        max_seconds = settings.max_segment_minutes * 60
        parts = split_audio(tmp_path, max_seconds)
        segments = []
        full_text_parts = []
        offset = 0.0
        user_lang_mode = repo.get_user_lang_mode(lecture.user_id)

        transcript_en_parts = []
        transcript_it_parts = []
        for part in parts:
            part_transcript = transcribe_audio(str(part), settings, user_lang_mode)
            full_text_parts.append(part_transcript.get("full_text", ""))
            transcript_en_parts.append(part_transcript.get("transcript_en", ""))
            transcript_it_parts.append(part_transcript.get("transcript_it", ""))
            for seg in part_transcript.get("segments", []):
                segments.append(
                    {
                        "start": float(seg["start"]) + offset,
                        "end": float(seg["end"]) + offset,
                        "lang": seg["lang"],
                        "text": seg["text"],
                    }
                )
            offset += max(0.1, get_duration_seconds(part))

        transcript_full = "\n\n".join([t for t in full_text_parts if t]).strip()
        total = 0.0
        it_total = 0.0
        en_total = 0.0
        for seg in segments:
            duration = max(0.1, float(seg["end"]) - float(seg["start"]))
            total += duration
            if seg["lang"] == "it":
                it_total += duration
            else:
                en_total += duration

        if total == 0:
            total = max(1.0, float(len(transcript_full)))
            it_total = total if segments and segments[0]["lang"] == "it" else 0.0
            en_total = total - it_total

        transcript_json = {
            "full_text": transcript_full,
            "segments": segments,
            "lang_summary": {"it_ratio": it_total / total, "en_ratio": en_total / total},
            "transcript_en": " ".join([t for t in transcript_en_parts if t]).strip(),
            "transcript_it": " ".join([t for t in transcript_it_parts if t]).strip(),
        }

        repo.save_transcript(
            lecture_id,
            transcript_full,
            transcript_json,
            transcript_json["transcript_en"],
            transcript_json["transcript_it"],
        )

        course_type = course.course_type if course and course.course_type else "standard"
        if course_type == "business_english":
            step = "summarizing"
            repo.update_lecture_status(lecture_id, "summarizing")
            if chat_id:
                await app.bot.send_message(chat_id=chat_id, text=MSG_BE_SUMMARY)

            business_json = build_business_english_output(transcript_json, settings)
            italian_summary = business_json.get("italian_summary", {})
            short_text, full_text = build_text_summaries(italian_summary)
            tables_json = json.dumps(business_json, ensure_ascii=False)
            repo.save_summary(lecture_id, short_text, full_text, tables_json, business_json)
            repo.save_business_english(lecture_id, business_json)

            step = "exporting"
            repo.update_lecture_status(lecture_id, "exporting")
            if chat_id:
                await app.bot.send_message(chat_id=chat_id, text=MSG_BE_ENGLISH)
                await app.bot.send_message(chat_id=chat_id, text=MSG_BE_PAIRS)
                await app.bot.send_message(chat_id=chat_id, text=MSG_BE_EXPORT)

            file_base = safe_filename(course.title if course else "corso", lecture.number, today_str())
            docx_path = settings.export_dir / f"{file_base}.docx"
            pdf_path = settings.export_dir / f"{file_base}.pdf"

            export_business_docx(business_json, docx_path)
            export_business_pdf(business_json, pdf_path)
            repo.save_artifacts(lecture_id, str(docx_path), str(pdf_path))

            repo.update_lecture_status(lecture_id, "ready")
            if chat_id:
                await app.bot.send_message(chat_id=chat_id, text="Elaborazione completata. Modalita' Business English.")
                await app.bot.send_message(chat_id=chat_id, text=short_text)
                with open(docx_path, "rb") as f_docx:
                    await app.bot.send_document(chat_id=chat_id, document=f_docx)
                with open(pdf_path, "rb") as f_pdf:
                    await app.bot.send_document(chat_id=chat_id, document=f_pdf)
                await app.bot.send_message(
                    chat_id=chat_id,
                    text="Azioni:",
                    reply_markup=result_keyboard(lecture_id),
                )
        else:
            step = "summarizing"
            repo.update_lecture_status(lecture_id, "summarizing")
            if chat_id:
                await app.bot.send_message(chat_id=chat_id, text="Generazione del sommario...")

            summary = summarize_transcript(transcript_json, settings)
            short_text, full_text = build_text_summaries_multilang(summary)
            tables_json = json.dumps(summary, ensure_ascii=False)
            repo.save_summary(lecture_id, short_text, full_text, tables_json, summary)

            step = "exporting"
            repo.update_lecture_status(lecture_id, "exporting")
            if chat_id:
                await app.bot.send_message(chat_id=chat_id, text="Creo DOCX e PDF...")

            file_base = safe_filename(course.title if course else "corso", lecture.number, today_str())
            docx_path = settings.export_dir / f"{file_base}.docx"
            pdf_path = settings.export_dir / f"{file_base}.pdf"

            export_docx(summary, docx_path)
            export_pdf(summary, pdf_path)
            repo.save_artifacts(lecture_id, str(docx_path), str(pdf_path))

            repo.update_lecture_status(lecture_id, "ready")
            if chat_id:
                ordering = summary.get("meta", {}).get("ordering", ["it"])
                langs_label = "/".join(["Italiano" if l == "it" else "English" for l in ordering])
                await app.bot.send_message(chat_id=chat_id, text=f"Elaborazione completata. Contenuti rilevati: {langs_label}.")
                await app.bot.send_message(chat_id=chat_id, text=short_text)
                with open(docx_path, "rb") as f_docx:
                    await app.bot.send_document(chat_id=chat_id, document=f_docx)
                with open(pdf_path, "rb") as f_pdf:
                    await app.bot.send_document(chat_id=chat_id, document=f_pdf)
                await app.bot.send_message(
                    chat_id=chat_id,
                    text="Azioni:",
                    reply_markup=result_keyboard(lecture_id),
                )
    except Exception as exc:
        repo.update_lecture_status(lecture_id, "error", str(exc), step)
        raise

    try:
        for part in parts:
            part.unlink(missing_ok=True)
        if tmp_path and tmp_path not in parts:
            tmp_path.unlink(missing_ok=True)
    except Exception:
        if tmp_path:
            logger.warning("Impossibile eliminare il file temporaneo: %s", tmp_path)