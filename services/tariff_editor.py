import copy
import json
from pathlib import Path
import services.tariff_plans as tp

BASE_DIR = Path(__file__).resolve().parent.parent
CUSTOM_TARIFFS_PATH = BASE_DIR / "data" / "custom_tariffs.json"

_DEFAULT_SNAPSHOT: list[dict] | None = None


def _ensure_snapshot() -> list[dict]:
    global _DEFAULT_SNAPSHOT
    if _DEFAULT_SNAPSHOT is None:
        _DEFAULT_SNAPSHOT = copy.deepcopy(tp.TARIFFS)
    return copy.deepcopy(_DEFAULT_SNAPSHOT)


def load_custom_overrides() -> dict[str, dict]:
    if not CUSTOM_TARIFFS_PATH.is_file():
        return {}
    try:
        raw = json.loads(CUSTOM_TARIFFS_PATH.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def save_custom_overrides(data: dict[str, dict]) -> None:
    CUSTOM_TARIFFS_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CUSTOM_TARIFFS_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CUSTOM_TARIFFS_PATH)


def _rebuild_short(item: dict, name: str, gb: int, price: int | None) -> str:
    clean_name = name.replace("Тариф ", "", 1).strip() or name
    if gb <= 0:
        return f"{clean_name} • Безлимит"
    if price is not None:
        return f"{clean_name} • {gb} ГБ • {price} ₽/мес"
    return f"{clean_name} • {gb} ГБ"


def _update_first_header_line(lines: list[str], name: str, price: int | None, gb: int | None = None) -> list[str]:
    if not lines:
        return lines
    out = list(lines)
    clean_name = name.replace("Тариф ", "", 1).strip().upper() or name.upper()
    if price is not None:
        out[0] = f"🔹 <b>{clean_name} — {price} ₽ / месяц</b>"
    else:
        out[0] = f"🔹 <b>{clean_name}</b>"
    if gb is not None:
        for idx, line in enumerate(out):
            if "ГБ в месяц" in line or "Без ограничений по объёму" in line:
                out[idx] = "Без ограничений по объёму." if gb <= 0 else f"{gb} ГБ в месяц"
                break
    return out


def apply_custom_tariffs() -> None:
    base_list = _ensure_snapshot()
    overrides = load_custom_overrides()

    merged: list[dict] = []
    for base_item in base_list:
        item = copy.deepcopy(base_item)
        key = str(item.get("key") or "")
        ov = overrides.get(key)
        if isinstance(ov, dict):
            if "name" in ov and str(ov["name"]).strip():
                item["name"] = str(ov["name"]).strip()
                item["confirm_label"] = item["name"].replace("Тариф ", "", 1).strip().upper()
            if "price_rub" in ov:
                item["price_rub"] = None if ov["price_rub"] is None else int(ov["price_rub"])
            if "gb" in ov:
                item["gb"] = max(0, int(ov["gb"]))
            item["short"] = _rebuild_short(
                item,
                str(item.get("name") or key),
                int(item.get("gb") or 0),
                item.get("price_rub"),
            )
            if isinstance(item.get("card_lines"), list):
                item["card_lines"] = _update_first_header_line(
                    [str(x) for x in item["card_lines"]],
                    str(item.get("name") or key),
                    item.get("price_rub"),
                    int(item.get("gb") or 0),
                )
        merged.append(item)

    tp.TARIFFS[:] = merged
    tp.TARIFF_BY_KEY.clear()
    for item in tp.TARIFFS:
        tp.TARIFF_BY_KEY[str(item["key"])] = item


def update_tariff_field(key: str, field: str, raw_value: str) -> tuple[bool, str]:
    apply_custom_tariffs()
    if key not in tp.TARIFF_BY_KEY:
        return False, "Тариф не найден"

    overrides = load_custom_overrides()
    cur_ov = dict(overrides.get(key) or {})

    if field == "name":
        val = raw_value.strip()
        if not val or len(val) > 64:
            return False, "Название должно быть длиной от 1 до 64 символов"
        cur_ov["name"] = val
        overrides[key] = cur_ov
        save_custom_overrides(overrides)
        apply_custom_tariffs()
        return True, f"Название обновлено: {val}"

    if field == "price_rub":
        s = raw_value.strip().lower()
        if s in ("none", "null", "безлимит", "бесплатно", "-"):
            cur_ov["price_rub"] = None
            overrides[key] = cur_ov
            save_custom_overrides(overrides)
            apply_custom_tariffs()
            return True, "Цена снята (без цены)"
        try:
            price = int(float(s.replace("₽", "").replace("руб", "").replace(",", ".").strip()))
            if price < 0 or price > 1_000_000:
                return False, "Цена должна быть от 0 до 1 000 000 ₽"
        except ValueError:
            return False, "Введите целое число (например, 180) или «безлимит»"
        cur_ov["price_rub"] = price
        overrides[key] = cur_ov
        save_custom_overrides(overrides)
        apply_custom_tariffs()
        return True, f"Цена обновлена: {price} ₽/мес"

    if field == "gb":
        s = raw_value.strip().lower()
        if s in ("0", "∞", "безлимит", "inf"):
            gb = 0
        else:
            try:
                gb = int(float(s.replace("гб", "").replace("gb", "").replace(",", ".").strip()))
                if gb < 0 or gb > 100_000:
                    return False, "ГБ должно быть от 0 до 100 000"
            except ValueError:
                return False, "Введите число ГБ (например, 50 или 0 для безлимита)"
        cur_ov["gb"] = gb
        overrides[key] = cur_ov
        save_custom_overrides(overrides)
        apply_custom_tariffs()
        return True, ("Лимит обновлён: Безлимит" if gb == 0 else f"Лимит обновлён: {gb} ГБ")

    return False, "Неизвестное поле"


def reset_tariff_override(key: str) -> tuple[bool, str]:
    overrides = load_custom_overrides()
    if key in overrides:
        del overrides[key]
        save_custom_overrides(overrides)
    apply_custom_tariffs()
    return True, "Тариф возвращён к заводским настройкам"


apply_custom_tariffs()
