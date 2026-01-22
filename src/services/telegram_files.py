from __future__ import annotations

from pathlib import Path
import requests


def get_file_path(token: str, file_id: str) -> str:
    url = f"https://api.telegram.org/bot{token}/getFile"
    resp = requests.get(url, params={"file_id": file_id}, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        raise RuntimeError(f"Errore getFile: {data}")
    return data["result"]["file_path"]


def download_file(token: str, file_id: str, dest_path: Path) -> Path:
    file_path = get_file_path(token, file_id)
    url = f"https://api.telegram.org/file/bot{token}/{file_path}"
    resp = requests.get(url, timeout=300)
    resp.raise_for_status()
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_bytes(resp.content)
    return dest_path
