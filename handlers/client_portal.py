import asyncio
import json
from html import escape
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    FSInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    KeyboardButtonRequestUsers,
    Message,
    ReplyKeyboardMarkup,
)

from config import IS_ADMIN_MODE
from keyboards.main_kb import get_main_keyboard
from services.custom_emojis import (
    EMOJI_ANDROID_ID,
    EMOJI_CLIENT_APP_ID,
    EMOJI_CLIENT_SUB_ID,
    EMOJI_CLIENT_TARIFFS_ID,
    EMOJI_FAMILY_HTML,
    EMOJI_TARIFF_GEM_HTML,
    EMOJI_VIP_HTML,
    EMOJI_SMILEY_ID,
    apply_custom_emoji_to_button,
    apply_custom_emoji_to_keyboard_button,
)
from services.tariff_plans import build_tariffs_inline_keyboard, resolve_tariff_name
from services.clients_db import (
    delete_client_by_id,
    get_client_by_id,
    grant_manual_user_access,
    get_client_by_tg_id,
    is_admin_user,
    list_clients,
    update_client_field,
)

router = Router(name="client_portal")

BTN_CLIENT_PANEL = "Панель клиента"
BTN_USERS_LIST = "Пользователи"
BTN_ADD_USER_TG = "➕ Добавить пользователя"
REQUEST_ADD_USER_ID = 3101
BTN_MY_SUB = "Моя подписка"
BTN_APP = "Приложение"
BTN_TARIFFS = "Тарифы"
BTN_BACK_ADMIN = "⬅️ В админ-панель"
BTN_BROADCAST = "📣 Рассылка"
BTN_TECH_PASSPORT = "📋 Техпаспорт"
BTN_CLIENTS_TARIFFS = "📊 Клиенты и тарифы"
BTN_MSG_ARCHIVE = "🗂 Архив сообщений"

FIELD_LABELS = {
    "name": "имя",
    "phone": "номер телефона",
    "city": "город",
    "birthday": "дату рождения (например, 02.03.1983)",
    "login": "логин (email в панели 3X-UI)",
}


class EditClientState(StatesGroup):
    waiting_value = State()


class BroadcastState(StatesGroup):
    waiting_message = State()
    confirm_send = State()


def get_admin_keyboard_with_portal() -> ReplyKeyboardMarkup:
    return get_main_keyboard()


def get_users_manage_reply_keyboard() -> ReplyKeyboardMarkup:
    action_buttons: list[KeyboardButton] = [
        KeyboardButton(
            text=BTN_ADD_USER_TG,
            request_users=KeyboardButtonRequestUsers(
                request_id=REQUEST_ADD_USER_ID,
                user_is_bot=False,
                max_quantity=1,
                request_name=True,
                request_username=True,
            ),
        ),
        KeyboardButton(text=BTN_BROADCAST),
    ]
    action_buttons.append(KeyboardButton(text=BTN_CLIENTS_TARIFFS))
    action_buttons.append(KeyboardButton(text=BTN_MSG_ARCHIVE))
    from handlers.tariff_editor import BTN_EDIT_TARIFFS
    action_buttons.append(KeyboardButton(text=BTN_EDIT_TARIFFS))

    rows: list[list[KeyboardButton]] = [
        action_buttons[i : i + 2] for i in range(0, len(action_buttons), 2)
    ]
    rows.append([KeyboardButton(text=BTN_BACK_ADMIN)])
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
    )

def get_client_reply_keyboard(include_back_admin: bool = False) -> ReplyKeyboardMarkup:
    first_row = [apply_custom_emoji_to_keyboard_button(KeyboardButton(text=BTN_MY_SUB), EMOJI_CLIENT_SUB_ID)]
    first_row.append(apply_custom_emoji_to_keyboard_button(KeyboardButton(text=BTN_TARIFFS), EMOJI_CLIENT_TARIFFS_ID))
    first_row.append(apply_custom_emoji_to_keyboard_button(KeyboardButton(text=BTN_APP), EMOJI_CLIENT_APP_ID))
    rows: list[list[KeyboardButton]] = [first_row]
    if include_back_admin:
        rows.append([KeyboardButton(text=BTN_BACK_ADMIN)])
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        input_field_placeholder="Выберите раздел...",
    )


def build_users_inline_keyboard(users: list[dict]) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for u in users:
        uid = u.get("id")
        display_name = (u.get("name") or u.get("login") or f"ID {uid}").strip()
        row.append(
            InlineKeyboardButton(
                text=display_name,
                callback_data=f"portal_user:{uid}",
            )
        )
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_user_card_keyboard(client_id: int | str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Изменить имя", callback_data=f"edit_user:{client_id}:name"),
                InlineKeyboardButton(text="Изменить номер", callback_data=f"edit_user:{client_id}:phone"),
            ],
            [
                InlineKeyboardButton(text="Изменить город", callback_data=f"edit_user:{client_id}:city"),
                InlineKeyboardButton(text="Изменить рождение", callback_data=f"edit_user:{client_id}:birthday"),
            ],
            [
                InlineKeyboardButton(text="Сменить логин", callback_data=f"edit_user:{client_id}:login"),
            ],
            [
                InlineKeyboardButton(text="🗑 Удалить из базы", callback_data=f"del_user_ask:{client_id}"),
            ],
            [
                InlineKeyboardButton(text="⬅️ К списку пользователей", callback_data="portal_users_back"),
            ],
        ]
    )


def build_user_delete_confirm_keyboard(client_id: int | str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"del_user_yes:{client_id}"),
                InlineKeyboardButton(text="❌ Отмена", callback_data=f"portal_user:{client_id}"),
            ],
        ]
    )


def _extract_model_and_client(dev: dict | str) -> tuple[str | None, str | None]:
    if isinstance(dev, str):
        s = dev.strip()
        if "(" in s and ")" in s:
            inner = s[s.find("(") + 1:s.rfind(")")].strip()
            return (inner or None), s
        return None, (s or None)

    if not isinstance(dev, dict):
        return None, None

    model = (
        dev.get("model")
        or dev.get("deviceModel")
        or dev.get("device_model")
        or dev.get("device")
        or dev.get("deviceName")
        or dev.get("device_name")
    )
    client_app = (
        dev.get("userAgent")
        or dev.get("user_agent")
        or dev.get("client")
        or dev.get("app")
        or dev.get("name")
    )

    model_str = str(model).strip() if model not in (None, "") else None
    client_str = str(client_app).strip() if client_app not in (None, "") else None

    if not model_str and client_str and "(" in client_str and ")" in client_str:
        inner = client_str[client_str.find("(") + 1:client_str.rfind(")")].strip()
        if inner:
            model_str = inner

    if model_str and any(x in model_str for x in ("CFNetwork/", "Darwin/", "INCY/")):
        if not client_str:
            client_str = model_str
        model_str = None

    return model_str, client_str


async def _resolve_panel_device_info(client_row: dict) -> tuple[str | None, str | None]:
    emails: list[str] = []
    for key in ("login", "login2"):
        val = str(client_row.get(key) or "").strip()
        if val and val not in emails:
            emails.append(val)

    if not emails:
        return None, None

    try:
        from api.hwid_api import fetch_client_hwid_devices
    except Exception:
        return None, None

    models: list[str] = []
    clients: list[str] = []

    for email in emails:
        try:
            devices, _ = await fetch_client_hwid_devices(email)
        except Exception:
            continue
        if not devices:
            continue

        for dev in devices:
            m, c = _extract_model_and_client(dev)
            if m and m not in models:
                models.append(m)
            if c and c not in clients:
                clients.append(c)

        if models or clients:
            break

    return (", ".join(models) if models else None), (", ".join(clients) if clients else None)


def _format_user_card_text(found: dict, panel_device: tuple[str | None, str | None] | str | None = None) -> str:
    name = escape(str(found.get("name") or "—"))
    login = escape(str(found.get("login") or "—"))
    tg_id = escape(str(found.get("telegram_id") or "—"))
    phone = escape(str(found.get("phone") or "—"))
    city = escape(str(found.get("city") or "—"))
    birthday = escape(str(found.get("birthday") or "—"))
    reg_date = escape(str(found.get("registration_date") or "—"))
    status = "🟢 Активен" if found.get("is_active", 1) else "⚪ Отключён"

    db_model = str(found.get("hwid") or "").strip()
    panel_model: str | None = None
    panel_client: str | None = None

    if isinstance(panel_device, tuple):
        panel_model, panel_client = panel_device
    elif isinstance(panel_device, str) and panel_device.strip():
        panel_client = panel_device.strip()

    final_model = panel_model or db_model or "—"
    lines = [
        f"👤 <b>{name}</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"• Статус: <code>{status}</code>",
        f"• Логин: <code>{login}</code>",
        f"• Telegram ID: <code>{tg_id}</code>",
        f"• Телефон: <code>{phone}</code>",
        f"• Город: <code>{city}</code>",
        f"• Дата рождения: <code>{birthday}</code>",
        f"• Модель телефона: <code>{escape(final_model)}</code>",
    ]
    if panel_client and panel_client != final_model:
        lines.append(f"• Клиент (панель): <code>{escape(panel_client)}</code>")
    lines.append(f"• Регистрация: <code>{reg_date}</code>")
    return "\n".join(lines)


async def send_client_menu(message: Message, client_name: str, is_preview: bool = False) -> None:
    title = "👁 <b>ПАНЕЛЬ КЛИЕНТА (ПРЕВЬЮ)</b>" if is_preview else "<tg-emoji emoji-id=\"5253780051471642059\">🛡</tg-emoji> <b>ЛИЧНЫЙ КАБИНЕТ</b>"
    text = (
        f"{title}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"Пользователь: <b>{escape(client_name)}</b>\n\n"
        "Выберите раздел на клавиатуре ниже:"
    )
    await message.answer(
        text,
        reply_markup=get_client_reply_keyboard(include_back_admin=is_preview),
        parse_mode="HTML",
    )


@router.message(F.text.in_(['Панель клиента', '😀 Панель клиента']))
async def open_client_panel_preview(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id if message.from_user else None
    if not is_admin_user(uid):
        return
    await state.clear()
    db_client = get_client_by_tg_id(uid) if uid else None
    display_name = (
        str((db_client or {}).get("name") or "").strip()
        or (message.from_user.full_name if message.from_user and message.from_user.full_name else "")
        or "Администратор"
    )
    await send_client_menu(message, client_name=display_name, is_preview=True)


@router.message(F.text.in_(['⬅️ В админ-панель', 'В админ-панель']))
async def back_to_admin_panel(message: Message, state: FSMContext) -> None:
    if not is_admin_user(message.from_user.id if message.from_user else None):
        return
    await state.clear()
    await message.answer(
        "🛠 <b>АДМИН-ПАНЕЛЬ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Вы вернулись в меню администратора.",
        reply_markup=get_admin_keyboard_with_portal(),
        parse_mode="HTML",
    )




async def _collect_tariff_users_map() -> tuple[dict[str, list[dict]], int]:
    """
    Возвращает ({ключ_тарифа: [инфо_о_клиентах]}, общее_число_клиентов).
    Ключи соответствуют TARIFFS (mini_50, std_100, ultra_150, ultra_200, vip, family) + 'other'.
    """
    from api.panel_client import Panel3XUIClient
    from services.tariff_plans import GIB_BYTES, TARIFFS

    users = list_clients(limit=100000) or []
    totals_by_email: dict[str, float] = {}

    try:
        panel = Panel3XUIClient()
        resp = await panel.get_api("/inbounds/list")
        inbounds = resp.get("obj") if isinstance(resp, dict) and resp.get("success") else None
        if isinstance(inbounds, list):
            for ib in inbounds:
                if not isinstance(ib, dict):
                    continue
                for st in ib.get("clientStats") or []:
                    if not isinstance(st, dict):
                        continue
                    em = str(st.get("email") or "").strip().lower()
                    if not em:
                        continue
                    try:
                        tot = float(st.get("total") or 0)
                    except (TypeError, ValueError):
                        tot = 0.0
                    if em not in totals_by_email or tot > totals_by_email[em]:
                        totals_by_email[em] = tot

                raw_settings = ib.get("settings")
                if isinstance(raw_settings, str) and raw_settings.strip():
                    try:
                        raw_settings = json.loads(raw_settings)
                    except Exception:
                        raw_settings = {}
                if isinstance(raw_settings, dict):
                    for c in raw_settings.get("clients") or []:
                        if not isinstance(c, dict):
                            continue
                        em = str(c.get("email") or "").strip().lower()
                        if not em:
                            continue
                        try:
                            tot = float(c.get("totalGB") or c.get("total") or 0)
                            if "totalGB" in c and tot > 0 and tot < 10**6:
                                tot = tot * GIB_BYTES
                        except (TypeError, ValueError):
                            tot = 0.0
                        if em not in totals_by_email:
                            totals_by_email[em] = tot
    except Exception as exc:
        logger.warning("Не удалось получить лимиты из панели для сводки по тарифам: %s", exc)

    grouped: dict[str, list[dict]] = {t["key"]: [] for t in TARIFFS}
    grouped["other"] = []

    def _match_tariff_key(limit_bytes: float) -> str:
        if limit_bytes <= 0:
            return "family"
        actual_gb = limit_bytes / GIB_BYTES
        for item in TARIFFS:
            target_gb = item.get("gb") or 0
            if target_gb > 0 and abs(actual_gb - target_gb) <= 0.25:
                return str(item["key"])
        return "other"

    for row in users:
        logins = [
            str(row.get("login") or "").strip(),
            str(row.get("login2") or "").strip(),
        ]
        logins = [x for x in logins if x]
        chosen_limit = None
        for lg in logins:
            low = lg.lower()
            if low in totals_by_email:
                chosen_limit = totals_by_email[low]
                break

        t_key = _match_tariff_key(chosen_limit) if chosen_limit is not None else "other"
        grouped.setdefault(t_key, []).append({
            "name": str(row.get("name") or "Без имени").strip(),
            "login": logins[0] if logins else "—",
            "tg_id": row.get("telegram_id"),
        })

    return grouped, len(users)


def _build_tariff_counts_keyboard(grouped: dict[str, list[dict]]) -> InlineKeyboardMarkup:
    from services.tariff_plans import TARIFFS

    buttons: list[InlineKeyboardButton] = []
    for item in TARIFFS:
        key = str(item["key"])
        short_name = str(item.get("name") or key).replace("Тариф ", "")
        cnt = len(grouped.get(key) or [])
        buttons.append(
            InlineKeyboardButton(
                text=f"🔹 {short_name} ({cnt})",
                callback_data=f"users_tariff:{key}",
            )
        )

    other_cnt = len(grouped.get("other") or [])
    if other_cnt > 0:
        buttons.append(
            InlineKeyboardButton(
                text=f"⚪ Другое ({other_cnt})",
                callback_data="users_tariff:other",
            )
        )

    rows: list[list[InlineKeyboardButton]] = []
    for i in range(0, len(buttons), 2):
        rows.append(buttons[i : i + 2])
    rows.append([InlineKeyboardButton(text="💰 Доход", callback_data="users_tariff:income")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _build_tariff_income_text(grouped: dict[str, list[dict]]) -> str:
    from services.tariff_plans import TARIFFS

    lines = [
        "💰 <b>ДОХОД ПО ТАРИФАМ</b>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    total_income = 0
    total_paid_users = 0

    for item in TARIFFS:
        key = str(item["key"])
        if key == "family" or item.get("price_rub") is None:
            continue
        name = escape(str(item.get("name") or key))
        price = int(item.get("price_rub") or 0)
        cnt = len(grouped.get(key) or [])
        subtotal = cnt * price
        total_income += subtotal
        total_paid_users += cnt
        lines.append(f"• {name}: <b>{cnt}</b> × {price} ₽ = <b>{subtotal} ₽</b>")

    lines.extend([
        "━━━━━━━━━━━━━━━━━━━━",
        f"💵 Итого доход: <b>{total_income} ₽/мес</b>",
    ])
    return "\n".join(lines)


def _build_tariff_summary_text(grouped: dict[str, list[dict]], total_users: int) -> str:
    from services.tariff_plans import TARIFFS

    lines = [
        "📊 <b>КЛИЕНТЫ И ТАРИФЫ</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"Всего пользователей в базе: <b>{total_users}</b>",
        "",
    ]
    for item in TARIFFS:
        key = str(item["key"])
        name = escape(str(item.get("name") or key))
        price = item.get("price_rub")
        cnt = len(grouped.get(key) or [])
        price_part = f" ({price} ₽/мес)" if price is not None else ""
        lines.append(f"• {name}{price_part}: <b>{cnt}</b>")

    other_cnt = len(grouped.get("other") or [])
    if other_cnt > 0:
        lines.append(f"• Другое / не сопоставлен: <b>{other_cnt}</b>")

    lines.extend([
        "",
        "Нажмите на кнопку тарифа ниже, чтобы посмотреть список пользователей:",
    ])
    return "\n".join(lines)


@router.message(F.text == BTN_CLIENTS_TARIFFS)
async def show_clients_by_tariffs(message: Message) -> None:
    if not is_admin_user(message.from_user.id if message.from_user else None):
        return

    grouped, total_users = await _collect_tariff_users_map()
    await message.answer(
        _build_tariff_summary_text(grouped, total_users),
        reply_markup=_build_tariff_counts_keyboard(grouped),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("users_tariff:"))
async def show_users_for_selected_tariff(callback: CallbackQuery) -> None:
    uid = callback.from_user.id if callback.from_user else None
    if uid is None or not is_admin_user(uid):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    key = callback.data.split(":", 1)[1].strip()
    grouped, total_users = await _collect_tariff_users_map()

    if key == "back":
        await callback.answer()
        if callback.message:
            await callback.message.edit_text(
                _build_tariff_summary_text(grouped, total_users),
                reply_markup=_build_tariff_counts_keyboard(grouped),
                parse_mode="HTML",
            )
        return

    if key == "income":
        await callback.answer()
        back_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="◀️ Назад к тарифам", callback_data="users_tariff:back")]
            ]
        )
        if callback.message:
            await callback.message.edit_text(
                _build_tariff_income_text(grouped),
                reply_markup=back_kb,
                parse_mode="HTML",
            )
        return

    from services.tariff_plans import TARIFF_BY_KEY

    if key == "other":
        title = "Другое / не сопоставлен"
    else:
        t_info = TARIFF_BY_KEY.get(key) or {}
        title = str(t_info.get("name") or key)

    members = grouped.get(key) or []
    await callback.answer()

    lines = [
        f"🔹 <b>{escape(title)}</b> — <b>{len(members)}</b> чел.",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    if not members:
        lines.append("Пользователей на этом тарифе пока нет.")
    else:
        for idx, m in enumerate(members, start=1):
            m_name = escape(m["name"])
            m_login = escape(m["login"])
            m_tg = escape(str(m["tg_id"] or "—"))
            lines.append(f"{idx}. <b>{m_name}</b> • <code>{m_login}</code> (TG: <code>{m_tg}</code>)")

    back_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="◀️ Назад к тарифам", callback_data="users_tariff:back")]
        ]
    )

    if callback.message:
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=back_kb,
            parse_mode="HTML",
        )




@router.message(F.text == BTN_MSG_ARCHIVE)
async def open_client_messages_archive(message: Message, state: FSMContext) -> None:
    if not is_admin_user(message.from_user.id if message.from_user else None):
        return
    await state.clear()
    from services.client_events_archive import get_recent_client_events, format_archive_messages

    events = get_recent_client_events(days=3, limit=50)
    parts = format_archive_messages(events, days=3)
    for idx, part in enumerate(parts):
        kb = get_users_manage_reply_keyboard() if idx == len(parts) - 1 else None
        await message.answer(part, reply_markup=kb, parse_mode="HTML")

@router.message(F.text.in_(['Пользователи', '👤 Пользователи']))
async def open_users_inline_list(message: Message, state: FSMContext) -> None:
    if not is_admin_user(message.from_user.id if message.from_user else None):
        return
    await state.clear()
    users = list_clients()
    if users:
        synced_users = []
        for u in users:
            synced_users.append(await sync_client_login_from_panel(u) or u)
        users = synced_users
    if not users:
        await message.answer(
            "👥 <b>ПОЛЬЗОВАТЕЛИ</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "В базе <code>clients.db</code> пока нет пользователей.\n\n"
            "Нажмите <b>«➕ Добавить пользователя по ТГ»</b> на клавиатуре ниже, чтобы выбрать контакт.",
            reply_markup=get_users_manage_reply_keyboard(),
            parse_mode="HTML",
        )
        return

    await message.answer(
        f"👥 <b>ПОЛЬЗОВАТЕЛИ</b> (<code>{len(users)}</code>)\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Выберите пользователя из списка или нажмите <b>«➕ Добавить пользователя по ТГ»</b> ниже:",
        reply_markup=build_users_inline_keyboard(users),
        parse_mode="HTML",
    )
    await message.answer(
        "👇 Управление пользователями:",
        reply_markup=get_users_manage_reply_keyboard(),
    )


def _collect_emails_for_tg(obj, target_tg: int, found: list[str]) -> None:
    if isinstance(obj, dict):
        tg_val = None
        for k in ("tgId", "tg_id", "telegram_id", "telegramId"):
            if k in obj and obj.get(k) is not None and not isinstance(obj.get(k), bool):
                s = str(obj.get(k)).strip()
                if s.isdigit():
                    tg_val = int(s)
                    break
        email_val = str(obj.get("email") or "").strip()
        if tg_val == target_tg and email_val and email_val not in found:
            found.append(email_val)

        for list_key in ("clients", "clientStats", "obj", "data", "list", "items", "inbounds"):
            if list_key in obj:
                _collect_emails_for_tg(obj.get(list_key), target_tg, found)

        settings_val = obj.get("settings")
        if isinstance(settings_val, str) and settings_val.strip():
            try:
                _collect_emails_for_tg(json.loads(settings_val), target_tg, found)
            except Exception:
                pass
        elif isinstance(settings_val, dict):
            _collect_emails_for_tg(settings_val, target_tg, found)
    elif isinstance(obj, list):
        for item in obj:
            _collect_emails_for_tg(item, target_tg, found)


async def sync_client_login_from_panel(client_row: dict | None) -> dict | None:
    if not client_row:
        return client_row
    raw_tg = client_row.get("telegram_id")
    if raw_tg is None or isinstance(raw_tg, bool):
        return client_row
    s = str(raw_tg).strip()
    if not s.isdigit():
        return client_row
    tg_int = int(s)

    emails = await _find_panel_emails_by_tg_id(tg_int, timeout_sec=2.0)
    if not emails:
        return client_row

    panel_login = emails[0]
    cur_login = str(client_row.get("login") or "").strip()
    if cur_login != panel_login:
        try:
            from services.clients_db import _connect, ensure_clients_table
            ensure_clients_table()
            with _connect() as conn:
                if not conn.execute(
                    "SELECT 1 FROM clients WHERE login = ? AND telegram_id != ? LIMIT 1",
                    (panel_login, tg_int),
                ).fetchone():
                    conn.execute(
                        "UPDATE clients SET login = ? WHERE telegram_id = ?",
                        (panel_login, tg_int),
                    )
                    conn.commit()
        except Exception:
            pass
        refreshed = get_client_by_tg_id(tg_int)
        if refreshed:
            return refreshed
    return client_row


async def _find_panel_emails_by_tg_id(target_tg_id: int, timeout_sec: float = 2.5) -> list[str]:
    try:
        ok, inbounds, _ = await asyncio.wait_for(fetch_inbounds(), timeout=timeout_sec)
    except Exception:
        return []
    if not ok or not inbounds:
        return []
    emails: list[str] = []
    _collect_emails_for_tg(inbounds, target_tg_id, emails)
    return emails


@router.message(F.users_shared)
async def on_users_shared_add_client(message: Message, state: FSMContext) -> None:
    if not is_admin_user(message.from_user.id if message.from_user else None):
        return
    shared = message.users_shared
    if not shared or shared.request_id != REQUEST_ADD_USER_ID or not shared.users:
        return

    await state.clear()
    picked = shared.users[0]
    target_tg_id = int(picked.user_id)
    first_name = getattr(picked, "first_name", None) or ""
    last_name = getattr(picked, "last_name", None) or ""
    full_name = " ".join(p for p in (first_name.strip(), last_name.strip()) if p).strip() or None
    username = getattr(picked, "username", None)

    panel_emails = await _find_panel_emails_by_tg_id(target_tg_id)
    panel_login = panel_emails[0] if panel_emails else None

    client_row, is_new = grant_manual_user_access(
        telegram_id=target_tg_id,
        name=full_name,
        username=panel_login or username,
    )

    if panel_login:
        try:
            from services.clients_db import _connect, ensure_clients_table
            ensure_clients_table()
            with _connect() as conn:
                conn.execute(
                    "UPDATE clients SET login = ? WHERE telegram_id = ?",
                    (panel_login, target_tg_id),
                )
                conn.commit()
        except Exception:
            pass
        saved_login_display = f"<code>{escape(', '.join(panel_emails))}</code>"
        panel_status_line = f"• Логин (из панели): {saved_login_display}"
        display_name = escape(full_name or panel_login)
    else:
        existing_row = get_client_by_tg_id(target_tg_id)
        existing_login = str((existing_row or {}).get("login") or "").strip()
        if existing_login and not existing_login.startswith(f"tg_{target_tg_id}"):
            panel_status_line = f"• Логин (из базы/учётки): <code>{escape(existing_login)}</code> (инбаунды не назначены)"
            display_name = escape(full_name or existing_login)
        elif existing_row:
            panel_status_line = "• Учётная запись найдена (активные инбаунды не назначены)"
            display_name = escape(full_name or existing_login or f"User {target_tg_id}")
        else:
            panel_status_line = "• Панель 3X-UI: <b>TG ID не найден — добавьте пользователя в панель</b>"
            display_name = escape(full_name or "Не указано (добавьте в панель)")

    status_title = "✅ <b>ПОЛЬЗОВАТЕЛЬ ДОБАВЛЕН</b>" if is_new else "✅ <b>ДОСТУП ОБНОВЛЁН</b>"

    await message.answer(
        f"{status_title}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"• Имя: <b>{display_name}</b>\n"
        f"{panel_status_line}\n"
        f"• Telegram ID: <code>{target_tg_id}</code>\n\n"
        "Данные сохранены в <code>clients.db</code>. "
        "Когда пользователь зайдёт в бот и нажмёт <code>/start</code>, "
        "он сразу получит доступ в личный кабинет.",
        reply_markup=get_users_manage_reply_keyboard(),
        parse_mode="HTML",
    )

    users = list_clients()
    if users:
        await message.answer(
            f"👥 <b>ПОЛЬЗОВАТЕЛИ</b> (<code>{len(users)}</code>)\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Обновлённый список пользователей:",
            reply_markup=build_users_inline_keyboard(users),
            parse_mode="HTML",
        )


@router.callback_query(F.data == "portal_users_back")
async def on_users_back_click(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin_user(callback.from_user.id if callback.from_user else None):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    await state.clear()
    users = list_clients()
    if not users:
        await callback.answer("Список пуст", show_alert=True)
        return

    await callback.message.edit_text(
        f"👥 <b>ПОЛЬЗОВАТЕЛИ</b> (<code>{len(users)}</code>)\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Выберите пользователя:",
        reply_markup=build_users_inline_keyboard(users),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("portal_user:"))
async def on_user_button_click(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin_user(callback.from_user.id if callback.from_user else None):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    await state.clear()
    raw_id = callback.data.split(":", 1)[1]
    found = get_client_by_id(raw_id)
    if not found:
        await callback.answer("Пользователь не найден", show_alert=True)
        return

    panel_device = await _resolve_panel_device_info(found)
    await callback.message.edit_text(
        _format_user_card_text(found, panel_device=panel_device),
        reply_markup=build_user_card_keyboard(found["id"]),
        parse_mode="HTML",
    )
    await callback.answer()




@router.callback_query(F.data.startswith("del_user_ask:"))
async def on_delete_user_ask(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin_user(callback.from_user.id if callback.from_user else None):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    raw_id = callback.data.split(":", 1)[1]
    found = get_client_by_id(raw_id)
    if not found:
        await callback.answer("Пользователь не найден", show_alert=True)
        return

    await state.clear()
    u_name = escape(str(found.get("name") or found.get("login") or f"ID {raw_id}"))
    u_tg = escape(str(found.get("telegram_id") or "—"))
    await callback.message.edit_text(
        f"⚠️ <b>ПОДТВЕРЖДЕНИЕ УДАЛЕНИЯ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"Удалить пользователя <b>{u_name}</b> (TG ID: <code>{u_tg}</code>) из базы <code>clients.db</code>?",
        reply_markup=build_user_delete_confirm_keyboard(found["id"]),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("del_user_yes:"))
async def on_delete_user_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin_user(callback.from_user.id if callback.from_user else None):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    raw_id = callback.data.split(":", 1)[1]
    await state.clear()
    deleted = delete_client_by_id(raw_id)
    if not deleted:
        await callback.answer("Пользователь уже удалён или не найден", show_alert=True)
        return

    d_name = escape(str(deleted.get("name") or deleted.get("login") or f"ID {raw_id}"))
    d_tg = escape(str(deleted.get("telegram_id") or "—"))
    users = list_clients()

    await callback.answer("Пользователь удалён")
    if not users:
        await callback.message.edit_text(
            f"🗑 Пользователь <b>{d_name}</b> (TG ID: <code>{d_tg}</code>) удалён из базы.\n"
            "В базе <code>clients.db</code> больше нет пользователей.",
            parse_mode="HTML",
        )
        return

    await callback.message.edit_text(
        f"🗑 Пользователь <b>{d_name}</b> (TG ID: <code>{d_tg}</code>) удалён из базы.\n\n"
        f"👥 <b>ПОЛЬЗОВАТЕЛИ</b> (<code>{len(users)}</code>)\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Выберите пользователя:",
        reply_markup=build_users_inline_keyboard(users),
        parse_mode="HTML",
    )

@router.callback_query(F.data.startswith("edit_user:"))
async def on_edit_user_field_click(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin_user(callback.from_user.id if callback.from_user else None):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer("Некорректные данные", show_alert=True)
        return

    _, raw_id, field = parts
    if field not in FIELD_LABELS:
        await callback.answer("Поле недоступно для редактирования", show_alert=True)
        return

    found = get_client_by_id(raw_id)
    if not found:
        await callback.answer("Пользователь не найден", show_alert=True)
        return

    await state.set_state(EditClientState.waiting_value)
    await state.update_data(client_id=int(raw_id), field=field)

    cancel_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_edit_user:{raw_id}")]
        ]
    )
    user_name = escape(str(found.get("name") or found.get("login") or raw_id))
    await callback.message.answer(
        f"✏️ Редактирование клиента <b>{user_name}</b>\n"
        f"Введите новое значение для поля <b>{FIELD_LABELS[field]}</b>:",
        reply_markup=cancel_kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cancel_edit_user:"))
async def on_cancel_edit_user(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin_user(callback.from_user.id if callback.from_user else None):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    raw_id = callback.data.split(":", 1)[1]
    await state.clear()
    found = get_client_by_id(raw_id)
    if found:
        panel_device = await _resolve_panel_device_info(found)
        await callback.message.edit_text(
            _format_user_card_text(found, panel_device=panel_device),
            reply_markup=build_user_card_keyboard(found["id"]),
            parse_mode="HTML",
        )
    else:
        await callback.message.edit_text("❌ Редактирование отменено.")
    await callback.answer("Отменено")


@router.message(EditClientState.waiting_value)
async def process_edit_user_value(message: Message, state: FSMContext) -> None:
    if not is_admin_user(message.from_user.id if message.from_user else None):
        await state.clear()
        return

    new_val = (message.text or "").strip()
    if not new_val:
        await message.answer("⚠️ Отправьте текстовое значение.")
        return

    data = await state.get_data()
    client_id = data.get("client_id")
    field = data.get("field")
    await state.clear()

    if not client_id or not field:
        await message.answer("⚠️ Не удалось обновить данные в базе.")
        return

    if field == "login":
        try:
            from services.clients_db import _connect, ensure_clients_table
            ensure_clients_table()
            with _connect() as conn:
                dup = conn.execute(
                    "SELECT id FROM clients WHERE login = ? AND id != ? LIMIT 1",
                    (new_val, int(client_id)),
                ).fetchone()
            if dup:
                await message.answer(
                    f"⚠️ Логин <code>{escape(new_val)}</code> уже закреплён за другим пользователем.",
                    parse_mode="HTML",
                )
                return
        except Exception:
            pass

    if not update_client_field(client_id, field, new_val):
        await message.answer("⚠️ Не удалось обновить данные в базе.")
        return

    found = get_client_by_id(client_id)
    if found and field != "login":
        found = await sync_client_login_from_panel(found) or found
    if not found:
        await message.answer("✅ Значение обновлено.")
        return

    panel_device = await _resolve_panel_device_info(found)
    await message.answer(
        f"✅ Данные обновлены!\n\n{_format_user_card_text(found, panel_device=panel_device)}",
        reply_markup=build_user_card_keyboard(found["id"]),
        parse_mode="HTML",
    )


def _fmt_bytes(val) -> str:
    if val is None or isinstance(val, bool):
        return "—"
    try:
        num = float(val)
    except (TypeError, ValueError):
        return "—"
    if num <= 0:
        return "0 Б" if num == 0 else "—"
    try:
        from services.format_bytes import format_bytes
        return str(format_bytes(num))
    except Exception:
        for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
            if num < 1024 or unit == "ТБ":
                return f"{num:.1f} {unit}" if unit != "Б" else f"{int(num)} {unit}"
            num /= 1024.0
        return "—"


def _fmt_expiry(raw_ts) -> str:
    if raw_ts in (None, "", 0, "0", False):
        return "Бессрочно"
    try:
        ts = int(raw_ts)
    except (TypeError, ValueError):
        return str(raw_ts)
    if ts <= 0:
        return "Бессрочно"
    if ts > 10_000_000_000:
        ts //= 1000
    from datetime import datetime, timezone
    dt = datetime.fromtimestamp(ts, tz=timezone.utc).astimezone()
    return dt.strftime("%d.%m.%Y %H:%M")


async def _build_subscription_text(uid: int, client_row: dict | None) -> str:
    emails: list[str] = []
    for key in ("login", "login2"):
        v = str((client_row or {}).get(key) or "").strip()
        if v and v not in emails:
            emails.append(v)

    profile: dict = {}
    raw_client: dict = {}
    inbound_id = None
    matched_email: str | None = None
    linked_inbound_ids: list[str] = []
    linked_inbound_names: list[str] = []

    up_sum = 0.0
    down_sum = 0.0
    found_stats = False
    limit_num = 0.0
    expiry_candidates = []
    enable_candidates = []
    sub_id_candidate = None

    try:
        from api.client_detail_api import fetch_client_profile
        from api.clients_manage_api import get_raw_client_and_inbound
        from api.inbounds_api import fetch_inbounds
    except Exception:
        fetch_client_profile = None
        get_raw_client_and_inbound = None
        fetch_inbounds = None

    for em in emails:
        if fetch_client_profile:
            try:
                p = await fetch_client_profile(em)
                if isinstance(p, dict) and p:
                    profile = p
                    matched_email = em
            except Exception:
                pass
        if get_raw_client_and_inbound:
            try:
                rc, ib_id = await get_raw_client_and_inbound(em)
                if isinstance(rc, dict) and rc:
                    raw_client = rc
                    inbound_id = ib_id
                    matched_email = matched_email or em
                    break
            except Exception:
                pass

    if not matched_email and emails:
        matched_email = emails[0]

    target_emails = set(emails)
    if matched_email:
        target_emails.add(matched_email)

    fresh_inbounds: list[dict] | None = None
    try:
        from api.panel_client import Panel3XUIClient
        _raw_resp = await Panel3XUIClient().get_api("/inbounds/list")
        if isinstance(_raw_resp, dict) and _raw_resp.get("success", True) and isinstance(_raw_resp.get("obj"), list):
            fresh_inbounds = [x for x in _raw_resp["obj"] if isinstance(x, dict)]
    except Exception:
        fresh_inbounds = None

    if (fresh_inbounds is not None or fetch_inbounds) and target_emails:
        if fresh_inbounds is not None:
            ok, inbounds_list = True, fresh_inbounds
        else:
            try:
                ok, inbounds_list, _ = await fetch_inbounds()
            except Exception:
                ok, inbounds_list = False, []

        if ok and isinstance(inbounds_list, list):
            for ib in inbounds_list:
                if not isinstance(ib, dict):
                    continue
                ib_num = ib.get("id")

                settings_raw = ib.get("settings")
                settings_dict = {}
                if isinstance(settings_raw, dict):
                    settings_dict = settings_raw
                elif isinstance(settings_raw, str) and settings_raw.strip():
                    try:
                        import json
                        parsed_s = json.loads(settings_raw)
                        if isinstance(parsed_s, dict):
                            settings_dict = parsed_s
                    except Exception:
                        pass

                active_client_emails_in_ib: set[str] = set()
                for c in settings_dict.get("clients") or []:
                    if isinstance(c, dict):
                        c_email = str(c.get("email") or "").strip()
                        if c_email in target_emails:
                            active_client_emails_in_ib.add(c_email)
                            matched_email = matched_email or c_email
                            if not raw_client:
                                raw_client = dict(c)
                            if ib_num is not None and str(ib_num) not in linked_inbound_ids:
                                linked_inbound_ids.append(str(ib_num))
                                if inbound_id is None:
                                    inbound_id = ib_num
                            _ib_title = str(ib.get("remark") or ib.get("tag") or "").strip()
                            _ib_label = _ib_title if _ib_title else (f"#{ib_num}" if ib_num is not None else "")
                            if _ib_label and _ib_label not in linked_inbound_names:
                                linked_inbound_names.append(_ib_label)
                            if c.get("expiryTime") not in (None, "", 0, "0"):
                                expiry_candidates.append(c.get("expiryTime"))
                            if "enable" in c and c.get("enable") is not None:
                                enable_candidates.append(c.get("enable"))
                            if c.get("subId") and not sub_id_candidate:
                                sub_id_candidate = c.get("subId")
                            for lk in ("totalGB", "total"):
                                lv = c.get(lk)
                                if lv not in (None, "", 0, "0"):
                                    try:
                                        lf = float(lv)
                                        if lf > limit_num:
                                            limit_num = lf
                                    except (TypeError, ValueError):
                                        pass

                stats_list = ib.get("clientStats") or []
                if isinstance(stats_list, list) and active_client_emails_in_ib:
                    for st in stats_list:
                        if not isinstance(st, dict):
                            continue
                        st_email = str(st.get("email") or "").strip()
                        if st_email in active_client_emails_in_ib:
                            found_stats = True
                            try:
                                up_sum += float(st.get("up") or 0)
                            except (TypeError, ValueError):
                                pass
                            try:
                                down_sum += float(st.get("down") or 0)
                            except (TypeError, ValueError):
                                pass
                            for lk in ("totalGB", "total"):
                                lv = st.get(lk)
                                if lv not in (None, "", 0, "0"):
                                    try:
                                        lf = float(lv)
                                        if lf > limit_num:
                                            limit_num = lf
                                    except (TypeError, ValueError):
                                        pass

    sub_client = profile.get("client") if isinstance(profile.get("client"), dict) else {}
    merged: dict = {}
    merged.update(raw_client)
    merged.update(sub_client)
    if isinstance(profile, dict):
        for k, v in profile.items():
            if k != "client":
                merged.setdefault(k, v)

    if not found_stats:
        for uk in ("up",):
            if merged.get(uk) not in (None, ""):
                try:
                    up_sum += float(merged.get(uk) or 0)
                    found_stats = True
                except (TypeError, ValueError):
                    pass
        for dk in ("down",):
            if merged.get(dk) not in (None, ""):
                try:
                    down_sum += float(merged.get(dk) or 0)
                    found_stats = True
                except (TypeError, ValueError):
                    pass

    if limit_num <= 0:
        for lk in ("totalGB", "total"):
            lv = merged.get(lk)
            if lv not in (None, "", 0, "0"):
                try:
                    limit_num = float(lv)
                    break
                except (TypeError, ValueError):
                    pass

    name = escape(str((client_row or {}).get("name") or merged.get("comment") or merged.get("email") or f"ID {uid}"))
    email_disp = escape(str(matched_email or merged.get("email") or "—"))

    def _parse_enable_flag(val) -> bool | None:
        if val is None:
            return None
        if isinstance(val, bool):
            return val
        if isinstance(val, (int, float)):
            return bool(val)
        if isinstance(val, str):
            low = val.strip().lower()
            if low in ("true", "1", "yes", "on", "enabled", "active"):
                return True
            if low in ("false", "0", "no", "off", "disabled", "inactive"):
                return False
        return bool(val)

    enabled_raw = None
    for candidate_source in (sub_client, raw_client, merged):
        if isinstance(candidate_source, dict) and "enable" in candidate_source:
            parsed = _parse_enable_flag(candidate_source.get("enable"))
            if parsed is not None:
                enabled_raw = parsed
                break

    if enabled_raw is None and enable_candidates:
        parsed_list = [_parse_enable_flag(x) for x in enable_candidates]
        parsed_list = [x for x in parsed_list if x is not None]
        if parsed_list:
            enabled_raw = any(parsed_list)

    if enabled_raw is None:
        status_text = "🟢 Активна" if (merged or found_stats or (client_row or {}).get("is_active", 1)) else "⚪ Неактивна"
    else:
        status_text = "🟢 Активна" if enabled_raw else "🔴 Отключена"

    try:
        from services.tariff_change_watcher import _collect_limits_and_usage
        if fresh_inbounds is not None and matched_email:
            _w_map = _collect_limits_and_usage(fresh_inbounds)
            if matched_email in _w_map:
                _w_lim, _w_used = _w_map[matched_email]
                if _w_lim > 0:
                    limit_num = float(_w_lim)
                if _w_used > 0 or found_stats:
                    used_sum_val = float(_w_used)
                    found_stats = True
                else:
                    used_sum_val = up_sum + down_sum
            else:
                used_sum_val = up_sum + down_sum
        else:
            used_sum_val = up_sum + down_sum
    except Exception:
        used_sum_val = up_sum + down_sum

    used_total = used_sum_val
    used_str = _fmt_bytes(used_total) if (found_stats or used_total > 0) else "—"

    if limit_num > 0:
        limit_str = _fmt_bytes(limit_num)
        remain_str = _fmt_bytes(max(0.0, limit_num - used_total))
    else:
        limit_str = "Безлимит"
        remain_str = "—"

    expiry_raw = expiry_candidates[0] if expiry_candidates else (
        merged.get("expiryTime") if merged.get("expiryTime") is not None else merged.get("expiry_time")
    )
    expiry_str = _fmt_expiry(expiry_raw)

    from services.tariff_plans import get_account_billing_window, resolve_tariff_price_rub

    tariff_title = resolve_tariff_name(limit_num)
    price_rub = resolve_tariff_price_rub(limit_num)
    period_str, rem_days_str = get_account_billing_window(expiry_raw)

    device_lookup_row = dict(client_row) if isinstance(client_row, dict) else {}
    if matched_email and not device_lookup_row.get("login"):
        device_lookup_row["login"] = matched_email
    panel_model, panel_client = await _resolve_panel_device_info(device_lookup_row)
    db_model = str(device_lookup_row.get("hwid") or "").strip()
    final_model = panel_model or db_model or "—"
    final_program = panel_client or "—"

    lines = [
        "📡 <b>МОЯ ПОДПИСКА</b>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    if tariff_title:
        t_low = str(tariff_title).lower()
        if "семейн" in t_low or "family" in t_low:
            tariff_badge = EMOJI_FAMILY_HTML
        elif "vip" in t_low:
            tariff_badge = EMOJI_VIP_HTML
        else:
            tariff_badge = EMOJI_TARIFF_GEM_HTML
        lines.append(f"• Тариф: <b>{escape(tariff_title)}</b> {tariff_badge}")
    if price_rub is not None:
        lines.append(f"• Плата за месяц: <b>{price_rub} ₽</b>")
    lines.append(f"<code>{escape(period_str)}</code>")
    lines.append(f"<code>{escape(rem_days_str)}</code>")
    lines.extend([
        "",
        f"Модель: <code>{escape(final_model)}</code>",
        f"Программа: <code>{escape(final_program)}</code>",
        "",
        f"• Клиент: <b>{name}</b>",
        f"• Аккаунт (email): <code>{email_disp}</code>",
        f"• Статус: <code>{status_text}</code>",
        f"• Использовано: <code>{used_str}</code>",
        f"• Лимит трафика: <code>{limit_str}</code>",
    ])
    if remain_str != "—":
        lines.append(f"• Остаток трафика: <code>{remain_str}</code>")
    lines.append(f"• Срок действия: <code>{escape(expiry_str)}</code>")

    server_items = [escape(str(n).strip()) for n in linked_inbound_names if str(n).strip()]
    if not server_items and inbound_id is not None:
        server_items = [f"#{escape(str(inbound_id))}"]

    if server_items:
        lines.extend(["", "• Ваши сервера:"])
        for idx, srv in enumerate(server_items):
            suffix = "," if idx < len(server_items) - 1 else ""
            lines.append(f"<b>{srv}</b>{suffix}")



    return "\n".join(lines)


def _build_my_sub_keyboard(tg_id: int) -> InlineKeyboardMarkup:
    from services.daily_summary_watcher import is_daily_summary_enabled

    enabled = is_daily_summary_enabled(tg_id)
    btn_text = (
        "🔔 Утренняя сводка: Вкл"
        if enabled
        else "🔕 Утренняя сводка: Выкл"
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=btn_text, callback_data="sub_daily_notify:toggle")]
        ]
    )


@router.message(F.text.in_(['Моя подписка', '⚙️ Моя подписка']))
async def stub_my_subscription(message: Message) -> None:
    uid = message.from_user.id if message.from_user else None
    if uid is None:
        return
    client = get_client_by_tg_id(uid)
    if not client and not is_admin_user(uid):
        return

    text = await _build_subscription_text(uid, client)
    await message.answer(
        text,
        reply_markup=_build_my_sub_keyboard(uid),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "sub_daily_notify:toggle")
async def toggle_my_sub_daily_notify(callback: CallbackQuery) -> None:
    from services.daily_summary_watcher import is_daily_summary_enabled, set_daily_summary_enabled

    uid = callback.from_user.id if callback.from_user else None
    if uid is None:
        await callback.answer()
        return
    client = get_client_by_tg_id(uid)
    if not client and not is_admin_user(uid):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    new_state = not is_daily_summary_enabled(uid)
    set_daily_summary_enabled(uid, new_state)
    await callback.answer(
        "Утренняя сводка в 08:00 МСК включена"
        if new_state
        else "Утренняя сводка отключена"
    )
    if callback.message:
        try:
            await callback.message.edit_reply_markup(reply_markup=_build_my_sub_keyboard(uid))
        except Exception:
            pass


def build_app_platform_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                apply_custom_emoji_to_button(InlineKeyboardButton(text="iPhone", callback_data="client_app:iphone"), EMOJI_SMILEY_ID),
                apply_custom_emoji_to_button(InlineKeyboardButton(text="Android", callback_data="client_app:android"), EMOJI_ANDROID_ID),
            ],
            [
                InlineKeyboardButton(text="Боты от SLK", callback_data="client_app:bots"),
            ],
        ]
    )


@router.message(F.text.in_(['Приложение', '📱 Приложение']))
async def stub_client_app(message: Message) -> None:
    uid = message.from_user.id if message.from_user else None
    client = get_client_by_tg_id(uid)
    if not client and not is_admin_user(uid):
        return

    await message.answer(
        "📱 <b>ПРИЛОЖЕНИЕ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Выберите платформу:",
        reply_markup=build_app_platform_keyboard(),
        parse_mode="HTML",
    )


def _find_latest_apk_in_apps() -> str | None:
    import os
    apps_dir = "/opt/SLK_BOT_3X-UI/apps"
    if not os.path.isdir(apps_dir):
        return None
    apk_files = []
    for name in os.listdir(apps_dir):
        full_path = os.path.join(apps_dir, name)
        if os.path.isfile(full_path) and name.lower().endswith(".apk"):
            try:
                mtime = os.path.getmtime(full_path)
            except OSError:
                mtime = 0.0
            apk_files.append((mtime, full_path))
    if not apk_files:
        return None
    apk_files.sort(key=lambda item: item[0], reverse=True)
    return apk_files[0][1]


@router.callback_query(F.data.startswith("client_app:"))
async def on_client_app_platform(callback: CallbackQuery) -> None:
    uid = callback.from_user.id if callback.from_user else None
    client = get_client_by_tg_id(uid)
    if not client and not is_admin_user(uid):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    platform = callback.data.split(":", 1)[1]
    if platform == "bots":
        await callback.answer("Открываю ботов от SLK")
        if callback.message:
            kb = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text="Скачивает видео",
                            url="https://t.me/Slkdownload_bot",
                        )
                    ],
                    [
                        InlineKeyboardButton(
                            text="Игры и цены для PlayStation",
                            url="https://t.me/slkplay_bot",
                        )
                    ],
                ]
            )
            await callback.message.answer(
                "🤖 <b>БОТЫ ОТ SLK</b>\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "Выберите нужного бота — он откроется сразу по нажатию:",
                reply_markup=kb,
                parse_mode="HTML",
            )
        return

    if platform == "iphone":
        await callback.answer("Открываю ссылку для iPhone")
        if callback.message:
            app_url = "https://apps.apple.com/us/app/incy/id6756943388"
            kb = InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text=" Скачать в App Store", url=app_url)]
                ]
            )
            await callback.message.answer(
                f"📱 <b>iPhone (App Store)</b>\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"Ссылка на приложение: <a href=\"{app_url}\">{app_url}</a>",
                reply_markup=kb,
                parse_mode="HTML",
            )
        return

    def _read_android_apk_settings() -> tuple[str, str]:
        import os
        default_url = "https://bots.slk-elifecomp.ru/"
        default_mode = "webapp"
        url = ""
        mode = ""
        env_file = "/opt/SLK_BOT_3X-UI/.env"
        try:
            with open(env_file, encoding="utf-8", errors="ignore") as f:
                for line in f:
                    s = line.strip()
                    if not s or s.startswith("#") or "=" not in s:
                        continue
                    k, v = s.split("=", 1)
                    key = k.strip()
                    val = v.strip().strip('"').strip("'")
                    if key == "ANDROID_APK_URL" and val:
                        url = val
                    elif key == "ANDROID_APK_OPEN_MODE" and val:
                        mode = val.lower()
        except OSError:
            pass
        if not url:
            url = (os.getenv("ANDROID_APK_URL") or default_url).strip() or default_url
        if not mode:
            mode = (os.getenv("ANDROID_APK_OPEN_MODE") or default_mode).strip().lower() or default_mode
        return url, mode

    android_url, android_mode = _read_android_apk_settings()
    try:
        from aiogram.types import WebAppInfo
    except ImportError:
        WebAppInfo = None

    if android_mode in ("webapp", "miniapp", "mini_app", "app") and WebAppInfo is not None and android_url.startswith("https://"):
        apk_btn = InlineKeyboardButton(text="🌐 Скачать APK (Android)", web_app=WebAppInfo(url=android_url))
    else:
        apk_btn = InlineKeyboardButton(text="🌐 Скачать APK (Android)", url=android_url)

    kb = InlineKeyboardMarkup(inline_keyboard=[[apk_btn]])
    if callback.message:
        await callback.answer()
        await callback.message.answer(
            f"📲 <b>Android (APK)</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"Страница загрузки и инструкция: <a href=\"{android_url}\">{android_url}</a>",
            reply_markup=kb,
            parse_mode="HTML",
        )
    else:
        await callback.answer(f"Открыть страницу: {android_url}", show_alert=True)
    return

def _collect_broadcast_recipients() -> list[int]:
    seen: set[int] = set()
    recipients: list[int] = []
    for row in list_clients(limit=100000):
        raw_id = row.get("telegram_id")
        if raw_id is None:
            continue
        try:
            uid = int(raw_id)
        except (TypeError, ValueError):
            continue
        if uid > 0 and uid not in seen:
            seen.add(uid)
            recipients.append(uid)
    return recipients


def _build_broadcast_card_text(body: str, sender_label: str = "Администратор SLK", max_len: int = 4096) -> str:
    clean_body = (body or "").strip()
    header = "📣 <b>СООБЩЕНИЕ ОТ SLK</b>\n━━━━━━━━━━━━━━━━━━━━\n"
    footer = f"\n━━━━━━━━━━━━━━━━━━━━\n<i>От: {escape(sender_label)}</i>"
    available = max_len - len(header) - len(footer)
    if available < 20:
        return (header + escape(clean_body))[:max_len]
    if len(clean_body) > available:
        clean_body = clean_body[: max(0, available - 1)] + "…"
    return f"{header}{escape(clean_body)}{footer}"


async def _send_broadcast_card(bot, chat_id: int, src_chat_id: int, src_message_id: int, body: str, has_media: bool, sender_label: str = "Администратор SLK") -> None:
    if has_media:
        caption_html = _build_broadcast_card_text(body, sender_label="Администратор SLK", max_len=1024)
        await bot.copy_message(
            chat_id=chat_id,
            from_chat_id=src_chat_id,
            message_id=src_message_id,
            caption=caption_html,
            parse_mode="HTML",
        )
    else:
        card_html = _build_broadcast_card_text(body, sender_label="Администратор SLK", max_len=4096)
        await bot.send_message(
            chat_id=chat_id,
            text=card_html,
            parse_mode="HTML",
        )


def _collect_broadcast_candidates() -> list[tuple[int, str]]:
    seen: set[int] = set()
    candidates: list[tuple[int, str]] = []
    for row in list_clients(limit=100000):
        raw_id = row.get("telegram_id")
        if raw_id is None:
            continue
        try:
            uid = int(raw_id)
        except (TypeError, ValueError):
            continue
        if uid <= 0 or uid in seen:
            continue
        seen.add(uid)
        label_name = str(row.get("name") or row.get("login") or f"ID {uid}").strip()
        candidates.append((uid, label_name))
    return candidates


def _build_broadcast_picker_keyboard(
    candidates: list[tuple[int, str]],
    selected_ids: set[int],
    page: int = 0,
    page_size: int = 8,
) -> InlineKeyboardMarkup:
    total = len(candidates)
    max_page = max(0, (total - 1) // page_size)
    page = max(0, min(page, max_page))
    chunk = candidates[page * page_size : (page + 1) * page_size]

    rows: list[list[InlineKeyboardButton]] = []
    for uid, label_name in chunk:
        mark = "[x]" if uid in selected_ids else "[ ]"
        short_name = label_name[:28]
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{mark} {short_name} ({uid})",
                    callback_data=f"bcast:tog:{uid}:{page}",
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(text="Выбрать всех", callback_data=f"bcast:all:{page}"),
            InlineKeyboardButton(text="Снять всех", callback_data=f"bcast:none:{page}"),
        ]
    )

    if max_page > 0:
        nav_row: list[InlineKeyboardButton] = []
        if page > 0:
            nav_row.append(InlineKeyboardButton(text="Назад", callback_data=f"bcast:pg:{page - 1}"))
        nav_row.append(InlineKeyboardButton(text=f"Стр. {page + 1}/{max_page + 1}", callback_data=f"bcast:pg:{page}"))
        if page < max_page:
            nav_row.append(InlineKeyboardButton(text="Далее", callback_data=f"bcast:pg:{page + 1}"))
        rows.append(nav_row)

    rows.append(
        [
            InlineKeyboardButton(
                text=f"Отправить выбранным ({len(selected_ids)})",
                callback_data="bcast:send",
            ),
            InlineKeyboardButton(text="Отмена", callback_data="bcast:cancel"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _refresh_broadcast_picker(callback: CallbackQuery, state: FSMContext, page: int = 0) -> None:
    data = await state.get_data()
    candidates = _collect_broadcast_candidates()
    valid_uids = {uid for uid, _ in candidates}
    raw_selected = data.get("bcast_selected_ids")
    if isinstance(raw_selected, list):
        selected_ids = {int(x) for x in raw_selected if int(x) in valid_uids}
    else:
        selected_ids = set(valid_uids)

    await state.update_data(bcast_selected_ids=sorted(selected_ids))
    kb = _build_broadcast_picker_keyboard(candidates, selected_ids, page=page)
    text = (
        f"Выберите получателей из базы (отмечено: <b>{len(selected_ids)}</b> из <b>{len(candidates)}</b>):"
    )
    if callback.message:
        try:
            await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
        except Exception:
            await callback.message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(F.text == BTN_BROADCAST)
async def start_broadcast(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id if message.from_user else None
    if not is_admin_user(uid):
        return
    await state.clear()
    await state.set_state(BroadcastState.waiting_message)
    candidates = _collect_broadcast_candidates()
    prompt = (
        "📣 <b>РАССЫЛКА ПОЛЬЗОВАТЕЛЯМ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"Клиентов с Telegram ID в базе: <b>{len(candidates)}</b>\n\n"
        "Отправьте одно сообщение для рассылки: текст, фото, видео или файл/документ "
        "(до 50 МБ — как в обычном чате Telegram).\n"
        "Для отмены нажмите кнопку «⬅️ В админ-панель»."
    )
    await message.answer(
        prompt,
        reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text=BTN_BACK_ADMIN)]],
            resize_keyboard=True,
        ),
        parse_mode="HTML",
    )


@router.message(BroadcastState.waiting_message)
async def receive_broadcast_message(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id if message.from_user else None
    if not is_admin_user(uid):
        return
    if message.text == BTN_BACK_ADMIN:
        await state.clear()
        await message.answer(
            "Рассылка отменена.",
            reply_markup=get_admin_keyboard_with_portal(),
        )
        return

    raw_body = message.text if message.text is not None else (message.caption or "")
    has_media = message.text is None
    sender_label = (
        message.from_user.full_name.strip()
        if message.from_user and message.from_user.full_name
        else "Администрация SLK"
    )
    candidates = _collect_broadcast_candidates()
    selected_ids = [u for u, _ in candidates]

    await state.update_data(
        bcast_chat_id=message.chat.id,
        bcast_message_id=message.message_id,
        bcast_body=raw_body,
        bcast_has_media=has_media,
        bcast_sender_label="Администратор SLK",
        bcast_selected_ids=selected_ids,
    )
    await state.set_state(BroadcastState.confirm_send)

    preview_header = (
        "👁 <b>ПРЕДПРОСМОТР РАССЫЛКИ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"Клиентов в базе: <b>{len(candidates)}</b>\n"
        "Ниже показана карточка, которая придёт выбранным пользователям:"
    )
    await message.answer(preview_header, parse_mode="HTML")
    try:
        await _send_broadcast_card(
            bot=message.bot,
            chat_id=message.chat.id,
            src_chat_id=message.chat.id,
            src_message_id=message.message_id,
            body=raw_body,
            has_media=has_media,
            sender_label="Администратор SLK",
        )
    except Exception as exc:
        await state.clear()
        await message.answer(
            f"❌ Не удалось подготовить предпросмотр: <code>{escape(str(exc))}</code>",
            reply_markup=get_users_manage_reply_keyboard(),
            parse_mode="HTML",
        )
        return

    kb = _build_broadcast_picker_keyboard(candidates, set(selected_ids), page=0)
    await message.answer(
        f"Выберите получателей из базы (отмечено: <b>{len(selected_ids)}</b> из <b>{len(candidates)}</b>):",
        reply_markup=kb,
        parse_mode="HTML",
    )


@router.callback_query(BroadcastState.confirm_send, F.data.startswith("bcast:tog:"))
async def toggle_broadcast_recipient(callback: CallbackQuery, state: FSMContext) -> None:
    uid = callback.from_user.id if callback.from_user else None
    if not is_admin_user(uid):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    parts = (callback.data or "").split(":")
    if len(parts) < 4:
        await callback.answer()
        return

    try:
        target_uid = int(parts[2])
        page = int(parts[3])
    except ValueError:
        await callback.answer()
        return

    data = await state.get_data()
    selected = {int(x) for x in (data.get("bcast_selected_ids") or [])}
    if target_uid in selected:
        selected.remove(target_uid)
    else:
        selected.add(target_uid)

    await state.update_data(bcast_selected_ids=sorted(selected))
    await callback.answer()
    await _refresh_broadcast_picker(callback, state, page=page)


@router.callback_query(BroadcastState.confirm_send, F.data.startswith("bcast:all:"))
async def select_all_broadcast_recipients(callback: CallbackQuery, state: FSMContext) -> None:
    uid = callback.from_user.id if callback.from_user else None
    if not is_admin_user(uid):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    parts = (callback.data or "").split(":")
    page = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 0
    all_uids = [u for u, _ in _collect_broadcast_candidates()]
    await state.update_data(bcast_selected_ids=all_uids)
    await callback.answer(f"Выбрано: {len(all_uids)}")
    await _refresh_broadcast_picker(callback, state, page=page)


@router.callback_query(BroadcastState.confirm_send, F.data.startswith("bcast:none:"))
async def clear_all_broadcast_recipients(callback: CallbackQuery, state: FSMContext) -> None:
    uid = callback.from_user.id if callback.from_user else None
    if not is_admin_user(uid):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    parts = (callback.data or "").split(":")
    page = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 0
    await state.update_data(bcast_selected_ids=[])
    await callback.answer("Выбор снят")
    await _refresh_broadcast_picker(callback, state, page=page)


@router.callback_query(BroadcastState.confirm_send, F.data.startswith("bcast:pg:"))
async def paginate_broadcast_recipients(callback: CallbackQuery, state: FSMContext) -> None:
    uid = callback.from_user.id if callback.from_user else None
    if not is_admin_user(uid):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    parts = (callback.data or "").split(":")
    page = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 0
    await callback.answer()
    await _refresh_broadcast_picker(callback, state, page=page)


@router.callback_query(BroadcastState.confirm_send, F.data == "bcast:cancel")
async def cancel_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    uid = callback.from_user.id if callback.from_user else None
    if not is_admin_user(uid):
        await callback.answer("Недостаточно прав", show_alert=True)
        return
    await state.clear()
    await callback.answer("Отменено")
    if callback.message:
        await callback.message.answer(
            "❌ Рассылка отменена.",
            reply_markup=get_users_manage_reply_keyboard(),
        )


@router.callback_query(BroadcastState.confirm_send, F.data == "bcast:send")
async def run_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    uid = callback.from_user.id if callback.from_user else None
    if not is_admin_user(uid):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    data = await state.get_data()
    src_chat_id = data.get("bcast_chat_id")
    src_message_id = data.get("bcast_message_id")
    bcast_body = data.get("bcast_body", "")
    bcast_has_media = bool(data.get("bcast_has_media", False))
    bcast_sender_label = data.get("bcast_sender_label") or "Администрация SLK"
    raw_selected = data.get("bcast_selected_ids")

    if not src_chat_id or not src_message_id or not callback.message:
        await state.clear()
        await callback.answer()
        if callback.message:
            await callback.message.answer(
                "⚠️ Данные рассылки не найдены. Нажмите «📣 Рассылка» заново.",
                reply_markup=get_users_manage_reply_keyboard(),
            )
        return

    valid_uids = [u for u, _ in _collect_broadcast_candidates()]
    valid_set = set(valid_uids)
    if isinstance(raw_selected, list):
        recipients = [int(x) for x in raw_selected if int(x) in valid_set]
    else:
        recipients = valid_uids

    if not recipients:
        await callback.answer("Не выбран ни один получатель", show_alert=True)
        return

    await state.clear()
    await callback.answer("Запускаю рассылку...")

    sent_count = 0
    failed_count = 0

    status_msg = await callback.message.answer(
        f"🚀 Рассылка запущена: <code>0</code> / <code>{len(recipients)}</code>",
        parse_mode="HTML",
    )

    for idx, target_uid in enumerate(recipients, start=1):
        try:
            await _send_broadcast_card(
                bot=callback.bot,
                chat_id=target_uid,
                src_chat_id=int(src_chat_id),
                src_message_id=int(src_message_id),
                body=str(bcast_body),
                has_media=bcast_has_media,
                sender_label="Администратор SLK",
            )
            sent_count += 1
        except Exception:
            failed_count += 1

        if idx % 15 == 0 or idx == len(recipients):
            try:
                progress_text = (
                    f"🚀 Рассылка в процессе: <code>{idx}</code> / <code>{len(recipients)}</code>\n"
                    f"✅ Доставлено: <b>{sent_count}</b> | ⚠️ Ошибок: <b>{failed_count}</b>"
                )
                await status_msg.edit_text(progress_text, parse_mode="HTML")
            except Exception:
                pass
        await asyncio.sleep(0.05)

    summary_text = (
        "📊 <b>РАССЫЛКА ЗАВЕРШЕНА</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"• Выбрано получателей: <b>{len(recipients)}</b>\n"
        f"• Доставлено: <b>{sent_count}</b>\n"
        f"• Не доставлено: <b>{failed_count}</b>"
    )
    await callback.message.answer(
        summary_text,
        reply_markup=get_users_manage_reply_keyboard(),
        parse_mode="HTML",
    )


@router.message(F.text.in_(['Тарифы', '📱 Тарифы']))
async def handle_open_tariffs(message: Message) -> None:
    uid = message.from_user.id if message.from_user else None
    if not uid:
        return
    await message.answer(
        "💳 <b>ВЫБОР ТАРИФА</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Выберите нужный тариф ниже — заявка сразу отправится администратору:",
        reply_markup=build_tariffs_inline_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "tariff_vip_info")
@router.callback_query(F.data.startswith("tariff_info:"))
async def handle_tariff_info(callback: CallbackQuery) -> None:
    from services.tariff_plans import build_tariff_confirm_keyboard, build_tariff_info_text

    data = (callback.data or "").strip()
    if data == "tariff_vip_info":
        key = "vip"
    else:
        key = data.split(":", 1)[-1].strip()

    text = build_tariff_info_text(key)
    if not text:
        await callback.answer("Тариф не найден", show_alert=True)
        return

    if callback.message:
        await callback.message.edit_text(
            text,
            reply_markup=build_tariff_confirm_keyboard(key),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data == "tariff_back")
async def handle_tariff_back(callback: CallbackQuery) -> None:
    from services.tariff_plans import build_tariffs_inline_keyboard

    if callback.message:
        await callback.message.edit_text(
            "💳 <b>ВЫБОР ТАРИФА</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Выберите нужный тариф ниже — заявка сразу отправится администратору:",
            reply_markup=build_tariffs_inline_keyboard(),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("tariff_req:"))
async def handle_tariff_request(callback: CallbackQuery) -> None:
    from config import ADMIN_ID, ADMIN_IDS
    from services.tariff_plans import TARIFF_BY_KEY

    key = (callback.data or "").split(":", 1)[-1].strip()
    tariff = TARIFF_BY_KEY.get(key)
    if not tariff:
        await callback.answer("Тариф не найден", show_alert=True)
        return

    user = callback.from_user
    uid = user.id if user else 0
    db_client = get_client_by_tg_id(uid) if uid else None
    client_name = (
        (db_client or {}).get("name")
        or (user.full_name if user else "")
        or f"ID {uid}"
    )
    login_val = str((db_client or {}).get("login") or "").strip()
    login2_val = str((db_client or {}).get("login2") or "").strip()
    logins = [x for x in (login_val, login2_val) if x]
    logins_disp = ", ".join(logins) if logins else "—"
    username_str = f"@{user.username}" if (user and user.username) else "—"

    card_lines = [str(x) for x in (tariff.get("card_lines") or [])]
    tariff_details_html = "\n".join(card_lines) if card_lines else f"<b>{escape(str(tariff['name']))}</b>"

    admin_text = (
        "📩 <b>ЗАПРОС НА СМЕНУ ТАРИФА</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"• Клиент: <b>{escape(str(client_name))}</b>\n"
        f"• Логин: <code>{escape(logins_disp)}</code>\n"
        f"• Telegram ID: <code>{uid}</code> ({escape(username_str)})\n"
        f"• Желаемый тариф: <b>{escape(str(tariff['name']))}</b> ({escape(str(tariff['short']))})\n\n"
        "📋 <b>Условия тарифа к подключению:</b>\n"
        f"{tariff_details_html}"
    )

    decision_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Одобрить",
                    callback_data=f"tariff_dec:ok:{uid}:{key}",
                ),
                InlineKeyboardButton(
                    text="❌ Отказать",
                    callback_data=f"tariff_dec:no:{uid}:{key}",
                ),
            ]
        ]
    )

    targets: set[int] = set(ADMIN_IDS or set())
    if ADMIN_ID:
        targets.add(int(ADMIN_ID))

    sent_any = False
    for admin_id in targets:
        try:
            await callback.bot.send_message(
                chat_id=admin_id,
                text=admin_text,
                reply_markup=decision_kb,
                parse_mode="HTML",
            )
            sent_any = True
        except Exception:
            pass

    if sent_any:
        await callback.answer("✅ Запрос отправлен администратору", show_alert=False)
        if callback.message:
            await callback.message.edit_text(
                f"✅ Запрос на <b>{escape(str(tariff['name']))}</b> отправлен администратору.",
                parse_mode="HTML",
            )
    else:
        await callback.answer("⚠️ Не удалось отправить запрос администратору", show_alert=True)


@router.callback_query(F.data.startswith("tariff_dec:"))
async def handle_tariff_decision(callback: CallbackQuery) -> None:
    actor_id = callback.from_user.id if callback.from_user else None
    if not is_admin_user(actor_id):
        await callback.answer("Доступ запрещён", show_alert=True)
        return

    parts = (callback.data or "").split(":")
    if len(parts) != 4:
        await callback.answer("Некорректные данные", show_alert=True)
        return

    _, action, raw_uid, key = parts
    try:
        target_uid = int(raw_uid)
    except ValueError:
        await callback.answer("Некорректный ID клиента", show_alert=True)
        return

    from services.client_edit_service import apply_set_limit_gb
    from services.tariff_plans import TARIFF_BY_KEY

    tariff = TARIFF_BY_KEY.get(key)
    if not tariff:
        await callback.answer("Тариф не найден", show_alert=True)
        return

    db_client = get_client_by_tg_id(target_uid) or {}
    client_name = str(db_client.get("name") or f"ID {target_uid}")
    logins = [
        str(db_client.get("login") or "").strip(),
        str(db_client.get("login2") or "").strip(),
    ]
    logins = [x for x in logins if x]

    base_text = callback.message.html_text if (callback.message and callback.message.html_text) else ""

    if action == "ok":
        if not logins:
            await callback.answer("У клиента не указан логин в панели", show_alert=True)
            return

        gb_val = float(tariff.get("gb") or 0)
        applied_any = False
        last_err = ""
        for lg in logins:
            ok, err = await apply_set_limit_gb(lg, gb_val)
            if ok:
                applied_any = True
            else:
                last_err = err

        if not applied_any:
            await callback.answer(f"Ошибка: {last_err or 'не удалось обновить лимит'}", show_alert=True)
            return

        vip_extra_note = ""
        if key == "vip":
            vip_extra_note = "\n• Лимит трафика: <b>300 ГБ</b>\n• Инбаунды и RU-обход настраиваются вручную администратором"

        try:
            await callback.bot.send_message(
                chat_id=target_uid,
                text=(
                    "✅ <b>ЗАЯВКА ОДОБРЕНА</b>\n"
                    "━━━━━━━━━━━━━━━━━━━━\n"
                    f"Здравствуйте, <b>{escape(client_name)}</b>!\n\n"
                    f"Ваш запрос на <b>{escape(str(tariff['name']))}</b> одобрен. Лимит трафика в панели обновлён."
                    f"{vip_extra_note}"
                ),
                parse_mode="HTML",
            )
        except Exception:
            pass

        await callback.answer("✅ Тариф одобрен и применён", show_alert=False)
        if callback.message:
            await callback.message.edit_text(
                f"{base_text}\n\n✅ <b>Одобрено</b> (применён: <b>{escape(str(tariff['name']))}</b>)",
                parse_mode="HTML",
            )

    elif action == "no":
        reject_card = (
            "❌ <b>ЗАЯВКА ОТКЛОНЕНА</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"Здравствуйте, <b>{escape(client_name)}</b>!\n\n"
            f"Запрошенный тариф: <b>{escape(str(tariff['name']))}</b>\n"
            "Простите, данный тариф вам не доступен."
        )
        try:
            await callback.bot.send_message(
                chat_id=target_uid,
                text=reject_card,
                parse_mode="HTML",
            )
        except Exception:
            pass

        await callback.answer("❌ Запрос отклонён", show_alert=False)
        if callback.message:
            await callback.message.edit_text(
                f"{base_text}\n\n❌ <b>Отказано</b>",
                parse_mode="HTML",
            )


@router.message(F.text == BTN_TECH_PASSPORT)
async def show_tech_passport(message: Message) -> None:
    uid = message.from_user.id if message.from_user else None
    if uid is None or not is_admin_user(uid):
        return

    from services.tech_passport import build_tech_passport_messages, get_tech_passport_bytes

    for part in build_tech_passport_messages():
        await message.answer(part, parse_mode="HTML")

    doc = BufferedInputFile(
        get_tech_passport_bytes(),
        filename="SLK_BOT_3X-UI_Tech_Passport.md",
    )
    await message.answer_document(
        document=doc,
        caption="📄 Полный технический паспорт бота SLK_BOT_3X-UI",
    )
