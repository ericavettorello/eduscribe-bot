from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import Iterable, Optional

from sqlalchemy import select, update, desc, or_

from src.db.engine import get_session_factory
from src.db.models import User, Course, Lecture, LectureArtifact
from src.utils.text import slugify


class Repo:
    def __init__(self, database_url: str) -> None:
        self._Session = get_session_factory(database_url)

    @contextmanager
    def session(self):
        session = self._Session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_or_create_user(self, tg_user, tg_chat) -> User:
        with self.session() as s:
            user = s.scalar(select(User).where(User.telegram_user_id == tg_user.id))
            if user:
                user.telegram_chat_id = tg_chat.id
                return user

            user = User(
                telegram_user_id=tg_user.id,
                telegram_chat_id=tg_chat.id,
                username=tg_user.username,
                first_name=tg_user.first_name,
                last_name=tg_user.last_name,
            )
            s.add(user)
            s.flush()
            return user

    def get_or_create_course(self, user_id: int, title: str) -> Course:
        with self.session() as s:
            course = s.scalar(select(Course).where(Course.user_id == user_id, Course.title == title))
            if course:
                return course
            course = Course(user_id=user_id, title=title, course_type="standard")
            s.add(course)
            s.flush()
            return course

    def list_courses(self, user_id: int) -> Iterable[Course]:
        with self.session() as s:
            return list(s.scalars(select(Course).where(Course.user_id == user_id).order_by(Course.title)))

    def set_current_course(self, user_id: int, course_id: int) -> None:
        with self.session() as s:
            s.execute(update(User).where(User.id == user_id).values(current_course_id=course_id))

    def get_current_course(self, user_id: int) -> Optional[Course]:
        with self.session() as s:
            user = s.scalar(select(User).where(User.id == user_id))
            if user is None or user.current_course_id is None:
                return None
            return s.scalar(select(Course).where(Course.id == user.current_course_id))

    def create_lecture(
        self,
        user_id: int,
        course_id: int,
        telegram_file_id: str,
        file_unique_id: Optional[str],
        file_name: Optional[str],
        mime_type: Optional[str],
        file_size: Optional[int],
    ) -> Lecture:
        with self.session() as s:
            lecture = Lecture(
                user_id=user_id,
                course_id=course_id,
                telegram_file_id=telegram_file_id,
                file_unique_id=file_unique_id,
                file_name=file_name,
                mime_type=mime_type,
                file_size=file_size,
                status="uploaded",
                lecture_date=date.today(),
            )
            s.add(lecture)
            s.flush()
            return lecture

    def set_lecture_meta(self, lecture_id: int, number: int, title: Optional[str]) -> None:
        with self.session() as s:
            s.execute(
                update(Lecture)
                .where(Lecture.id == lecture_id)
                .values(number=number, title=title)
            )

    def update_lecture_status(
        self,
        lecture_id: int,
        status: str,
        error_message: Optional[str] = None,
        error_step: Optional[str] = None,
    ) -> None:
        with self.session() as s:
            s.execute(
                update(Lecture)
                .where(Lecture.id == lecture_id)
                .values(status=status, error_message=error_message, error_step=error_step)
            )

    def set_lecture_duration(self, lecture_id: int, duration_seconds: int) -> None:
        with self.session() as s:
            s.execute(
                update(Lecture)
                .where(Lecture.id == lecture_id)
                .values(duration_seconds=duration_seconds)
            )

    def save_transcript(
        self,
        lecture_id: int,
        transcript: str,
        transcript_json: dict,
        transcript_en: str,
        transcript_it: str,
    ) -> None:
        with self.session() as s:
            s.execute(
                update(Lecture)
                .where(Lecture.id == lecture_id)
                .values(transcript_text=transcript)
            )
            s.add(
                LectureArtifact(
                    lecture_id=lecture_id,
                    artifact_type="transcript",
                    content_text=transcript,
                    transcript_json=transcript_json,
                    transcript_en=transcript_en or None,
                    transcript_it=transcript_it or None,
                )
            )

    def save_summary(
        self,
        lecture_id: int,
        summary_short: str,
        summary_full: str,
        tables_json: str,
        summary_json: dict,
    ) -> None:
        with self.session() as s:
            s.execute(
                update(Lecture)
                .where(Lecture.id == lecture_id)
                .values(summary_short=summary_short, summary_full=summary_full, tables_json=tables_json)
            )
            s.add(
                LectureArtifact(
                    lecture_id=lecture_id,
                    artifact_type="summary_short",
                    content_text=summary_short,
                    summary_json=summary_json,
                )
            )
            s.add(
                LectureArtifact(
                    lecture_id=lecture_id,
                    artifact_type="summary_full",
                    content_text=summary_full,
                    summary_json=summary_json,
                )
            )
            s.add(
                LectureArtifact(
                    lecture_id=lecture_id,
                    artifact_type="tables_json",
                    content_json=tables_json,
                    summary_json=summary_json,
                )
            )

    def save_artifacts(self, lecture_id: int, docx_path: str, pdf_path: str) -> None:
        with self.session() as s:
            s.execute(
                update(Lecture)
                .where(Lecture.id == lecture_id)
                .values(docx_path=docx_path, pdf_path=pdf_path)
            )
            s.add(LectureArtifact(lecture_id=lecture_id, artifact_type="docx", path=docx_path))
            s.add(LectureArtifact(lecture_id=lecture_id, artifact_type="pdf", path=pdf_path))

    def save_business_english(self, lecture_id: int, business_json: dict) -> None:
        with self.session() as s:
            s.add(
                LectureArtifact(
                    lecture_id=lecture_id,
                    artifact_type="business_english",
                    business_english_json=business_json,
                    translation_pairs=business_json.get("translation_pairs"),
                )
            )

    def list_lectures(self, course_id: int) -> Iterable[Lecture]:
        with self.session() as s:
            return list(s.scalars(select(Lecture).where(Lecture.course_id == course_id).order_by(Lecture.number)))

    def get_lecture_by_number(self, course_id: int, number: int) -> Optional[Lecture]:
        with self.session() as s:
            return s.scalar(select(Lecture).where(Lecture.course_id == course_id, Lecture.number == number))

    def get_lecture_by_file(
        self,
        user_id: int,
        course_id: int,
        file_unique_id: Optional[str],
        telegram_file_id: str,
    ) -> Optional[Lecture]:
        with self.session() as s:
            if file_unique_id:
                lecture = s.scalar(
                    select(Lecture)
                    .where(
                        Lecture.user_id == user_id,
                        Lecture.course_id == course_id,
                        Lecture.file_unique_id == file_unique_id,
                    )
                    .order_by(desc(Lecture.id))
                )
                if lecture:
                    return lecture
            return s.scalar(
                select(Lecture)
                .where(
                    Lecture.user_id == user_id,
                    Lecture.course_id == course_id,
                    Lecture.telegram_file_id == telegram_file_id,
                )
                .order_by(desc(Lecture.id))
            )

    def get_latest_unfinished_lecture(self, user_id: int, course_id: int, days: int = 7) -> Optional[Lecture]:
        since = datetime.utcnow() - timedelta(days=days)
        with self.session() as s:
            return s.scalar(
                select(Lecture)
                .where(
                    Lecture.user_id == user_id,
                    Lecture.course_id == course_id,
                    Lecture.status.in_(["uploaded", "transcribing", "summarizing", "exporting", "error"]),
                    Lecture.telegram_file_id.isnot(None),
                    or_(Lecture.created_at >= since, Lecture.status == "error"),
                )
                .order_by(desc(Lecture.id))
            )

    def delete_lecture(self, lecture_id: int) -> None:
        with self.session() as s:
            s.query(LectureArtifact).filter(LectureArtifact.lecture_id == lecture_id).delete()
            s.query(Lecture).filter(Lecture.id == lecture_id).delete()

    def get_lecture(self, lecture_id: int) -> Optional[Lecture]:
        with self.session() as s:
            return s.scalar(select(Lecture).where(Lecture.id == lecture_id))

    def get_course(self, course_id: int) -> Optional[Course]:
        with self.session() as s:
            return s.scalar(select(Course).where(Course.id == course_id))

    def set_course_type(self, course_id: int, course_type: str) -> None:
        with self.session() as s:
            s.execute(update(Course).where(Course.id == course_id).values(course_type=course_type))

    def get_course_type(self, course_id: int) -> str:
        with self.session() as s:
            course = s.scalar(select(Course).where(Course.id == course_id))
            return course.course_type if course and course.course_type else "standard"

    def get_user_by_id(self, user_id: int) -> Optional[User]:
        with self.session() as s:
            return s.scalar(select(User).where(User.id == user_id))

    def get_user_lang_mode(self, user_id: int) -> str:
        with self.session() as s:
            user = s.scalar(select(User).where(User.id == user_id))
            return (user.lang_mode if user and user.lang_mode else "auto")

    def set_user_lang_mode(self, user_id: int, lang_mode: str) -> None:
        with self.session() as s:
            s.execute(update(User).where(User.id == user_id).values(lang_mode=lang_mode))
