from html import escape
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
import services.tariff_plans as tp
from services.clients_db import is_admin_user
from services.tariff_editor import apply_custom_tariffs, reset_tariff_override, update_tariff_field

BTN_EDIT_TARIFFS = "✏️ Редактировать тарифы"
router = Router(name="tariff_editor")


class EditTariffState(StatesGroup):
    waiting_value = State()


def _build_tariffs_menu_kb() -> InlineKeyboardMarkup:
    apply_custom_tariffs()
    rows: list[list[InlineKeyboardButton]] = []
    for item in tp.TARIFFS:
        key = str(item.get("key") or "")
        name = str(item.get("name") or key)
        gb = int(item.get("gb") or 0)
        price = item.get("price_rub")
        gb_str = "∞ ГБ" if gb <= 0 else f"{gb} ГБ"
        price_str = f"{price} ₽" if price is not None else "—"
        rows.append([
            InlineKeyboardButton(
                text=f"{name} ({gb_str} · {price_str})",
                callback_data=f"tedit:open:{key}",
            )
        ])
    rows.append([InlineKeyboardButton(text="✖️ Закрыть", callback_data="tedit:close")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _build_tariff_card_kb(key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📝 Название", callback_data=f"tedit:field:{key}:name")],
            [
                InlineKeyboardButton(text="💰 Цена (₽)", callback_data=f"tedit:field:{key}:price_rub"),
                InlineKeyboardButton(text="📊 Гигабайты (ГБ)", callback_data=f"tedit:field:{key}:gb"),
            ],
            [InlineKeyboardButton(text="♻️ Сбросить тариф", callback_data=f"tedit:reset:{key}")],
            [InlineKeyboardButton(text="◀️ К списку тарифов", callback_data="tedit:list")],
        ]
    )


def _build_tariff_card_text(key: str, notice: str = "") -> str:
    apply_custom_tariffs()
    item = tp.TARIFF_BY_KEY.get(key) or {}
    name = escape(str(item.get("name") or key))
    gb = int(item.get("gb") or 0)
    price = item.get("price_rub")
    gb_txt = "Безлимит (0)" if gb <= 0 else ("<code>" + str(gb) + "</code> ГБ")
    price_txt = ("<code>" + str(price) + "</code> ₽/мес") if price is not None else "Не задана"
    lines = [
        "⚙️ <b>РЕДАКТИРОВАНИЕ ТАРИФА</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        "• Ключ: <code>" + escape(key) + "</code>",
        "• Название: <b>" + name + "</b>",
        "• Цена: " + price_txt,
        "• Объём: " + gb_txt,
    ]
    if notice:
        lines.extend(["", "<i>" + escape(notice) + "</i>"])
    lines.extend(["", "Выберите параметр ниже:"])
    return "\n".join(lines)


@router.message(F.text == BTN_EDIT_TARIFFS)
async def open_tariffs_editor_list(message: Message, state: FSMContext) -> None:
    if not is_admin_user(message.from_user.id if message.from_user else None):
        return
    await state.clear()
    await message.answer(
        "🛠 <b>СПИСОК ТАРИФОВ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Нажмите на тариф, чтобы изменить название, цену или гигабайты:",
        reply_markup=_build_tariffs_menu_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "tedit:list")
async def cb_tariffs_list(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin_user(callback.from_user.id if callback.from_user else None):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    if callback.message:
        await callback.message.edit_text(
            "🛠 <b>СПИСОК ТАРИФОВ</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Нажмите на тариф, чтобы изменить название, цену или гигабайты:",
            reply_markup=_build_tariffs_menu_kb(),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data == "tedit:close")
async def cb_tariffs_close(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin_user(callback.from_user.id if callback.from_user else None):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    if callback.message:
        await callback.message.delete()
    await callback.answer()


@router.callback_query(F.data.startswith("tedit:open:"))
async def cb_tariff_open(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin_user(callback.from_user.id if callback.from_user else None):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    key = callback.data.split(":", 2)[2]
    if key not in tp.TARIFF_BY_KEY:
        await callback.answer("Тариф не найден", show_alert=True)
        return
    if callback.message:
        await callback.message.edit_text(
            _build_tariff_card_text(key),
            reply_markup=_build_tariff_card_kb(key),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("tedit:reset:"))
async def cb_tariff_reset(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin_user(callback.from_user.id if callback.from_user else None):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    key = callback.data.split(":", 2)[2]
    _, status_msg = reset_tariff_override(key)
    if callback.message:
        await callback.message.edit_text(
            _build_tariff_card_text(key, notice=status_msg),
            reply_markup=_build_tariff_card_kb(key),
            parse_mode="HTML",
        )
    await callback.answer(status_msg, show_alert=False)


@router.callback_query(F.data.startswith("tedit:field:"))
async def cb_tariff_field_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin_user(callback.from_user.id if callback.from_user else None):
        await callback.answer("Нет доступа", show_alert=True)
        return
    parts = callback.data.split(":")
    if len(parts) < 4:
        await callback.answer("Некорректный запрос", show_alert=True)
        return
    key, field = parts[2], parts[3]
    if key not in tp.TARIFF_BY_KEY:
        await callback.answer("Тариф не найден", show_alert=True)
        return

    prompts = {
        "name": "Введите новое <b>название</b> тарифа (например: <code>Тариф Мини</code>):",
        "price_rub": "Введите новую <b>цену в рублях за месяц</b> (например: <code>180</code> или <code>безлимит</code>):",
        "gb": "Введите новый <b>объём трафика в ГБ</b> (например: <code>75</code> или <code>0</code> для безлимита):",
    }
    prompt_text = prompts.get(field)
    if not prompt_text:
        await callback.answer("Неизвестное поле", show_alert=True)
        return

    await state.set_state(EditTariffState.waiting_value)
    await state.update_data(
        tariff_key=key,
        field=field,
        chat_id=callback.message.chat.id if callback.message else None,
        message_id=callback.message.message_id if callback.message else None,
    )
    if callback.message:
        await callback.message.edit_text(
            _build_tariff_card_text(key) + "\n\n✍️ " + prompt_text,
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text="◀️ Отмена", callback_data="tedit:open:" + key)]]
            ),
            parse_mode="HTML",
        )
    await callback.answer()


@router.message(EditTariffState.waiting_value)
async def process_tariff_new_value(message: Message, state: FSMContext) -> None:
    if not is_admin_user(message.from_user.id if message.from_user else None):
        return
    data = await state.get_data()
    key = str(data.get("tariff_key") or "")
    field = str(data.get("field") or "")
    chat_id = data.get("chat_id")
    msg_id = data.get("message_id")

    ok, status_msg = update_tariff_field(key, field, message.text or "")
    if not ok:
        await message.answer("⚠️ " + escape(status_msg) + ". Попробуйте ещё раз:", parse_mode="HTML")
        return

    await state.clear()
    await message.answer("✅ " + escape(status_msg), parse_mode="HTML")
    if chat_id and msg_id:
        try:
            await message.bot.edit_message_text(
                chat_id=chat_id,
                message_id=msg_id,
                text=_build_tariff_card_text(key, notice=status_msg),
                reply_markup=_build_tariff_card_kb(key),
                parse_mode="HTML",
            )
        except Exception:
            pass
