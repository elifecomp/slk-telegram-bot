from aiogram.types import InlineKeyboardButton

EMOJI_SMILEY_ID = "4949883185107305337"
EMOJI_SMILEY_FALLBACK = "🙂"
EMOJI_SMILEY_HTML = f'<tg-emoji emoji-id="{EMOJI_SMILEY_ID}">{EMOJI_SMILEY_FALLBACK}</tg-emoji>'


def apply_custom_emoji_to_button(button: InlineKeyboardButton, custom_emoji_id: str | None) -> InlineKeyboardButton:
    if not custom_emoji_id:
        return button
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
