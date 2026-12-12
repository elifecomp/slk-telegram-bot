import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, BufferedInputFile
from config import ADMIN_ID, ADMIN_IDS
from services.status_service import get_server_status_report

router = Router()
logger = logging.getLogger(__name__)


def _get_status_inline_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📋 Техпаспорт",
                    callback_data="status_tech_passport",
                )
            ]
        ]
    )


@router.message(F.text.in_(['Статус', '💾 Статус']))
async def handle_status(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return

    wait_msg = await message.answer("⏳ Запрашиваю статус сервера панели...")
    try:
        report = await get_server_status_report()
        await wait_msg.edit_text(
            report,
            parse_mode="HTML",
            reply_markup=_get_status_inline_kb(),
        )
    except Exception as e:
        logger.exception("Ошибка при получении статуса сервера")
        await wait_msg.edit_text(f"❌ Ошибка при запросе статуса:\n<code>{e}</code>", parse_mode="HTML")


@router.callback_query(F.data == "status_tech_passport")
async def handle_status_tech_passport(callback: CallbackQuery):
    uid = callback.from_user.id if callback.from_user else None
    if uid is None or uid not in ADMIN_IDS:
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    await callback.answer("Формирую техпаспорт...")
    if not callback.message:
        return

    from services.tech_passport import build_tech_passport_messages, get_tech_passport_bytes

    for part in build_tech_passport_messages():
        await callback.message.answer(part, parse_mode="HTML")

    doc = BufferedInputFile(
        get_tech_passport_bytes(),
        filename="SLK_BOT_3X-UI_Tech_Passport.md",
    )
    await callback.message.answer_document(
        document=doc,
        caption="📄 Полный технический паспорт бота SLK_BOT_3X-UI",
    )
