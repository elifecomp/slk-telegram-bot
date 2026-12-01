from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from services.custom_emojis import EMOJI_ADMIN_CLIENT_PANEL_ID, EMOJI_ADMIN_CLIENTS_ID, EMOJI_ADMIN_HOSTS_ID, EMOJI_ADMIN_INBOUND_ID, EMOJI_ADMIN_NODES_ID, EMOJI_ADMIN_ONLINE_ID, EMOJI_ADMIN_STATUS_ID, EMOJI_ADMIN_USERS_ID, apply_custom_emoji_to_keyboard_button


def get_main_keyboard() -> ReplyKeyboardMarkup:
    keyboard = [
        [
            apply_custom_emoji_to_keyboard_button(KeyboardButton(text="Статус"), EMOJI_ADMIN_STATUS_ID),
            apply_custom_emoji_to_keyboard_button(KeyboardButton(text="Онлайн"), EMOJI_ADMIN_ONLINE_ID),
        ],
        [
            apply_custom_emoji_to_keyboard_button(KeyboardButton(text="Инбаунд"), EMOJI_ADMIN_INBOUND_ID),
            apply_custom_emoji_to_keyboard_button(KeyboardButton(text="Узлы"), EMOJI_ADMIN_NODES_ID),
        ],
        [
            apply_custom_emoji_to_keyboard_button(KeyboardButton(text="Клиенты"), EMOJI_ADMIN_CLIENTS_ID),
            apply_custom_emoji_to_keyboard_button(KeyboardButton(text="Пользователи"), EMOJI_ADMIN_USERS_ID),
        ],
        [
            apply_custom_emoji_to_keyboard_button(KeyboardButton(text="Хосты"), EMOJI_ADMIN_HOSTS_ID),
            apply_custom_emoji_to_keyboard_button(KeyboardButton(text="Панель клиента"), EMOJI_ADMIN_CLIENT_PANEL_ID),
        ],
    ]
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        input_field_placeholder="Выберите раздел...",
    )
