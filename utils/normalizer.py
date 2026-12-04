import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

TASHKENT_TZ = timezone(timedelta(hours=5))

# Yo'nalishlarning rasmiy tartibi (har biri alohida listda chiqadi)
DIRECTION_ORDER = [
    "Arxitektor",
    "Dizayner",
    "IT mutaxassis",
    "Menejer",
    "Video montajchi",
]

# Har bir yo'nalish uchun dizaynerlik rang palitrasi (Hex kodlar)
DIRECTION_THEMES: Dict[str, Dict[str, str]] = {
    "Arxitektor": {
        "accent": "1E3A8A",      # Royal Indigo
        "light": "EFF6FF",
        "border": "BFDBFE",
        "tab_title": "Arxitektor",
    },
    "Dizayner": {
        "accent": "5B21B6",      # Deep Violet
        "light": "F5F3FF",
        "border": "DDD6FE",
        "tab_title": "Dizayner",
    },
    "IT mutaxassis": {
        "accent": "0F766E",      # Deep Teal
        "light": "F0FDFA",
        "border": "99F6E4",
        "tab_title": "IT mutaxassis",
    },
    "Menejer": {
        "accent": "B45309",      # Warm Amber
        "light": "FFFBEB",
        "border": "FDE68A",
        "tab_title": "Menejer",
    },
    "Video montajchi": {
        "accent": "9F1239",      # Crimson Rose
        "light": "FFF1F2",
        "border": "FECDD3",
        "tab_title": "Video montajchi",
    },
    "Boshqa": {
        "accent": "334155",      # Slate
        "light": "F8FAFC",
        "border": "CBD5E1",
        "tab_title": "Boshqa",
    },
}

STATUS_META = {
    "new": {
        "order": 0,
        "label": "Yangi",
        "excel_text": "🟡 Yangi",
        "fill": "FEF3C7",
        "font": "92400E",
        "border": "F59E0B",
    },
    "accepted": {
        "order": 1,
        "label": "Suhbatga taklif",
        "excel_text": "🟢 Suhbatga taklif",
        "fill": "D1FAE5",
        "font": "065F46",
        "border": "10B981",
    },
    "rejected": {
        "order": 2,
        "label": "Rad etilgan",
        "excel_text": "🔴 Rad etilgan",
        "fill": "FEE2E2",
        "font": "991B1B",
        "border": "EF4444",
    },
}

# Boshidagi eski dekorativ emojilarni tozalash (matn va raqamlarni saqlab qolgan holda)
_LEADING_DECOR_RE = re.compile(
    r"^[\s\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\uFE0F\u200D✅❌⚠️⏳🚀💼🟢🟡🔴🔵📄📌📍🚗💻🖥🏡🏢🎓📚💰⏭🔄📊📋📈👥🗑➕🔙]+"
)


def strip_leading_decor(text: Optional[str]) -> str:
    if not text:
        return ""
    cleaned = _LEADING_DECOR_RE.sub("", str(text).strip()).strip()
    return cleaned


def normalize_direction(raw: Optional[str]) -> str:
    cleaned = strip_leading_decor(raw)
    low = cleaned.lower()
    if not low:
        return "Boshqa"
    if "arxitektor" in low or "architect" in low:
        return "Arxitektor"
    if "dizayner" in low or "designer" in low:
        return "Dizayner"
    if "it mutaxassis" in low or low == "it" or "dasturchi" in low:
        return "IT mutaxassis"
    if "menejer" in low or "manager" in low:
        return "Menejer"
    if "video" in low or "montaj" in low:
        return "Video montajchi"
    return cleaned


def normalize_legacy_text(raw: Optional[str], default: str = "Ko'rsatilmadi") -> str:
    cleaned = strip_leading_decor(raw)
    if not cleaned:
        return default
    # Eski yozuv variantlarini hozirgi yagona shaklga keltirish
    replacements = {
        "Avtomobil + Guvohnoma bor": "Avtomobil va guvohnoma bor",
        "ChatGPT va AI instrumentlari": "ChatGPT va AI vositalari",
    }
    return replacements.get(cleaned, cleaned)


def normalize_phone_e164(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    raw_str = str(raw).strip()
    if re.search(r"[a-zA-Zа-яА-ЯёЁўқғҳЎҚҒҲ]", raw_str):
        return None
    cleaned = re.sub(r"[\s\-\(\)]", "", raw_str)
    if re.match(r"^\+?[0-9]{9,15}$", cleaned):
        digits = cleaned.lstrip("+")
        if len(digits) == 9:
            return f"+998{digits}"
        if len(digits) == 12 and digits.startswith("998"):
            return f"+{digits}"
        if len(digits) == 10 and digits.startswith("8"):
            return f"+998{digits[1:]}"
        return f"+{digits}"
    return None


def format_phone_display(raw: Optional[str]) -> str:
    if not raw or not str(raw).strip():
        return "Kiritilmagan"
    raw_str = str(raw).strip()
    e164 = normalize_phone_e164(raw_str)
    if not e164:
        return f"Raqam yo'q ({raw_str})"
    digits = e164.lstrip("+")
    if len(digits) == 12 and digits.startswith("998"):
        return f"+998 {digits[3:5]} {digits[5:8]} {digits[8:10]} {digits[10:12]}"
    return e164


def parse_utc_timestamp(created_at: Optional[str]) -> Optional[datetime]:
    if not created_at:
        return None
    raw = str(created_at).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M"):
        try:
            dt = datetime.strptime(raw[:19], fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def format_tashkent_date(created_at: Optional[str], include_time: bool = True) -> str:
    dt = parse_utc_timestamp(created_at)
    if not dt:
        return str(created_at or "Noma'lum")
    local_dt = dt.astimezone(TASHKENT_TZ)
    return local_dt.strftime("%d.%m.%Y %H:%M" if include_time else "%d.%m.%Y")


def now_tashkent_str(include_time: bool = True) -> str:
    now_dt = datetime.now(TASHKENT_TZ)
    return now_dt.strftime("%d.%m.%Y %H:%M" if include_time else "%d.%m.%Y")


def _compress_portfolio_files(text: str) -> str:
    """Takrorlangan fayl nomlarini ixchamlashtirish (masalan: Rasm.jpg x18)."""
    match = re.search(r"(\d+\s+ta fayl\s*\()", text)
    if not match:
        return text

    start_inner = match.end()
    depth = 1
    end_inner = -1
    for i in range(start_inner, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                end_inner = i
                break
    if end_inner == -1:
        return text

    inner = text[start_inner:end_inner]
    parts = [p.strip() for p in inner.split(",") if p.strip()]
    if len(parts) <= 1:
        return text

    counts: Dict[str, int] = {}
    order: List[str] = []
    for p in parts:
        if p not in counts:
            counts[p] = 0
            order.append(p)
        counts[p] += 1

    if all(v == 1 for v in counts.values()):
        return text

    compact = ", ".join(f"{fn} ×{counts[fn]}" if counts[fn] > 1 else fn for fn in order)
    return text[:start_inner] + compact + text[end_inner:]


def clean_portfolio_display(raw_portfolio: Optional[str]) -> str:
    if not raw_portfolio:
        return "Kiritilmadi"
    cleaned = strip_leading_decor(raw_portfolio)
    # Eski Telegram (ID: BQAC...) yozuvlarini olib tashlash
    cleaned = re.sub(r"\s*\(ID:\s*[^)]+\)", "", cleaned).strip()
    if not cleaned or cleaned.lower() in ("yo'q", "kiritilmadi"):
        return "Kiritilmadi"
    return _compress_portfolio_files(cleaned)


def extract_first_url(text: str) -> Optional[str]:
    if not text:
        return None
    match = re.search(r"(https?://[^\s,;]+)", text)
    if match:
        return match.group(1)
    return None


def parse_programs_skill(raw_programs: Optional[str]) -> List[Tuple[str, int, str]]:
    if not raw_programs:
        return []
    result: List[Tuple[str, int, str]] = []
    for chunk in re.split(r"[,;\n]+", str(raw_programs)):
        item = re.sub(r"^[•\-\s]+", "", chunk.strip()).strip()
        if not item:
            continue
        if ":" in item:
            name, pct_raw = item.split(":", 1)
            name = normalize_legacy_text(name, name.strip())
            pct_str = pct_raw.strip()
            digits_match = re.search(r"(\d+)", pct_str)
            pct_int = max(0, min(100, int(digits_match.group(1)))) if digits_match else 0
            result.append((name, pct_int, f"{pct_int}%"))
        else:
            result.append((item, 0, "-"))
    return result


def normalize_applicant(app: Dict[str, Any]) -> Dict[str, Any]:
    """Bazadan kelgan (yangi va eski) nomzod ma'lumotlarini yagona toza formatga keltirish."""
    direction = normalize_direction(app.get("direction"))
    status_key = str(app.get("status") or "new").strip().lower()
    if status_key not in STATUS_META:
        status_key = "new"
    status_info = STATUS_META[status_key]

    programs_list = parse_programs_skill(app.get("programs_skill"))
    if programs_list:
        programs_display = "\n".join([f"• {name} — {pct_str}" for name, _, pct_str in programs_list])
    else:
        programs_display = "Ko'rsatilmadi"

    portfolio_clean = clean_portfolio_display(app.get("portfolio"))
    portfolio_url = extract_first_url(portfolio_clean)
    username_raw = (app.get("username") or "").strip().lstrip("@")

    dt = parse_utc_timestamp(app.get("created_at"))
    sort_ts = dt.timestamp() if dt else 0.0

    return {
        "id": app.get("id"),
        "user_id": app.get("user_id"),
        "username": username_raw,
        "username_display": f"@{username_raw}" if username_raw else "Mavjud emas",
        "full_name": (app.get("full_name") or "Ko'rsatilmadi").strip(),
        "phone_raw": normalize_phone_e164(app.get("phone")) or "",
        "phone_display": format_phone_display(app.get("phone")),
        "direction": direction,
        "programs_list": programs_list,
        "programs_display": programs_display,
        "age_range": normalize_legacy_text(app.get("age_range")),
        "region": normalize_legacy_text(app.get("region")),
        "housing": normalize_legacy_text(app.get("housing")),
        "education": normalize_legacy_text(app.get("education")),
        "experience": normalize_legacy_text(app.get("experience")),
        "russian_level": normalize_legacy_text(app.get("russian_level")),
        "english_level": normalize_legacy_text(app.get("english_level")),
        "device": normalize_legacy_text(app.get("device")),
        "driving": normalize_legacy_text(app.get("driving")),
        "trip_ready": normalize_legacy_text(app.get("trip_ready")),
        "overtime_ready": normalize_legacy_text(app.get("overtime_ready")),
        "expected_salary": normalize_legacy_text(app.get("expected_salary")),
        "portfolio_display": portfolio_clean,
        "portfolio_url": portfolio_url,
        "status": status_key,
        "status_label": status_info["label"],
        "status_excel_text": status_info["excel_text"],
        "status_order": status_info["order"],
        "created_at_raw": app.get("created_at") or "",
        "created_at_display": format_tashkent_date(app.get("created_at"), include_time=True),
        "created_date_only": format_tashkent_date(app.get("created_at"), include_time=False),
        "sort_ts": sort_ts,
    }


def group_and_sort_applicants(
    applicants: List[Dict[str, Any]],
    include_empty_directions: bool = True,
) -> Tuple[List[str], Dict[str, List[Dict[str, Any]]]]:
    """Nomzodlarni yo'nalishlar bo'yicha ajratib, eskisidan yangisiga qarab (1, 2, 3...) tartiblaydi."""
    normalized = [normalize_applicant(a) for a in applicants]

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    if include_empty_directions:
        for d in DIRECTION_ORDER:
            grouped[d] = []

    for item in normalized:
        d = item["direction"]
        grouped.setdefault(d, []).append(item)

    # Xronologik tartib: eskilari 1-2 bo'lib tepada, yangilari oxirgi raqamlarda
    for d in grouped:
        grouped[d].sort(key=lambda x: (x["sort_ts"], x["id"] or 0))

    ordered_dirs = [d for d in DIRECTION_ORDER if d in grouped]
    extra_dirs = sorted(d for d in grouped if d not in DIRECTION_ORDER)
    ordered_dirs.extend(extra_dirs)
    return ordered_dirs, grouped


def filter_applicants(
    applicants: List[Dict[str, Any]],
    direction: str = "ALL",
    status_filter: str = "all",
    days: int = 0,
) -> List[Dict[str, Any]]:
    """Yo'nalish, holat va oxirgi N kunlik muddat bo'yicha aniq saralash (eski -> yangi)."""
    cutoff_ts: Optional[float] = None
    if days and days > 0:
        cutoff_ts = (datetime.now(timezone.utc) - timedelta(days=days)).timestamp()

    matched: List[Dict[str, Any]] = []
    for raw in applicants:
        norm = normalize_applicant(raw)
        if direction and direction != "ALL" and norm["direction"] != direction:
            continue
        if status_filter == "new" and norm["status"] != "new":
            continue
        elif status_filter == "accepted" and norm["status"] != "accepted":
            continue
        elif status_filter == "rejected" and norm["status"] != "rejected":
            continue
        elif status_filter == "active" and norm["status"] == "rejected":
            continue
        if cutoff_ts is not None and norm["sort_ts"] < cutoff_ts:
            continue
        matched.append(raw)

    # Eskilari boshida (1, 2...), yangilari oxirida
    matched.sort(key=lambda r: (parse_utc_timestamp(r.get("created_at")).timestamp() if parse_utc_timestamp(r.get("created_at")) else 0.0, r.get("id") or 0))
    return matched


def build_filter_meta(direction: str = "ALL", status_filter: str = "all", days: int = 0) -> Dict[str, str]:
    """Tanlangan so'rov va muddat uchun tushunarli sarlavha hamda fayl nomi yasaydi."""
    dir_label = "Barcha yo'nalishlar" if direction == "ALL" else direction
    st_map = {
        "all": "Hammasi",
        "new": "Yangi",
        "accepted": "Suhbatga taklif",
        "rejected": "Rad etilgan",
        "active": "Rad etilmaganlar",
    }
    st_label = st_map.get(status_filter, "Hammasi")

    if days and days > 0:
        cutoff_local = (datetime.now(timezone.utc) - timedelta(days=days)).astimezone(TASHKENT_TZ)
        days_label = f"Oxirgi {days} kunlik ({cutoff_local.strftime('%d.%m.%Y %H:%M')} dan)"
        days_slug = f"{days}kun"
    else:
        days_label = "Barcha vaqt (hamma yozuvlar)"
        days_slug = "Barchasi"

    dir_slug = "Barchasi" if direction == "ALL" else re.sub(r"[^A-Za-z0-9]+", "_", direction).strip("_")
    st_slug = "" if status_filter == "all" else f"_{st_map.get(status_filter, status_filter).split()[0]}"
    file_stem = f"Nomzodlar_{dir_slug}_{days_slug}{st_slug}_LUMARC"
    subtitle = f"Yo'nalish: {dir_label}  |  Holat: {st_label}  |  Muddat: {days_label}"
    return {
        "dir_label": dir_label,
        "status_label": st_label,
        "days_label": days_label,
        "subtitle": subtitle,
        "file_stem": file_stem,
    }


_CYR_TO_LAT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh",
    "ъ": "", "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h",
}


def _canonical_name_tokens(text: str) -> List[str]:
    if not text:
        return []
    s = str(text).lower().replace("дж", "j").replace("ж", "j")
    out = []
    for ch in s:
        if ch in _CYR_TO_LAT:
            out.append(_CYR_TO_LAT[ch])
        else:
            out.append(ch)
    s = unicodedata.normalize("NFKD", "".join(out))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    # O'zbekcha tutuq belgilarini (', ‘, ’, ʻ, ʼ, `) olib tashlash
    s = re.sub(r"['\u2018\u2019\u02bb\u02bc\u02b9ʻ’ʼ`´\-_.]+", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s.split()


def is_excluded_owner_name(full_name: str) -> bool:
    """Faqat Anvar/Anvarbek + Juraqulov/Joraqulov ism-familiyasini (barcha imloda) aniqlaydi.
    Boshqa familiyali Anvarlar (masalan, Anvar Karimov) qabul qilinadi."""
    tokens = _canonical_name_tokens(full_name)
    if len(tokens) < 2:
        return False
    has_anvar = any(t in {"anvar", "anvarbek", "anvarjon"} for t in tokens)
    has_joraqulov = any(re.fullmatch(r"(?:d|zh)?j[ou]r[ao][qk][ui]lov[a]?", t) for t in tokens)
    return has_anvar and has_joraqulov
