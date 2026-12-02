import re
from dataclasses import dataclass


@dataclass(frozen=True)
class CountryEmoji:
    code: str
    name: str
    flag: str
    custom_emoji_id: str

    @property
    def html(self) -> str:
        return f'<tg-emoji emoji-id="{self.custom_emoji_id}">{self.flag}</tg-emoji>'


# Кастомные эмодзи флагов стран для инбаундов
# Россия (RU)
COUNTRY_RU = CountryEmoji(
    code="RU",
    name="Россия",
    flag="🇷🇺",
    custom_emoji_id="5467784510756104319",
)

# Швеция (SE)
COUNTRY_SE = CountryEmoji(
    code="SE",
    name="Швеция",
    flag="🇸🇪",
    custom_emoji_id="5370994137090767066",
)

# Польша (PL)
COUNTRY_PL = CountryEmoji(
    code="PL",
    name="Польша",
    flag="🇵🇱",
    custom_emoji_id="5291847690940852675",
)

INBOUND_COUNTRY_EMOJIS: tuple[CountryEmoji, ...] = (
    COUNTRY_RU,  # Россия
    COUNTRY_SE,  # Швеция
    COUNTRY_PL,  # Польша
)


def apply_inbound_country_emojis(text: str) -> str:
    """Заменяет известные флаги стран в названии/строке инбаунда на <tg-emoji>."""
    if not text:
        return text
    result = text
    for country in INBOUND_COUNTRY_EMOJIS:
        if country.flag in result:
            result = result.replace(country.flag, country.html)
    return result
def get_inbound_country_emoji_id(text: str | None) -> str | None:
    """Возвращает custom_emoji_id флага страны, найденного в тексте/remark инбаунда."""
    if not text:
        return None
    for country in INBOUND_COUNTRY_EMOJIS:
        if country.flag in text:
            return country.custom_emoji_id
    return None
def strip_inbound_country_flags(text: str | None) -> str:
    """Убирает известные флаги стран из текста кнопки, сохраняя приписки вроде -5G."""
    if not text:
        return ""
    result = text
    for country in INBOUND_COUNTRY_EMOJIS:
        result = result.replace(country.flag, "")
    result = re.sub(r"\s{2,}", " ", result)
    result = re.sub(r"•\s*(?=-|🪽|$)", "", result).strip(" •")
    return result
