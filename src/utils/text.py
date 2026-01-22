import re
import unicodedata
from typing import Any, Dict, Tuple


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or "corso"


def safe_int(value: str) -> int:
    return int(value.strip())


def to_int_or_none(value: str):
    try:
        return int(value.strip())
    except Exception:
        return None


def build_text_summaries(summary: Dict[str, Any]) -> Tuple[str, str]:
    key_points = summary.get("key_points", [])
    outline = summary.get("outline", [])
    title = summary.get("title", "Lezione")

    short = f"{title}\n" + "\n".join(key_points[:5])

    parts = [f"Titolo: {title}", "Schema:"]
    parts.extend([f"- {item}" for item in outline])
    parts.append("Punti chiave:")
    parts.extend([f"- {item}" for item in key_points])

    return short, "\n".join(parts)


def build_text_summaries_multilang(summary: Dict[str, Any]) -> Tuple[str, str]:
    if "meta" not in summary:
        return build_text_summaries(summary)

    ordering = summary.get("meta", {}).get("ordering", ["it"])
    sections = []
    short_parts = []

    for lang in ordering:
        if lang not in summary:
            continue
        data = summary[lang]
        label = "Italiano" if lang == "it" else "English"
        title = data.get("title", "Lezione")
        key_points = data.get("key_points", [])

        short_parts.append(f"[{label}] {title}")
        short_parts.extend(key_points[:3])

        sections.append(f"=== {label} ===")
        sections.append(f"Titolo: {title}")
        sections.append("Punti chiave:")
        sections.extend([f"- {item}" for item in key_points])

    return "\n".join(short_parts), "\n".join(sections)
