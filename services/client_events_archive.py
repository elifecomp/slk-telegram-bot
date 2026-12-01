from __future__ import annotations

import json
import time
from datetime import datetime, timezone, timedelta
from html import escape
from pathlib import Path
from typing import Any

_ARCHIVE_FILE = Path(__file__).resolve().parent.parent / "data" / "client_events_archive.json"
_MAX_AGE_SECONDS = 3 * 24 * 3600
_MAX_ITEMS = 500
_MSK = timezone(timedelta(hours=3))


def _load_raw() -> list[dict[str, Any]]:
    if not _ARCHIVE_FILE.is_file():
        return []
    try:
        data = json.loads(_ARCHIVE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_raw(items: list[dict[str, Any]]) -> None:
    _ARCHIVE_FILE.parent.mkdir(parents=True, exist_ok=True)
    _ARCHIVE_FILE.write_text(
        json.dumps(items[-_MAX_ITEMS:], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _prune(items: list[dict[str, Any]], now_ts: float | None = None) -> list[dict[str, Any]]:
    now = time.time() if now_ts is None else now_ts
    cutoff = now - _MAX_AGE_SECONDS
    kept: list[dict[str, Any]] = []
    for item in items:
        try:
            ts = float(item.get("ts", 0))
        except (TypeError, ValueError):
            continue
        if ts >= cutoff:
            kept.append(item)
    return kept


def record_client_event(
    category: str,
    title: str,
    details: str = "",
    client_label: str = "",
) -> None:
    now = time.time()
    items = _prune(_load_raw(), now)
    items.append(
        {
            "ts": now,
            "category": str(category or "Событие").strip(),
            "title": str(title or "").strip(),
            "details": str(details or "").strip(),
            "client": str(client_label or "").strip(),
        }
    )
    _save_raw(items)


def get_recent_client_events(days: int = 3, limit: int = 50) -> list[dict[str, Any]]:
    now = time.time()
    cutoff = now - max(1, int(days)) * 24 * 3600
    items = _prune(_load_raw(), now)
    _save_raw(items)
    recent = [it for it in items if float(it.get("ts", 0)) >= cutoff]
    recent.sort(key=lambda x: float(x.get("ts", 0)), reverse=True)
    return recent[:limit]


def format_archive_messages(events: list[dict[str, Any]], days: int = 3, max_len: int = 3600) -> list[str]:
    header = (
        f"🗂 <b>АРХИВ СООБЩЕНИЙ КЛИЕНТОВ (ЗА {days} ДНЯ)</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
    )
    if not events:
        return [
            header
            + "За последние 3 дня событий по клиентам не зафиксировано.\n"
            "Здесь будут собираться изменения подписок, тарифов, сроков, трафика и входы в бот."
        ]

    chunks: list[str] = []
    current = header

    for idx, ev in enumerate(events, start=1):
        ts = float(ev.get("ts", 0))
        dt_str = datetime.fromtimestamp(ts, tz=_MSK).strftime("%d.%m %H:%M")
        cat = escape(str(ev.get("category") or "Событие"))
        title = escape(str(ev.get("title") or ""))
        client = escape(str(ev.get("client") or ""))
        details = escape(str(ev.get("details") or ""))

        entry = f"<b>{idx}. [{dt_str} МСК] {cat}</b>"
        if client:
            entry += f" — <code>{client}</code>"
        entry += "\n"
        if title:
            entry += f"{title}\n"
        if details:
            entry += f"<i>{details}</i>\n"
        entry += "— — — — — — — — — —\n"

        if len(current) + len(entry) > max_len:
            chunks.append(current.rstrip())
            current = header + entry
        else:
            current += entry

    if current.strip():
        chunks.append(current.rstrip())
    return chunks
