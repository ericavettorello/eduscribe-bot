from __future__ import annotations

from typing import Dict, List
from openai import OpenAI, BadRequestError

from src.config import Settings
from src.utils.lang import detect_language_heuristic


def _fallback_segments(text: str) -> List[Dict]:
    chunks = [t.strip() for t in text.split(".") if t.strip()]
    segments = []
    start = 0.0
    for chunk in chunks:
        end = start + 10.0
        segments.append({"start": start, "end": end, "text": chunk})
        start = end
    if not segments and text.strip():
        segments = [{"start": 0.0, "end": 10.0, "text": text.strip()}]
    return segments


def _classify_lang_llm(client: OpenAI, text: str, settings: Settings) -> str:
    prompt = (
        "Classifica la lingua del testo. Rispondi SOLO con 'it' o 'en'.\n\n"
        f"TESTO:\n{text}"
    )
    response = client.responses.create(
        model=settings.llm_model,
        input=[{"role": "user", "content": prompt}],
    )
    out = (response.output_text or "").strip().lower()
    if out.startswith("it"):
        return "it"
    if out.startswith("en"):
        return "en"
    return "it"


def transcribe_audio(file_path: str, settings: Settings, lang_mode: str = "auto") -> Dict:
    client = OpenAI(api_key=settings.openai_api_key)
    with open(file_path, "rb") as f:
        kwargs = {
            "model": settings.stt_model,
            "file": f,
            "response_format": "verbose_json",
            "timestamp_granularities": ["segment"],
        }
        if lang_mode in {"it", "en"}:
            kwargs["language"] = lang_mode
        try:
            result = client.audio.transcriptions.create(**kwargs)
        except BadRequestError:
            # Fallback for models that do not support verbose_json
            kwargs.pop("timestamp_granularities", None)
            kwargs["response_format"] = "json"
            result = client.audio.transcriptions.create(**kwargs)

    segments_raw = getattr(result, "segments", None) or _fallback_segments(getattr(result, "text", ""))
    segments: List[Dict] = []
    full_text_parts: List[str] = []
    transcript_en_parts: List[str] = []
    transcript_it_parts: List[str] = []

    last_lang = None
    for seg in segments_raw:
        text = seg.get("text") if isinstance(seg, dict) else getattr(seg, "text", "")
        start = seg.get("start") if isinstance(seg, dict) else getattr(seg, "start", 0.0)
        end = seg.get("end") if isinstance(seg, dict) else getattr(seg, "end", 0.0)

        if lang_mode in {"it", "en"}:
            lang = lang_mode
        else:
            lang = detect_language_heuristic(text)
            if lang is None and len(text.strip()) < 40 and last_lang:
                lang = last_lang
            if lang is None:
                lang = _classify_lang_llm(client, text[:400], settings)

        text_clean = text.strip()
        segments.append({"start": float(start), "end": float(end), "lang": lang, "text": text_clean})
        full_text_parts.append(text_clean)
        if lang == "en":
            transcript_en_parts.append(text_clean)
        else:
            transcript_it_parts.append(text_clean)
        last_lang = lang

    if not segments:
        text = result.text if hasattr(result, "text") else ""
        lang = lang_mode if lang_mode in {"it", "en"} else detect_language_heuristic(text) or "it"
        text_clean = text.strip()
        segments = [{"start": 0.0, "end": 10.0, "lang": lang, "text": text_clean}]
        full_text_parts = [text_clean]
        if lang == "en":
            transcript_en_parts = [text_clean]
            transcript_it_parts = []
        else:
            transcript_it_parts = [text_clean]
            transcript_en_parts = []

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
        total = max(1.0, float(len(" ".join(full_text_parts))))
        it_total = total if segments[0]["lang"] == "it" else 0.0
        en_total = total - it_total

    return {
        "full_text": " ".join(part for part in full_text_parts if part).strip(),
        "segments": segments,
        "lang_summary": {
            "it_ratio": it_total / total,
            "en_ratio": en_total / total,
        },
        "transcript_en": " ".join(transcript_en_parts).strip(),
        "transcript_it": " ".join(transcript_it_parts).strip(),
    }
