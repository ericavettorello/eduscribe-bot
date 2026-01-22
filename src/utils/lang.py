import re
from typing import Optional

ITALIAN_STOPWORDS = {
    "il", "lo", "la", "i", "gli", "le", "un", "una", "uno",
    "e", "o", "ma", "per", "di", "da", "in", "su", "con",
    "che", "non", "si", "come", "piu", "più", "anche", "qui",
    "quindi", "poi", "perche", "perché", "mentre", "dunque",
}

ENGLISH_STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "of", "to", "in",
    "on", "with", "for", "that", "this", "not", "is", "are",
    "was", "were", "as", "so", "because", "then", "also",
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-ZÀ-ÿ']+", text.lower())
    return tokens


def detect_language_heuristic(text: str) -> Optional[str]:
    tokens = _tokenize(text)
    if len(tokens) < 3:
        return None

    it_score = sum(1 for t in tokens if t in ITALIAN_STOPWORDS)
    en_score = sum(1 for t in tokens if t in ENGLISH_STOPWORDS)

    if it_score == 0 and en_score == 0:
        return None
    if it_score > en_score:
        return "it"
    if en_score > it_score:
        return "en"
    return None


def mostly_language(text: str, lang: str) -> bool:
    tokens = _tokenize(text)
    if not tokens:
        return False

    if lang == "it":
        score = sum(1 for t in tokens if t in ITALIAN_STOPWORDS)
    else:
        score = sum(1 for t in tokens if t in ENGLISH_STOPWORDS)

    return score >= max(2, len(tokens) * 0.05)
