from telegram import ReplyKeyboardMarkup, InlineKeyboardMarkup, InlineKeyboardButton


def skip_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([["Salta"]], one_time_keyboard=True, resize_keyboard=True)


def result_keyboard(lecture_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("📄 PDF", callback_data=f"artifact:pdf:{lecture_id}"),
                InlineKeyboardButton("📝 DOCX", callback_data=f"artifact:docx:{lecture_id}"),
            ],
            [InlineKeyboardButton("📚 Elenco lezioni", callback_data="list")],
        ]
    )


def course_keyboard(titles: list[str]) -> ReplyKeyboardMarkup:
    rows = [[title] for title in titles]
    return ReplyKeyboardMarkup(rows, one_time_keyboard=True, resize_keyboard=True)


def yes_no_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([["Si", "No"]], one_time_keyboard=True, resize_keyboard=True)


def coursetype_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([["Standard", "Business English"]], one_time_keyboard=True, resize_keyboard=True)


def draft_choice_keyboard(lecture_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🔁 Riprova con file non elaborato", callback_data=f"draft:retry:{lecture_id}")],
            [InlineKeyboardButton("📎 Carica nuovo file", callback_data="draft:new")],
            [InlineKeyboardButton("🗑️ Elimina bozza", callback_data=f"draft:delete:{lecture_id}")],
        ]
    )
