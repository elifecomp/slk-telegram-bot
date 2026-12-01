import asyncio
import json
import logging
import re
from html import escape
from pathlib import Path
from typing import Optional

import aiohttp
from aiogram import Bot

from api.status_api import fetch_server_status
from config import ADMIN_IDS

logger = logging.getLogger("panel_release_watcher")

GITHUB_RELEASES_URL = "https://api.github.com/repos/MHSanaei/3x-ui/releases"
STATE_FILE = Path("/opt/SLK_BOT_3X-UI/data/panel_release_state.json")

_cached_latest_version: Optional[str] = None
_cached_release_url: str = "https://github.com/MHSanaei/3x-ui/releases"


def _parse_version_tuple(ver: Optional[str]) -> tuple[int, ...]:
    if not ver:
        return ()
    nums = re.findall(r"\d+", str(ver))
    return tuple(int(n) for n in nums)


def _normalize_tag(tag: Optional[str]) -> Optional[str]:
    if not tag:
        return None
    clean = str(tag).strip()
    if not clean:
        return None
    return clean if clean.lower().startswith("v") else f"v{clean}"


def is_newer_version(latest: Optional[str], current: Optional[str]) -> bool:
    t_latest = _parse_version_tuple(latest)
    t_current = _parse_version_tuple(current)
    if not t_latest or not t_current:
        return False
    length = max(len(t_latest), len(t_current))
    a = t_latest + (0,) * (length - len(t_latest))
    b = t_current + (0,) * (length - len(t_current))
    return a > b


def get_cached_latest_panel_release() -> tuple[Optional[str], str]:
    return _cached_latest_version, _cached_release_url


def _load_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(state: dict) -> None:
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        logger.warning("Не удалось сохранить состояние релизов 3X-UI: %s", exc)


async def fetch_latest_3xui_release() -> tuple[Optional[str], str]:
    global _cached_latest_version, _cached_release_url
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "SLK-BOT-3X-UI-Release-Watcher",
    }
    timeout = aiohttp.ClientTimeout(total=15)
    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            async with session.get(f"{GITHUB_RELEASES_URL}?per_page=10") as resp:
                if resp.status != 200:
                    logger.debug("GitHub releases API вернул статус %s", resp.status)
                    return _cached_latest_version, _cached_release_url
                items = await resp.json()
                if not isinstance(items, list):
                    return _cached_latest_version, _cached_release_url

                for rel in items:
                    if not isinstance(rel, dict):
                        continue
                    if rel.get("draft") or rel.get("prerelease"):
                        continue
                    tag = _normalize_tag(rel.get("tag_name") or rel.get("name"))
                    if tag and _parse_version_tuple(tag):
                        _cached_latest_version = tag
                        html_url = str(rel.get("html_url") or "").strip()
                        if html_url:
                            _cached_release_url = html_url
                        return _cached_latest_version, _cached_release_url
    except Exception as exc:
        logger.debug("Ошибка проверки релизов 3X-UI на GitHub: %s", exc)

    return _cached_latest_version, _cached_release_url


async def _detect_current_panel_version() -> Optional[str]:
    try:
        ok, payload, _ = await fetch_server_status()
        if not ok or not isinstance(payload, dict):
            return None
        data = payload
        if isinstance(data.get("obj"), dict):
            merged = dict(data["obj"])
            for k, v in data.items():
                if k != "obj":
                    merged.setdefault(k, v)
            data = merged
        for key in ("panelVersion", "version", "appVersion", "3xuiVersion", "xuiVersion"):
            val = data.get(key)
            if val not in (None, "", "unknown"):
                return _normalize_tag(val)
    except Exception:
        return None
    return None


async def _notify_admins_new_release(bot: Bot, current_ver: Optional[str], latest_ver: str, url: str) -> None:
    cur_label = escape(current_ver or "неизвестно")
    lat_label = escape(latest_ver)
    safe_url = escape(url)
    text = (
        "🆕 <b>НОВЫЙ РЕЛИЗ ПАНЕЛИ 3X-UI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"• Текущая версия: <code>{cur_label}</code>\n"
        f"• Доступна версия: <code>{lat_label}</code>\n"
        f"• Релизы: <a href=\"{safe_url}\">MHSanaei/3x-ui</a>"
    )
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                chat_id=int(admin_id),
                text=text,
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
        except Exception as exc:
            logger.warning("Не удалось отправить уведомление о релизе 3X-UI админу %s: %s", admin_id, exc)


async def watch_panel_release_loop(bot: Bot, interval_seconds: int = 3600) -> None:
    logger.info("Запущен наблюдатель новых релизов 3X-UI (интервал %s сек.)", interval_seconds)
    await asyncio.sleep(15)
    while True:
        try:
            latest_ver, release_url = await fetch_latest_3xui_release()
            current_ver = await _detect_current_panel_version()
            if latest_ver and is_newer_version(latest_ver, current_ver):
                state = _load_state()
                last_notified = _normalize_tag(state.get("last_notified_version"))
                if last_notified != latest_ver:
                    await _notify_admins_new_release(bot, current_ver, latest_ver, release_url)
                    state["last_notified_version"] = latest_ver
                    state["current_version_at_notify"] = current_ver
                    _save_state(state)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.warning("Ошибка в наблюдателе релизов 3X-UI: %s", exc)

        try:
            await asyncio.sleep(interval_seconds)
        except asyncio.CancelledError:
            break
