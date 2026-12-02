from services.inbound_flags import apply_inbound_country_emojis
from services.custom_emojis import EMOJI_ADMIN_ONLINE_HTML
from html import escape
from aiogram.types import InlineKeyboardMarkup
from api.panel_client import Panel3XUIClient
from api.online_api import fetch_online_clients
from keyboards.online_kb import build_online_keyboard
from services.online_cache import OnlineClientEntry, store_online_batch


async def get_online_clients_report() -> tuple[str, InlineKeyboardMarkup | None]:
    ok, online_emails, source = await fetch_online_clients()
    if not ok:
        return (
            f"⚠️ <b>Ошибка получения онлайн-клиентов</b>\n"
            f"<code>{escape(str(source))}</code>",
            None,
        )

    if not online_emails:
        return (
            f"{EMOJI_ADMIN_ONLINE_HTML} <b>ОНЛАЙН КЛИЕНТЫ</b>\n"
            "Сейчас в сети никого нет (<b>0</b>).",
            None,
        )

    inbound_meta_map: dict[str, tuple[str, int | str | None, str, int | str | None]] = {}
    try:
        client = Panel3XUIClient()
        inbounds_resp = await client.get_api("/inbounds/list")
        if inbounds_resp.get("success") and isinstance(inbounds_resp.get("obj"), list):
            for inbound in inbounds_resp["obj"]:
                if not isinstance(inbound, dict):
                    continue
                remark = str(inbound.get("remark") or f"Inbound #{inbound.get('id')}").strip()
                inbound_id = inbound.get("id")
                protocol = str(inbound.get("protocol") or "").strip().lower()
                port = inbound.get("port")
                for stat in inbound.get("clientStats") or []:
                    if isinstance(stat, dict):
                        email = str(stat.get("email") or "").strip()
                        if email and email not in inbound_meta_map:
                            inbound_meta_map[email] = (remark, inbound_id, protocol, port)
    except Exception:
        pass

    entries: list[OnlineClientEntry] = []
    for name in online_emails:
        clean_name = str(name).strip()
        if not clean_name:
            continue
        remark, inbound_id, protocol, port = inbound_meta_map.get(
            clean_name, ("", None, "", None)
        )
        entries.append(
            OnlineClientEntry(
                email=clean_name,
                inbound_remark=remark,
                inbound_id=inbound_id,
                protocol=protocol,
                port=port,
            )
        )

    batch_id, pairs = store_online_batch(entries)

    inbound_counts: dict[str, int] = {}
    for _, item in pairs:
        rem = (item.inbound_remark or "").strip()
        if rem:
            inbound_counts[rem] = inbound_counts.get(rem, 0) + 1

    lines = [
        f"{EMOJI_ADMIN_ONLINE_HTML} <b>ОНЛАЙН КЛИЕНТЫ</b>",
        f"Активных подключений: <b>{len(pairs)}</b>",
    ]
    if inbound_counts:
        ib_parts = [
            f"{apply_inbound_country_emojis(escape(rem))} — <b>{cnt}</b>"
            for rem, cnt in inbound_counts.items()
        ]
        lines.append("Инбаунды: " + " • ".join(ib_parts))
    text = "\n".join(lines)
    keyboard = build_online_keyboard(batch_id, pairs)
    return text, keyboard
