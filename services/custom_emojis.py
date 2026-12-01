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
