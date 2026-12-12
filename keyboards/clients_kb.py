from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from services.custom_emojis import apply_custom_emoji_to_button, is_custom_emoji_enabled
from services.clients_cache import InboundSummary
from services.inbound_flags import get_inbound_country_emoji_id, strip_inbound_country_flags


def _clean_button_remark(remark: str) -> str:
    cleaned = strip_inbound_country_flags(remark)
    return cleaned if cleaned else ""


def build_inbounds_select_keyboard(
    sid: str,
    inbounds: list[tuple[str, InboundSummary]],
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []

    for ib_slot, ib in inbounds:
        count = len(ib.clients)
        flag_emoji_id = get_inbound_country_emoji_id(ib.remark)
        if is_custom_emoji_enabled():
            clean_rem = _clean_button_remark(ib.remark)
            label = f"{clean_rem} ({count})" if clean_rem else f"({count})"
        else:
            raw_rem = (ib.remark or "").strip()
            has_known_flag = any(
                f in raw_rem for f in ("🇷🇺", "🇸🇪", "🇵🇱")
            )
            if not has_known_flag and flag_emoji_id:
                fb_map = {
                    "5467784510756104319": "🇷🇺",
                    "5370994137090767066": "🇸🇪",
                    "5291847690940852675": "🇵🇱",
                }
                fb_flag = fb_map.get(str(flag_emoji_id))
                if fb_flag:
                    raw_rem = f"{fb_flag} {raw_rem}".strip()
            label = f"{raw_rem} ({count})" if raw_rem else f"({count})"
        if len(label) > 28:
            label = label[:25] + "..."
        row.append(
            apply_custom_emoji_to_button(
                InlineKeyboardButton(
                    text=label,
                    callback_data=f"cl_ib:{sid}:{ib_slot}",
                ),
                flag_emoji_id,
            )
        )
        if len(row) == 2:
            rows.append(row)
            row = []

    if row:
        rows.append(row)

    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_inbound_clients_keyboard(
    sid: str,
    ib_slot: str,
    clients: list[tuple[str, str]],
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []

    for idx, (c_slot, email) in enumerate(clients, start=1):
        btn_text = f"{idx}. {email}"
        if len(btn_text) > 30:
            btn_text = btn_text[:27] + "..."
        row.append(
            InlineKeyboardButton(
                text=btn_text,
                callback_data=f"cl_vw:{sid}:{c_slot}",
            )
        )
        if len(row) == 2:
            rows.append(row)
            row = []

    if row:
        rows.append(row)

    rows.append([
        InlineKeyboardButton(
            text="⬅️ К выбору инбаунда",
            callback_data=f"cl_back_ib:{sid}",
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_client_actions_keyboard(
    sid: str,
    c_slot: str,
    ib_slot: str,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔄 Сброс трафика",
                    callback_data=f"cl_rst:{sid}:{c_slot}",
                ),
                InlineKeyboardButton(
                    text="✏️ Изменить имя",
                    callback_data=f"cl_ren:{sid}:{c_slot}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⛔ Отключить",
                    callback_data=f"cl_off:{sid}:{c_slot}",
                ),
                InlineKeyboardButton(
                    text="✅ Включить",
                    callback_data=f"cl_on:{sid}:{c_slot}",
                ),
                InlineKeyboardButton(
                    text="📦 Изменить ГБ",
                    callback_data=f"cl_gb:{sid}:{c_slot}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ К клиентам",
                    callback_data=f"cl_ib:{sid}:{ib_slot}",
                ),
                InlineKeyboardButton(
                    text="🏠 Инбаунды",
                    callback_data=f"cl_back_ib:{sid}",
                ),
            ],
        ]
    )


def build_cancel_input_keyboard(sid: str, c_slot: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data=f"cl_vw:{sid}:{c_slot}",
                )
            ]
        ]
    )
