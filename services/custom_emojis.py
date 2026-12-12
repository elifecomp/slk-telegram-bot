from aiogram.types import InlineKeyboardButton

EMOJI_SMILEY_ID = "4949883185107305337"
EMOJI_SMILEY_FALLBACK = "🙂"
EMOJI_SMILEY_HTML = f'<tg-emoji emoji-id="{EMOJI_SMILEY_ID}">{EMOJI_SMILEY_FALLBACK}</tg-emoji>'


def apply_custom_emoji_to_button(button: InlineKeyboardButton, custom_emoji_id: str | None) -> InlineKeyboardButton:
    if not custom_emoji_id:
        return button
    if not is_custom_emoji_enabled():
        return _apply_fallback_text(button, custom_emoji_id)
    fields = getattr(button, "model_fields", None) or getattr(button, "__fields__", None) or {}
    if "icon_custom_emoji_id" in fields:
        return button.model_copy(update={"icon_custom_emoji_id": str(custom_emoji_id)})
    try:
        button.icon_custom_emoji_id = str(custom_emoji_id)
    except Exception:
        pass
    return button

EMOJI_ANDROID_ID = "5355103780297807666"
EMOJI_ANDROID_FALLBACK = "📱"
EMOJI_ANDROID_HTML = f'<tg-emoji emoji-id="{EMOJI_ANDROID_ID}">{EMOJI_ANDROID_FALLBACK}</tg-emoji>'

EMOJI_VIP_ID = "6258217449959722538"
EMOJI_VIP_FALLBACK = "📱"
EMOJI_VIP_HTML = f'<tg-emoji emoji-id="{EMOJI_VIP_ID}">{EMOJI_VIP_FALLBACK}</tg-emoji>'

EMOJI_TARIFF_GEM_ID = "6021657531833650484"
EMOJI_TARIFF_GEM_FALLBACK = "💎"
EMOJI_TARIFF_GEM_HTML = f'<tg-emoji emoji-id="{EMOJI_TARIFF_GEM_ID}">{EMOJI_TARIFF_GEM_FALLBACK}</tg-emoji>'

EMOJI_CLIENT_SUB_ID = "5287480366330816274"
EMOJI_CLIENT_SUB_FALLBACK = "⚙️"
EMOJI_CLIENT_SUB_HTML = f'<tg-emoji emoji-id="{EMOJI_CLIENT_SUB_ID}">{EMOJI_CLIENT_SUB_FALLBACK}</tg-emoji>'

EMOJI_CLIENT_TARIFFS_ID = "5345967461441223890"
EMOJI_CLIENT_TARIFFS_FALLBACK = "📱"
EMOJI_CLIENT_TARIFFS_HTML = f'<tg-emoji emoji-id="{EMOJI_CLIENT_TARIFFS_ID}">{EMOJI_CLIENT_TARIFFS_FALLBACK}</tg-emoji>'

EMOJI_CLIENT_APP_ID = "5855092747270098407"
EMOJI_CLIENT_APP_FALLBACK = "📱"
EMOJI_CLIENT_APP_HTML = f'<tg-emoji emoji-id="{EMOJI_CLIENT_APP_ID}">{EMOJI_CLIENT_APP_FALLBACK}</tg-emoji>'


def apply_custom_emoji_to_keyboard_button(button, custom_emoji_id: str | None):
    if not custom_emoji_id:
        return button
    if not is_custom_emoji_enabled():
        return _apply_fallback_text(button, custom_emoji_id)
    fields = getattr(button, "model_fields", None) or getattr(button, "__fields__", None) or {}
    if "icon_custom_emoji_id" in fields:
        return button.model_copy(update={"icon_custom_emoji_id": str(custom_emoji_id)})
    try:
        button.icon_custom_emoji_id = str(custom_emoji_id)
    except Exception:
        pass
    return button

EMOJI_ADMIN_STATUS_ID = "5213002459437342368"
EMOJI_ADMIN_STATUS_FALLBACK = "💾"
EMOJI_ADMIN_STATUS_HTML = f'<tg-emoji emoji-id="{EMOJI_ADMIN_STATUS_ID}">{EMOJI_ADMIN_STATUS_FALLBACK}</tg-emoji>'

EMOJI_ADMIN_ONLINE_ID = "5848290240627740402"
EMOJI_ADMIN_ONLINE_FALLBACK = "🟢"
EMOJI_ADMIN_ONLINE_HTML = f'<tg-emoji emoji-id="{EMOJI_ADMIN_ONLINE_ID}">{EMOJI_ADMIN_ONLINE_FALLBACK}</tg-emoji>'

EMOJI_ADMIN_INBOUND_ID = "5796407074346767851"
EMOJI_ADMIN_INBOUND_FALLBACK = "📶"
EMOJI_ADMIN_INBOUND_HTML = f'<tg-emoji emoji-id="{EMOJI_ADMIN_INBOUND_ID}">{EMOJI_ADMIN_INBOUND_FALLBACK}</tg-emoji>'

EMOJI_ADMIN_NODES_ID = "5470016867252855402"
EMOJI_ADMIN_NODES_FALLBACK = "🌐"
EMOJI_ADMIN_NODES_HTML = f'<tg-emoji emoji-id="{EMOJI_ADMIN_NODES_ID}">{EMOJI_ADMIN_NODES_FALLBACK}</tg-emoji>'

EMOJI_ADMIN_CLIENTS_ID = "5249050854392091366"
EMOJI_ADMIN_CLIENTS_FALLBACK = "👥"
EMOJI_ADMIN_CLIENTS_HTML = f'<tg-emoji emoji-id="{EMOJI_ADMIN_CLIENTS_ID}">{EMOJI_ADMIN_CLIENTS_FALLBACK}</tg-emoji>'

EMOJI_ADMIN_USERS_ID = "5902335789798265487"
EMOJI_ADMIN_USERS_FALLBACK = "👤"
EMOJI_ADMIN_USERS_HTML = f'<tg-emoji emoji-id="{EMOJI_ADMIN_USERS_ID}">{EMOJI_ADMIN_USERS_FALLBACK}</tg-emoji>'

EMOJI_ADMIN_HOSTS_ID = "6203830485248904608"
EMOJI_ADMIN_HOSTS_FALLBACK = "🪢"
EMOJI_ADMIN_HOSTS_HTML = f'<tg-emoji emoji-id="{EMOJI_ADMIN_HOSTS_ID}">{EMOJI_ADMIN_HOSTS_FALLBACK}</tg-emoji>'

EMOJI_ADMIN_CLIENT_PANEL_ID = "6318896378550422715"
EMOJI_ADMIN_CLIENT_PANEL_FALLBACK = "😀"
EMOJI_ADMIN_CLIENT_PANEL_HTML = f'<tg-emoji emoji-id="{EMOJI_ADMIN_CLIENT_PANEL_ID}">{EMOJI_ADMIN_CLIENT_PANEL_FALLBACK}</tg-emoji>'

EMOJI_FAMILY_ID = "5289889104249497551"
EMOJI_FAMILY_FALLBACK = "💕"
EMOJI_FAMILY_HTML = f'<tg-emoji emoji-id="{EMOJI_FAMILY_ID}">{EMOJI_FAMILY_FALLBACK}</tg-emoji>'


import os

def is_custom_emoji_enabled() -> bool:
    val = os.getenv("CUSTOM_EMOJI_ENABLED", "true").strip().lower()
    return val not in ("0", "false", "no", "off", "")

_FALLBACK_BY_EMOJI_ID: dict[str, str] = {}

def _register_fallbacks() -> None:
    g = globals()
    for name, val in list(g.items()):
        if name.startswith("EMOJI_") and name.endswith("_ID") and isinstance(val, str):
            fb_name = name[:-3] + "_FALLBACK"
            fb = g.get(fb_name)
            if isinstance(fb, str) and fb:
                _FALLBACK_BY_EMOJI_ID[val] = fb

def _apply_fallback_text(button, custom_emoji_id: str | None):
    if not custom_emoji_id:
        return button
    _register_fallbacks()
    fb = _FALLBACK_BY_EMOJI_ID.get(str(custom_emoji_id))
    cur_text = getattr(button, "text", None)
    if not fb or not isinstance(cur_text, str):
        return button
    if cur_text.startswith(fb):
        return button
    new_text = f"{fb} {cur_text}"
    fields = getattr(button, "model_fields", None) or getattr(button, "__fields__", None) or {}
    if "text" in fields and hasattr(button, "model_copy"):
        return button.model_copy(update={"text": new_text})
    try:
        button.text = new_text
    except Exception:
        pass
    return button

def text_matches(text: str | None, base_label: str, custom_emoji_id: str | None = None) -> bool:
    if not isinstance(text, str):
        return False
    if text == base_label:
        return True
    _register_fallbacks()
    candidates = {base_label}
    if custom_emoji_id and str(custom_emoji_id) in _FALLBACK_BY_EMOJI_ID:
        candidates.add(f"{_FALLBACK_BY_EMOJI_ID[str(custom_emoji_id)]} {base_label}")
    for fb in _FALLBACK_BY_EMOJI_ID.values():
        candidates.add(f"{fb} {base_label}")
    return text in candidates
