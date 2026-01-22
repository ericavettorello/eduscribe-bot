from __future__ import annotations

import json
from pathlib import Path
from openai import OpenAI

from src.config import Settings
import logging
from src.utils.lang import mostly_language
logger = logging.getLogger(__name__)


def group_segments(segments: list[dict]) -> list[dict]:
    grouped: list[dict] = []
    for seg in segments:
        if not seg.get("text"):
            continue
        if not grouped or grouped[-1]["lang"] != seg["lang"]:
            grouped.append(
                {
                    "lang": seg["lang"],
                    "start": seg["start"],
                    "end": seg["end"],
                    "text": seg["text"].strip(),
                }
            )
        else:
            grouped[-1]["end"] = seg["end"]
            grouped[-1]["text"] = f"{grouped[-1]['text']} {seg['text'].strip()}".strip()
    return grouped


def _build_prompt(lang: str, system_prompt_it: str, system_prompt_en: str, user_prompt_it: str, user_prompt_en: str) -> tuple[str, str]:
    if lang == "en":
        return system_prompt_en, user_prompt_en
    return system_prompt_it, user_prompt_it


def _summarize_one(client: OpenAI, text: str, lang: str, prompts: dict, settings: Settings, extra_instruction: str | None = None) -> dict:
    system_prompt, user_prompt = _build_prompt(
        lang,
        prompts["system_it"],
        prompts["system_en"],
        prompts["user_it"],
        prompts["user_en"],
    )
    if extra_instruction:
        user_prompt = f"{user_prompt}\n\n{extra_instruction}"
    input_text = f"{user_prompt}\n\nTRANSCRIPT:\n{text}" if lang == "en" else f"{user_prompt}\n\nTRASCRIZIONE:\n{text}"
    response = client.responses.create(
        model=settings.llm_model,
        input=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": input_text},
        ],
    )

    output_text = (response.output_text or "").strip()
    if not output_text:
        try:
            output_text = response.output[0].content[0].text.strip()  # type: ignore[attr-defined]
        except Exception:
            output_text = ""
    if "{" in output_text and "}" in output_text:
        output_text = output_text[output_text.find("{") : output_text.rfind("}") + 1]
    return json.loads(output_text)


def _read_prompt(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def summarize_transcript(transcript: dict, settings: Settings) -> dict:
    base_dir = Path(__file__).resolve().parents[1]
    prompts = {
        "system_it": _read_prompt(base_dir / "prompts" / "system_prompt.txt"),
        "user_it": _read_prompt(base_dir / "prompts" / "summarization_prompt.txt"),
        "system_en": _read_prompt(base_dir / "prompts" / "system_prompt_en.txt"),
        "user_en": _read_prompt(base_dir / "prompts" / "summarization_prompt_en.txt"),
    }

    segments = transcript.get("segments", [])
    grouped = group_segments(segments)
    client = OpenAI(api_key=settings.openai_api_key)

    lang_order = []
    for seg in grouped:
        if seg["lang"] not in lang_order:
            lang_order.append(seg["lang"])
    lang_order = [l for l in lang_order if l in {"it", "en"}]

    chunks_by_lang = {"it": [], "en": []}
    for seg in grouped:
        if seg["lang"] in chunks_by_lang:
            chunks_by_lang[seg["lang"]].append(seg["text"])

    summaries: dict = {"meta": {"it_present": False, "en_present": False, "ordering": lang_order or ["it"]}}
    for lang, chunks in chunks_by_lang.items():
        if not chunks:
            continue
        summaries[lang] = _summarize_one(client, "\n\n".join(chunks), lang, prompts, settings)
        summaries["meta"][f"{lang}_present"] = True

    # Validate language consistency
    for lang in ("it", "en"):
        if lang in summaries:
            text_blob = " ".join(summaries[lang].get("key_points", []))
            if not mostly_language(text_blob, lang):
                logger.warning("Output non coerente con lingua %s, fallback mono-lingua.", lang)
                summaries.pop(lang, None)
                summaries["meta"][f"{lang}_present"] = False

    if not summaries["meta"]["it_present"] and not summaries["meta"]["en_present"]:
        lang_summary = transcript.get("lang_summary", {"it_ratio": 0.5, "en_ratio": 0.5})
        fallback_lang = "it" if lang_summary.get("it_ratio", 0.5) >= lang_summary.get("en_ratio", 0.5) else "en"
        logger.warning("Fallback mono-lingua: %s", fallback_lang)
        summaries[fallback_lang] = _summarize_one(client, transcript.get("full_text", ""), fallback_lang, prompts, settings)
        summaries["meta"][f"{fallback_lang}_present"] = True

    # Fallback to single language if needed
    if summaries["meta"]["it_present"] and not summaries["meta"]["en_present"]:
        summaries["meta"]["ordering"] = ["it"]
    if summaries["meta"]["en_present"] and not summaries["meta"]["it_present"]:
        summaries["meta"]["ordering"] = ["en"]

    return summaries


def detect_translation_pairs(segments: list[dict]) -> list[dict]:
    markers = ("significa", "vuol dire", "in italiano", "cioe", "cioè")
    pairs = []
    for idx, seg in enumerate(segments[:-1]):
        if seg.get("lang") != "en":
            continue
        next_seg = segments[idx + 1]
        if next_seg.get("lang") != "it":
            continue
        gap = max(0.0, float(next_seg.get("start", 0.0)) - float(seg.get("end", 0.0)))
        it_text = (next_seg.get("text") or "").strip()
        if not it_text:
            continue
        is_short = len(it_text) <= 160
        has_marker = any(m in it_text.lower() for m in markers)
        if gap <= 6.0 and (is_short or has_marker):
            pairs.append(
                {
                    "english": (seg.get("text") or "").strip(),
                    "italian": it_text,
                    "en_start": float(seg.get("start", 0.0)),
                    "en_end": float(seg.get("end", 0.0)),
                    "it_start": float(next_seg.get("start", 0.0)),
                    "it_end": float(next_seg.get("end", 0.0)),
                }
            )
    return pairs


def build_business_english_components(segments: list[dict]) -> dict:
    english_full_list = []
    english_full_list_with_time = []
    italian_text_parts = []
    for seg in segments:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        if seg.get("lang") == "en":
            english_full_list.append(text)
            english_full_list_with_time.append(
                {"start": float(seg.get("start", 0.0)), "end": float(seg.get("end", 0.0)), "text": text}
            )
        elif seg.get("lang") == "it":
            italian_text_parts.append(text)
    translation_pairs = detect_translation_pairs(segments)
    return {
        "english_full_list": english_full_list,
        "english_full_list_with_time": english_full_list_with_time,
        "italian_text": " ".join(italian_text_parts).strip(),
        "translation_pairs": translation_pairs,
        "meta": {"en_count": len(english_full_list), "it_count": len(italian_text_parts)},
    }


def build_business_english_output(transcript: dict, settings: Settings) -> dict:
    base_dir = Path(__file__).resolve().parents[1]
    prompts = {
        "system_it": _read_prompt(base_dir / "prompts" / "system_prompt.txt"),
        "user_it": _read_prompt(base_dir / "prompts" / "summarization_prompt.txt"),
        "system_en": _read_prompt(base_dir / "prompts" / "system_prompt_en.txt"),
        "user_en": _read_prompt(base_dir / "prompts" / "summarization_prompt_en.txt"),
    }
    components = build_business_english_components(transcript.get("segments", []))
    client = OpenAI(api_key=settings.openai_api_key)
    if components["italian_text"]:
        italian_summary = _summarize_one(
            client,
            components["italian_text"],
            "it",
            prompts,
            settings,
            extra_instruction="Riassumi SOLO la parte italiana. Mantieni il testo breve e didattico.",
        )
    else:
        italian_summary = {
            "title": "Lezione",
            "outline": [],
            "key_points": [],
            "definitions": [],
            "tables": [],
            "questions": [],
        }
    business = {
        "mode": "business_english",
        "italian_summary": italian_summary,
        "english_full_list": components["english_full_list"],
        "english_full_list_with_time": components["english_full_list_with_time"],
        "translation_pairs": components["translation_pairs"],
        "meta": components["meta"],
    }
    if not validate_business_english_output(business):
        logger.warning("Business English: riassunto italiano non coerente con la lingua.")
    return business


def validate_business_english_output(business: dict) -> bool:
    italian = business.get("italian_summary", {})
    text_blob = " ".join(italian.get("key_points", []))
    return mostly_language(text_blob, "it")


def validate_summary_json_schema_multilang(summary: dict) -> bool:
    def _check_schema(data: dict) -> bool:
        required_keys = {"title", "outline", "key_points", "definitions", "tables", "questions"}
        if not required_keys.issubset(set(data.keys())):
            return False
        if not isinstance(data.get("outline"), list) or not isinstance(data.get("key_points"), list):
            return False
        if not isinstance(data.get("definitions"), list) or not isinstance(data.get("tables"), list):
            return False
        if not isinstance(data.get("questions"), list):
            return False
        return True

    has_it = "it" in summary
    has_en = "en" in summary
    if has_it and not _check_schema(summary["it"]):
        return False
    if has_en and not _check_schema(summary["en"]):
        return False
    return True
