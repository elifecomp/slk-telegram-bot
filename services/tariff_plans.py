from html import escape
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from services.custom_emojis import EMOJI_TARIFF_GEM_ID, EMOJI_VIP_ID, apply_custom_emoji_to_button

GIB_BYTES = 1024 ** 3
VIP_INBOUND_IDS: list[int] = [1, 2, 3, 5, 9, 11, 12]

TARIFFS: list[dict] = [
    {
        "key": "mini_50",
        "price_rub": 150,
        "name": "Тариф Мини",
        "short": "Мини • 50 ГБ • 150 ₽/мес",
        "gb": 50,
        "confirm_label": "МИНИ",
        "card_lines": [
            "🔹 <b>МИНИ — 150 ₽ / месяц</b>",
            "━━━━━━━━━━━━━━━━━━",
            "📊 <b>Трафик:</b>",
            "50 ГБ в месяц",
            "",
            "🌍 <b>Сервер:</b>",
            "🇵🇱 Польша",
            "",
            "➕ <b>Дополнительный трафик:</b>",
            "1 ГБ — 25 ₽",
        ],
    },
    {
        "key": "std_100",
        "price_rub": 200,
        "name": "Тариф Стандарт",
        "short": "Стандарт • 100 ГБ • 200 ₽/мес",
        "gb": 100,
        "confirm_label": "СТАНДАРТ",
        "card_lines": [
            "🔹 <b>СТАНДАРТ — 200 ₽ / месяц</b>",
            "━━━━━━━━━━━━━━━━━━",
            "📊 <b>Трафик:</b>",
            "100 ГБ в месяц",
            "",
            "🌍 <b>Сервер:</b>",
            "🇸🇪 Швеция",
            "",
            "➕ <b>Дополнительный трафик:</b>",
            "1 ГБ — 35 ₽",
        ],
    },
    {
        "key": "ultra_150",
        "price_rub": 250,
        "name": "Тариф Ультра",
        "short": "Ультра • 150 ГБ • 250 ₽/мес",
        "gb": 150,
        "confirm_label": "УЛЬТРА",
        "card_lines": [
            "🔹 <b>УЛЬТРА — 250 ₽ / месяц</b>",
            "━━━━━━━━━━━━━━━━━━",
            "📊 <b>Трафик:</b>",
            "150 ГБ в месяц",
            "",
            "🌍 <b>Серверы:</b>",
            "🇵🇱 Польша",
            "🇸🇪 Швеция",
        ],
    },
    {
        "key": "ultra_200",
        "price_rub": 300,
        "name": "Тариф Про",
        "short": "Про • 200 ГБ • 300 ₽/мес",
        "gb": 200,
        "confirm_label": "ПРО",
        "card_lines": [
            "🔹 <b>ПРО — 300 ₽ / месяц</b>",
            "━━━━━━━━━━━━━━━━━━",
            "📊 <b>Трафик:</b>",
            "200 ГБ в месяц",
            "",
            "🌍 <b>Серверы:</b>",
            "🇵🇱 Польша",
            "🇸🇪 Швеция",
            "",
            "🎁 <b>Дополнительный трафик:</b>",
            "25 ГБ — бесплатно при исчерпании основного пакета.",
            "",
            "⚠️ Предоставляется однократно.",
        ],
    },
    {
        "key": "vip",
        "price_rub": 400,
        "name": "Тариф VIP",
        "short": "VIP • 300 ГБ • 400 ₽/мес",
        "gb": 300,
        "confirm_label": "VIP",
        "card_lines": [
            "🔹 <b>VIP — 400 ₽ / месяц</b>",
            "━━━━━━━━━━━━━━━━━━",
            "📊 <b>Трафик:</b>",
            "300 ГБ в месяц",
            "",
            "⚡ Скоростные серверы на максимальной скорости.",
            "",
            "🌍 <b>Серверы:</b>",
            "🇵🇱 Польша",
            "🇸🇪 Швеция",
            "🇷🇺 Россия",
            "",
            "📱 <b>Российские серверы с обходом мобильных ограничений:</b>",
            "3G / 4G / 5G",
            "",
            "🎁 <b>Дополнительный трафик:</b>",
            "50 ГБ — бесплатно при исчерпании основного пакета.",
            "",
            "⚠️ Предоставляется однократно.",
        ],
    },
    {
        "key": "family",
        "price_rub": None,
        "name": "Тариф Семейный",
        "short": "Семейный • Безлимит",
        "gb": 0,
        "confirm_label": "СЕМЕЙНЫЙ",
        "card_lines": [
            "🔹 <b>СЕМЕЙНЫЙ</b>",
            "━━━━━━━━━━━━━━━━━━",
            "📊 <b>Трафик:</b>",
            "Без ограничений по объёму.",
            "",
            "⚡ Скоростные серверы на максимальной скорости.",
            "",
            "🌍 <b>Серверы:</b>",
            "🇵🇱 Польша",
            "🇸🇪 Швеция",
            "🇷🇺 Россия",
            "",
            "📱 <b>Российские серверы с обходом мобильных ограничений:</b>",
            "3G / 4G / 5G",
        ],
    },
]

TARIFF_BY_KEY: dict[str, dict] = {item["key"]: item for item in TARIFFS}


def resolve_tariff_name(limit_bytes: float | int | None) -> str | None:
    """Возвращает название тарифа, если лимит совпадает с известным тарифом или безлимитом."""
    try:
        val = float(limit_bytes or 0)
    except (TypeError, ValueError):
        return None

    if val <= 0:
        fam = TARIFF_BY_KEY.get("family") or {}
        return str(fam.get("name") or "Тариф Семейный")

    actual_gb = val / GIB_BYTES
    for item in TARIFFS:
        target_gb = item["gb"]
        if target_gb > 0 and abs(actual_gb - target_gb) <= 0.25:
            return str(item["name"])
    return None


def _fmt_tariff_btn_label(key: str) -> str:
    t = TARIFF_BY_KEY.get(key) or {}
    raw_name = str(t.get("name") or key).replace("Тариф ", "", 1).strip() or key
    gb = int(t.get("gb") or 0)
    price = t.get("price_rub")
    parts = ["∞ ГБ" if gb <= 0 else f"{gb} ГБ"]
    if price is not None:
        parts.append(f"{price} ₽")
    return f"{raw_name} ({' • '.join(parts)})"


def build_tariffs_inline_keyboard() -> InlineKeyboardMarkup:
    """Строит инлайн-клавиатуру тарифов для клиентов (без тарифа Семейный)."""
    row1 = [
        apply_custom_emoji_to_button(InlineKeyboardButton(text=_fmt_tariff_btn_label("mini_50"), callback_data="tariff_info:mini_50"), EMOJI_TARIFF_GEM_ID),
        apply_custom_emoji_to_button(InlineKeyboardButton(text=_fmt_tariff_btn_label("std_100"), callback_data="tariff_info:std_100"), EMOJI_TARIFF_GEM_ID),
    ]
    row2 = [
        apply_custom_emoji_to_button(InlineKeyboardButton(text=_fmt_tariff_btn_label("ultra_150"), callback_data="tariff_info:ultra_150"), EMOJI_TARIFF_GEM_ID),
        apply_custom_emoji_to_button(InlineKeyboardButton(text=_fmt_tariff_btn_label("ultra_200"), callback_data="tariff_info:ultra_200"), EMOJI_TARIFF_GEM_ID),
    ]
    row3 = [
        apply_custom_emoji_to_button(InlineKeyboardButton(text=_fmt_tariff_btn_label("vip"), callback_data="tariff_info:vip"), EMOJI_VIP_ID),
    ]
    return InlineKeyboardMarkup(inline_keyboard=[row1, row2, row3])


def build_tariff_confirm_keyboard(key: str) -> InlineKeyboardMarkup:
    tariff = TARIFF_BY_KEY.get(key) or {}
    label = str(tariff.get("confirm_label") or tariff.get("name") or key).strip()
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"✅ Согласен, запросить {label}", callback_data=f"tariff_req:{key}")],
            [InlineKeyboardButton(text="◀️ Назад к тарифам", callback_data="tariff_back")],
        ]
    )


def build_vip_confirm_keyboard() -> InlineKeyboardMarkup:
    return build_tariff_confirm_keyboard("vip")


def build_tariff_info_text(key: str) -> str | None:
    tariff = TARIFF_BY_KEY.get(key)
    if not tariff:
        return None

    lines = [str(x) for x in (tariff.get("card_lines") or [])]
    if not lines:
        lines = [f"🔹 <b>{escape(str(tariff.get('name') or 'ТАРИФ'))}</b>"]

    lines.extend([
        "",
        "Если согласны с условиями, нажмите кнопку ниже для отправки заявки:",
    ])
    return "\n".join(lines)


def resolve_tariff_price_rub(limit_bytes: float | int | None) -> int | None:
    """Возвращает стоимость тарифа в рублях по лимиту байт."""
    try:
        val = float(limit_bytes or 0)
    except (TypeError, ValueError):
        return None

    if val <= 0:
        return None

    actual_gb = val / GIB_BYTES
    for item in TARIFFS:
        target_gb = item.get("gb") or 0
        if target_gb > 0 and abs(actual_gb - target_gb) <= 0.25 and item.get("price_rub") is not None:
            return int(item["price_rub"])
    return None



def _parse_expiry_datetime(expiry_raw) -> "datetime | None":
    """Преобразует expiryTime (мс, сек, ISO или ДД.ММ.ГГГГ) из учётной записи в datetime."""
    from datetime import datetime
    if expiry_raw is None or expiry_raw == "":
        return None
    try:
        num = float(expiry_raw)
        if num <= 0:
            return None
        if num > 1e11:
            num = num / 1000.0
        return datetime.fromtimestamp(num)
    except (TypeError, ValueError, OSError):
        pass

    s = str(expiry_raw).strip()
    if not s or s in ("0", "—", "-"):
        return None
    for fmt in ("%d.%m.%Y %H:%M", "%d.%m.%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def _add_months_clamped(dt: "datetime", months: int) -> "datetime":
    """Прибавляет months к дате dt с корректным ограничением дня месяца (например, 31 -> 28/30)."""
    import calendar
    total_months = (dt.year * 12 + (dt.month - 1)) + months
    year = total_months // 12
    month = (total_months % 12) + 1
    max_day = calendar.monthrange(year, month)[1]
    day = min(dt.day, max_day)
    return dt.replace(year=year, month=month, day=day)



def get_account_billing_window(expiry_raw=None, now=None) -> tuple[str, str]:
    """
    Начало периода — всегда 1-е число текущего месяца.
    Окончание периода и остаток дней — точная дата окончания из учётной записи в панели.
    """
    from datetime import datetime
    cur = now or datetime.now()
    start_dt = cur.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    exp_dt = _parse_expiry_datetime(expiry_raw)

    if exp_dt is not None:
        end_dt = exp_dt
    else:
        end_dt = _add_months_clamped(start_dt, 1)

    period_str = f"с {start_dt.strftime('%d.%m.%Y')} по {end_dt.strftime('%d.%m.%Y')}"

    days = max(0, (end_dt.date() - cur.date()).days)
    n = days % 100
    if 11 <= n <= 19:
        word = "дней"
    elif n % 10 == 1:
        word = "день"
    elif 2 <= n % 10 <= 4:
        word = "дня"
    else:
        word = "дней"

    rem_str = f"Остаток: {days} {word}"
    return period_str, rem_str
