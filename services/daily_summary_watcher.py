import asyncio
import json
import logging
import sqlite3
from datetime import datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo
from contextlib import closing

from aiogram import Bot

from api.panel_client import Panel3XUIClient
from config import ADMIN_ID, ADMIN_IDS
from services.clients_db import list_clients, resolve_clients_db_path
from services.tariff_plans import resolve_tariff_name

logger = logging.getLogger(__name__)
MSK_TZ = ZoneInfo("Europe/Moscow")

MONTHS_RU_GENITIVE = {
    1: "января",
    2: "февраля",
    3: "марта",
    4: "апреля",
    5: "мая",
    6: "июня",
    7: "июля",
    8: "августа",
    9: "сентября",
    10: "октября",
    11: "ноября",
    12: "декабря",
}


def _fmt_date_ru(dt: datetime) -> str:
    month_word = MONTHS_RU_GENITIVE.get(dt.month, "")
    return f"{dt.day} {month_word} {dt.year}"


def _fmt_gb(num_bytes: float) -> str:
    gb = max(0.0, float(num_bytes or 0)) / (1024 ** 3)
    return f"{gb:.2f} ГБ"


def _parse_settings_dict(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    return {}


def _connect_db() -> sqlite3.Connection:
    conn = sqlite3.connect(resolve_clients_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_table() -> None:
    with closing(_connect_db()) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_traffic_snapshots (
                tg_id INTEGER PRIMARY KEY,
                last_up REAL NOT NULL DEFAULT 0,
                last_down REAL NOT NULL DEFAULT 0,
                last_sent_date TEXT,
                updated_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_summary_prefs (
                tg_id INTEGER PRIMARY KEY,
                enabled INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS admin_daily_summary_log (
                sent_date TEXT PRIMARY KEY,
                sent_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS admin_summary_archive (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sent_date TEXT NOT NULL,
                sent_at TEXT NOT NULL,
                active_users INTEGER NOT NULL DEFAULT 0,
                day_in_bytes REAL NOT NULL DEFAULT 0,
                day_out_bytes REAL NOT NULL DEFAULT 0,
                day_total_bytes REAL NOT NULL DEFAULT 0,
                summary_text TEXT NOT NULL
            )
            """
        )
        conn.commit()


def _get_admin_targets() -> list[int]:
    targets: list[int] = []
    seen: set[int] = set()
    raw_candidates = list(ADMIN_IDS or [])
    if ADMIN_ID:
        raw_candidates.append(ADMIN_ID)
    for item in raw_candidates:
        try:
            uid = int(item)
        except (TypeError, ValueError):
            continue
        if uid > 0 and uid not in seen:
            seen.add(uid)
            targets.append(uid)
    return targets


def is_daily_summary_enabled(tg_id: int) -> bool:
    _ensure_table()
    with closing(_connect_db()) as conn:
        row = conn.execute(
            "SELECT enabled FROM daily_summary_prefs WHERE tg_id = ?",
            (int(tg_id),),
        ).fetchone()
    if row is None:
        return True
    return bool(row["enabled"])


def set_daily_summary_enabled(tg_id: int, enabled: bool) -> bool:
    _ensure_table()
    now_iso = datetime.now(MSK_TZ).isoformat()
    val = 1 if enabled else 0
    with closing(_connect_db()) as conn:
        conn.execute(
            """
            INSERT INTO daily_summary_prefs (tg_id, enabled, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(tg_id) DO UPDATE SET
                enabled = excluded.enabled,
                updated_at = excluded.updated_at
            """,
            (int(tg_id), val, now_iso),
        )
        conn.commit()
    return bool(enabled)


def _get_snapshot(tg_id: int) -> dict | None:
    with closing(_connect_db()) as conn:
        row = conn.execute(
            """
            SELECT tg_id, last_up, last_down, last_sent_date, updated_at
            FROM daily_traffic_snapshots
            WHERE tg_id = ?
            """,
            (int(tg_id),),
        ).fetchone()
    return dict(row) if row else None


def _upsert_snapshot(tg_id: int, up: float, down: float, last_sent_date: str | None = None) -> None:
    now_iso = datetime.now(MSK_TZ).isoformat()
    with closing(_connect_db()) as conn:
        if last_sent_date is not None:
            conn.execute(
                """
                INSERT INTO daily_traffic_snapshots (tg_id, last_up, last_down, last_sent_date, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(tg_id) DO UPDATE SET
                    last_up = excluded.last_up,
                    last_down = excluded.last_down,
                    last_sent_date = excluded.last_sent_date,
                    updated_at = excluded.updated_at
                """,
                (int(tg_id), float(up), float(down), str(last_sent_date), now_iso),
            )
        else:
            conn.execute(
                """
                INSERT INTO daily_traffic_snapshots (tg_id, last_up, last_down, last_sent_date, updated_at)
                VALUES (?, ?, ?, NULL, ?)
                ON CONFLICT(tg_id) DO UPDATE SET
                    last_up = excluded.last_up,
                    last_down = excluded.last_down,
                    updated_at = excluded.updated_at
                """,
                (int(tg_id), float(up), float(down), now_iso),
            )
        conn.commit()


def _has_sent_admin_summary(date_key: str) -> bool:
    with closing(_connect_db()) as conn:
        row = conn.execute(
            "SELECT 1 FROM admin_daily_summary_log WHERE sent_date = ? LIMIT 1",
            (str(date_key),),
        ).fetchone()
    return row is not None


def _mark_admin_summary_sent(date_key: str) -> None:
    now_iso = datetime.now(MSK_TZ).isoformat()
    with closing(_connect_db()) as conn:
        conn.execute(
            """
            INSERT INTO admin_daily_summary_log (sent_date, sent_at)
            VALUES (?, ?)
            ON CONFLICT(sent_date) DO UPDATE SET
                sent_at = excluded.sent_at
            """,
            (str(date_key), now_iso),
        )
        conn.commit()


def save_admin_summary_to_archive(
    date_key: str,
    active_users: int,
    day_in_bytes: float,
    day_out_bytes: float,
    day_total_bytes: float,
    summary_text: str,
) -> None:
    now_iso = datetime.now(MSK_TZ).isoformat()
    with closing(_connect_db()) as conn:
        conn.execute(
            """
            INSERT INTO admin_summary_archive (
                sent_date, sent_at, active_users, day_in_bytes, day_out_bytes, day_total_bytes, summary_text
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(date_key),
                now_iso,
                int(active_users),
                float(day_in_bytes),
                float(day_out_bytes),
                float(day_total_bytes),
                str(summary_text),
            ),
        )
        conn.commit()


def _extract_server_label(inbound: dict) -> str:
    for key in ("remark", "tag", "title", "name"):
        val = inbound.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    port = inbound.get("port")
    return f"Inbound #{port}" if port is not None else "Inbound"


def _collect_panel_client_data(inbounds: list[dict]) -> dict[str, dict]:
    by_email: dict[str, dict] = {}
    for ib in inbounds or []:
        if not isinstance(ib, dict):
            continue
        if ib.get("enable") is False:
            continue
        srv_label = _extract_server_label(ib)
        clients = ib.get("clientStats")
        if not isinstance(clients, list):
            clients = ib.get("clients")
        if not isinstance(clients, list):
            continue

        for cl in clients:
            if not isinstance(cl, dict):
                continue
            email = str(cl.get("email") or "").strip()
            if not email:
                continue
            enabled = cl.get("enable", True)
            if enabled is False:
                continue

            entry = by_email.setdefault(
                email,
                {
                    "up": 0.0,
                    "down": 0.0,
                    "limit": 0.0,
                    "servers": [],
                    "in_any_inbound": False,
                },
            )
            entry["in_any_inbound"] = True
            try:
                entry["up"] += float(cl.get("up") or 0)
            except (TypeError, ValueError):
                pass
            try:
                entry["down"] += float(cl.get("down") or 0)
            except (TypeError, ValueError):
                pass
            try:
                total_lim = float(cl.get("total") or 0)
                if total_lim > entry["limit"]:
                    entry["limit"] = total_lim
            except (TypeError, ValueError):
                pass
            if srv_label not in entry["servers"]:
                entry["servers"].append(srv_label)

    return by_email


def _build_daily_summary_card(
    now_msk: datetime,
    servers: list[str],
    day_in_bytes: float,
    day_out_bytes: float,
    day_total_bytes: float,
    limit_bytes: float,
    used_total_bytes: float,
    has_baseline: bool,
    user_header: str | None = None,
) -> str:
    today_str = _fmt_date_ru(now_msk)
    yesterday_str = _fmt_date_ru(now_msk - timedelta(days=1))

    lines = [
        f"Сегодня <b>{escape(today_str)}</b>.",
        "Сводка вашей подписки за сутки" if not user_header else f"Сводка пользователя ({escape(user_header)}) за сутки",
        f"С <b>{escape(yesterday_str)}</b> по <b>{escape(today_str)}</b>",
        "",
        "<b>Активные сервера</b>",
    ]
    if servers:
        for srv in servers:
            lines.append(f"• <b>{escape(srv)}</b>")
    else:
        lines.append("• Нет активных инбаундов")

    lines.extend(["", "<b>Трафик за сутки потрачен</b>"])
    if has_baseline:
        lines.extend([
            f"Входящий: <code>{_fmt_gb(day_in_bytes)}</code>",
            f"Исходящий: <code>{_fmt_gb(day_out_bytes)}</code>",
            f"Всего: <code>{_fmt_gb(day_total_bytes)}</code>",
        ])
    else:
        lines.append("Базовый замер зафиксирован сегодня — точный расход за сутки появится завтра утром.")

    tariff_title = resolve_tariff_name(limit_bytes)
    tariff_suffix = f" тариф <b>{escape(tariff_title)}</b>" if tariff_title else ""

    lines.extend(["", "<b>Остаток трафика</b>"])
    if limit_bytes > 0:
        remain_bytes = max(0.0, limit_bytes - used_total_bytes)
        lines.extend([
            f"Всего: <code>{_fmt_gb(limit_bytes)}</code>{tariff_suffix}",
            f"Потрачено: <code>{_fmt_gb(used_total_bytes)}</code>",
            f"Остаток: <code>{_fmt_gb(remain_bytes)}</code>",
        ])
    else:
        lines.extend([
            f"Всего: <b>Безлимит</b>{tariff_suffix}",
            f"Потрачено: <code>{_fmt_gb(used_total_bytes)}</code>",
            "Остаток: <b>—</b>",
        ])

    lines.extend([
        "",
        "<i>Информация предоставлена агентом бота SLK</i>",
    ])
    return "\n".join(lines)


def _format_user_label(row: dict, tg_id: int, logins: list[str]) -> str:
    parts: list[str] = []
    for field in ("full_name", "name", "username"):
        val = str(row.get(field) or "").strip()
        if val and val not in parts:
            parts.append(val)
    if logins:
        parts.append(", ".join(logins))
    parts.append(f"ID {tg_id}")
    return " • ".join(parts)


async def _send_admin_messages(bot: Bot, admin_id: int, messages: list[str]) -> None:
    for text in messages:
        for chunk in _split_tg_message(text):
            await bot.send_message(chat_id=admin_id, text=chunk, parse_mode="HTML")
            await asyncio.sleep(0.05)


def _split_tg_message(text: str, max_len: int = 3900) -> list[str]:
    if len(text) <= max_len:
        return [text]
    chunks: list[str] = []
    current: list[str] = []
    cur_len = 0
    for line in text.split("\n"):
        add_len = len(line) + (1 if current else 0)
        if cur_len + add_len > max_len and current:
            chunks.append("\n".join(current))
            current = [line]
            cur_len = len(line)
        else:
            current.append(line)
            cur_len += add_len
    if current:
        chunks.append("\n".join(current))
    return chunks


async def send_daily_summaries(bot: Bot, now_msk: datetime | None = None) -> int:
    """Формирует и отправляет утреннюю сводку активным клиентам и администраторам."""
    _ensure_table()
    now_dt = now_msk or datetime.now(MSK_TZ)
    today_key = now_dt.strftime("%Y-%m-%d")

    clients = list_clients(limit=100000)
    if not clients:
        return 0

    panel = Panel3XUIClient()
    resp = await panel.get_api("/inbounds/list")
    if not resp.get("success") or not isinstance(resp.get("obj"), list):
        logger.warning("Daily summary: не удалось получить /inbounds/list")
        return 0

    panel_map = _collect_panel_client_data(resp["obj"])
    sent_total = 0
    admin_cards: list[str] = []
    total_day_in = 0.0
    total_day_out = 0.0
    total_day_all = 0.0
    active_users_count = 0

    for row in clients:
        if row.get("is_active", 1) == 0:
            continue
        raw_tg = row.get("telegram_id")
        try:
            tg_id = int(raw_tg)
        except (TypeError, ValueError):
            continue
        if tg_id <= 0:
            continue

        logins = [
            str(row.get("login") or "").strip(),
            str(row.get("login2") or "").strip(),
        ]
        logins = [x for x in logins if x]
        if not logins:
            continue

        matched_entries = [panel_map[lg] for lg in logins if lg in panel_map and panel_map[lg].get("in_any_inbound")]
        if not matched_entries:
            continue

        cur_up = sum(float(e.get("up") or 0) for e in matched_entries)
        cur_down = sum(float(e.get("down") or 0) for e in matched_entries)
        limit_bytes = max((float(e.get("limit") or 0) for e in matched_entries), default=0.0)

        servers: list[str] = []
        for e in matched_entries:
            for srv in e.get("servers") or []:
                if srv not in servers:
                    servers.append(srv)

        snap = _get_snapshot(tg_id)
        already_sent_user = bool(snap and str(snap.get("last_sent_date") or "") == today_key)

        has_baseline = snap is not None and str(snap.get("last_sent_date") or "") != ""
        if snap is not None and has_baseline:
            prev_up = float(snap.get("last_up") or 0)
            prev_down = float(snap.get("last_down") or 0)
            day_out = (cur_up - prev_up) if cur_up >= prev_up else cur_up
            day_in = (cur_down - prev_down) if cur_down >= prev_down else cur_down
        elif snap is not None:
            prev_up = float(snap.get("last_up") or 0)
            prev_down = float(snap.get("last_down") or 0)
            day_out = (cur_up - prev_up) if cur_up >= prev_up else cur_up
            day_in = (cur_down - prev_down) if cur_down >= prev_down else cur_down
            has_baseline = True
        else:
            day_out = 0.0
            day_in = 0.0

        day_in_clamped = max(0.0, day_in)
        day_out_clamped = max(0.0, day_out)
        day_total = day_in_clamped + day_out_clamped
        used_total = max(0.0, cur_up) + max(0.0, cur_down)

        active_users_count += 1
        if has_baseline:
            total_day_in += day_in_clamped
            total_day_out += day_out_clamped
            total_day_all += day_total

        user_label = _format_user_label(row, tg_id, logins)
        tariff_title = resolve_tariff_name(limit_bytes)
        tariff_suffix = f" тариф <b>{escape(tariff_title)}</b>" if tariff_title else ""
        srv_inline = ", ".join(f"<b>{escape(s)}</b>" for s in servers) if servers else "нет активных инбаундов"
        if has_baseline:
            day_line = (
                f"За сутки: вх. <code>{_fmt_gb(day_in_clamped)}</code> / "
                f"исх. <code>{_fmt_gb(day_out_clamped)}</code> / "
                f"всего <code>{_fmt_gb(day_total)}</code>"
            )
        else:
            day_line = "За сутки: базовый замер зафиксирован сегодня"
        if limit_bytes > 0:
            remain_bytes = max(0.0, limit_bytes - used_total)
            rem_line = (
                f"Лимит: <code>{_fmt_gb(limit_bytes)}</code>{tariff_suffix} | "
                f"потрачено <code>{_fmt_gb(used_total)}</code> | "
                f"остаток <code>{_fmt_gb(remain_bytes)}</code>"
            )
        else:
            rem_line = (
                f"Лимит: <b>Безлимит</b>{tariff_suffix} | "
                f"потрачено <code>{_fmt_gb(used_total)}</code> | "
                f"остаток <b>—</b>"
            )
        admin_cards.append(
            "\n".join([
                f"👤 <b>{escape(user_label)}</b>",
                f"Серверы: {srv_inline}",
                day_line,
                rem_line,
            ])
        )

        if already_sent_user:
            continue
        if not is_daily_summary_enabled(tg_id):
            continue

        card_text = _build_daily_summary_card(
            now_msk=now_dt,
            servers=servers,
            day_in_bytes=day_in_clamped,
            day_out_bytes=day_out_clamped,
            day_total_bytes=day_total,
            limit_bytes=limit_bytes,
            used_total_bytes=used_total,
            has_baseline=has_baseline,
        )

        try:
            await bot.send_message(chat_id=tg_id, text=card_text, parse_mode="HTML")
            _upsert_snapshot(tg_id, cur_up, cur_down, last_sent_date=today_key)
            sent_total += 1
        except Exception as exc:
            logger.warning("Daily summary: не удалось отправить клиенту %s: %s", tg_id, exc)
            _upsert_snapshot(tg_id, cur_up, cur_down, last_sent_date=today_key)

        await asyncio.sleep(0.05)

    admin_targets = _get_admin_targets()
    if admin_targets and not _has_sent_admin_summary(today_key):
        today_str = _fmt_date_ru(now_dt)
        yesterday_str = _fmt_date_ru(now_dt - timedelta(days=1))
        overview = "\n".join([
            f"Сегодня <b>{escape(today_str)}</b>.",
            "<b>Общая сводка по всем пользователям бота за сутки</b>",
            f"С <b>{escape(yesterday_str)}</b> по <b>{escape(today_str)}</b>",
            "",
            f"Активных пользователей с инбаундами: <code>{active_users_count}</code>",
            f"Входящий за сутки: <code>{_fmt_gb(total_day_in)}</code>",
            f"Исходящий за сутки: <code>{_fmt_gb(total_day_out)}</code>",
            f"Всего за сутки: <code>{_fmt_gb(total_day_all)}</code>",
        ])
        single_admin_card = "\n\n".join(
            [overview] + admin_cards + ["<i>Информация предоставлена агентом бота SLK</i>"]
        )
        admin_messages = [single_admin_card]
        sent_to_any_admin = False
        # Отправка ежедневной сводки администраторам отключена
        # for admin_id in admin_targets:
        #     try:
        #         await _send_admin_messages(bot, admin_id, admin_messages)
        #         sent_to_any_admin = True
        #     except Exception as exc:
        #         logger.warning("Daily summary: не удалось отправить админу %s: %s", admin_id, exc)
        if sent_to_any_admin:
            _mark_admin_summary_sent(today_key)
            save_admin_summary_to_archive(
                date_key=today_key,
                active_users=active_users_count,
                day_in_bytes=total_day_in,
                day_out_bytes=total_day_out,
                day_total_bytes=total_day_all,
                summary_text=single_admin_card,
            )

    return sent_total


async def watch_daily_summary_loop(bot: Bot, poll_seconds: int = 30) -> None:
    """Ежедневно в 08:00 по МСК (Europe/Moscow) отправляет сводку за сутки."""
    _ensure_table()
    while True:
        try:
            now_msk = datetime.now(MSK_TZ)
            today_key = now_msk.strftime("%Y-%m-%d")
            if (now_msk.hour, now_msk.minute) >= (8, 0):
                with closing(_connect_db()) as conn:
                    already_any_user = conn.execute(
                        "SELECT 1 FROM daily_traffic_snapshots WHERE last_sent_date = ? LIMIT 1",
                        (today_key,),
                    ).fetchone()
                already_admin = _has_sent_admin_summary(today_key)
                if not already_any_user or not already_admin:
                    await send_daily_summaries(bot, now_msk=now_msk)
            await asyncio.sleep(poll_seconds)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.warning("Ошибка в наблюдателе ежедневной сводки: %s", exc)
            await asyncio.sleep(poll_seconds)
