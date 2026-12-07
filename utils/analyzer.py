import html
from typing import Any, Dict, List, Optional, Tuple

from utils.normalizer import DIRECTION_ORDER, filter_applicants, normalize_applicant

# Yo'nalish bo'yicha asosiy (ustuvor) dasturlar kalit so'zlari
_CORE_TOOL_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "Arxitektor": ("auto cad", "autocad", "revit", "3d max"),
    "Dizayner": ("photoshop", "illustrator", "corel", "figma", "3d"),
    "IT mutaxassis": ("dasturlash", "ma'lumotlar bazasi", "sql", "operatsion", "tarmoq"),
    "Menejer": ("excel", "crm", "word", "powerpoint"),
    "Video montajchi": ("premiere", "after effects", "davinci"),
}

_EXP_SCORES = (
    ("5 yildan ortiq", 20.0),
    ("3 - 5 yil", 16.0),
    ("1 - 3 yil", 12.0),
    ("1 yilgacha", 7.0),
    ("tajribasiz", 3.0),
)

_EDU_SCORES = (
    ("oliy", 5.0),
    ("talaba", 3.5),
    ("o'rta maxsus", 3.0),
    ("o'rta", 1.5),
)

_LANG_SCORES = (
    ("erkin", 5.0),
    ("a'lo", 5.0),
    ("yaxshi", 3.5),
    ("boshlang", 1.5),
    ("bilmayman", 0.0),
)

_SALARY_MID_MLN = (
    ("3 - 5", 4.0),
    ("5 - 8", 6.5),
    ("8 - 12", 10.0),
    ("12 - 20", 16.0),
    ("20+", 22.0),
)


def _match_score(text: str, mapping: Tuple[Tuple[str, float], ...], default: float = 0.0) -> float:
    low = (text or "").lower()
    for key, val in mapping:
        if key in low:
            return val
    return default


def score_applicant(raw_or_norm: Dict[str, Any]) -> Dict[str, Any]:
    """Nomzodni 100 ballik tizimda baholab, kuchli/zaif tomonlari va bot tavsiyasini chiqaradi."""
    # FSM state dict ham "programs_list" (nomlar ro'yxati) saqlashi mumkin, shuning uchun
    # haqiqiy normalize_applicant natijasini ishonchli maydonlar orqali tekshiramiz.
    is_normalized = (
        "phone_display" in raw_or_norm
        and "sort_ts" in raw_or_norm
        and all(isinstance(x, (tuple, list)) and len(x) == 3 for x in raw_or_norm.get("programs_list") or [])
    )
    item = dict(raw_or_norm) if is_normalized else normalize_applicant(raw_or_norm)
    direction = item["direction"]
    core_kws = _CORE_TOOL_KEYWORDS.get(direction, ())

    # 1. Dasturlar va texnik ko'nikmalar (max 40 ball)
    skills = item["programs_list"]
    weighted_sum = 0.0
    total_w = 0.0
    strong_tools: List[str] = []
    expert_tools: List[str] = []
    max_pct = 0

    for name, pct_int, _ in skills:
        low_n = name.lower()
        w = 1.5 if any(k in low_n for k in core_kws) else 1.0
        weighted_sum += pct_int * w
        total_w += w
        if pct_int > max_pct:
            max_pct = pct_int
        if pct_int == 100:
            expert_tools.append(name.split("(")[0].strip())
        elif pct_int >= 75:
            strong_tools.append(name.split("(")[0].strip())

    avg_skill_pct = (weighted_sum / total_w) if total_w > 0 else 0.0
    skill_pts = (avg_skill_pct / 100.0) * 40.0

    # 2. Ish tajribasi (max 20) + Ma'lumot (max 5) = 25 ball
    exp_pts = _match_score(item["experience"], _EXP_SCORES, 3.0)
    edu_pts = _match_score(item["education"], _EDU_SCORES, 1.5)

    # 3. Portfolio va rezyume (max 12 ball)
    port_text = item["portfolio_display"]
    has_port = port_text != "Kiritilmadi"
    has_url = bool(item["portfolio_url"])
    has_file = ("ta fayl" in port_text.lower()) or ("hujjat" in port_text.lower()) or ("rasm" in port_text.lower())
    if has_url and has_file:
        port_pts = 12.0
    elif has_port:
        port_pts = 9.0
    else:
        port_pts = 0.0

    # 4. Tillar: Rus + Ingliz (max 10 ball)
    ru_pts = _match_score(item["russian_level"], _LANG_SCORES, 0.0)
    en_pts = _match_score(item["english_level"], _LANG_SCORES, 0.0)
    lang_pts = ru_pts + en_pts

    # 5. Texnika va moslashuvchanlik (max 13 ball)
    dev_low = item["device"].lower()
    has_pc = ("noutbuk" in dev_low) or ("kompyuter" in dev_low and "yo'q" not in dev_low)
    pc_pts = 5.0 if has_pc else 0.0

    ot_low = item["overtime_ready"].lower()
    if "ha" in ot_low or "zarurat" in ot_low:
        ot_pts = 3.0
    elif "favqulodda" in ot_low:
        ot_pts = 1.5
    else:
        ot_pts = 0.5

    trip_low = item["trip_ready"].lower()
    trip_pts = 3.0 if "ha" in trip_low else 0.0

    drv_low = item["driving"].lower()
    if "avtomobil" in drv_low:
        drv_pts = 2.0
    elif "guvohnomam bor" in drv_low:
        drv_pts = 1.0
    else:
        drv_pts = 0.0

    raw_score = skill_pts + exp_pts + edu_pts + port_pts + lang_pts + pc_pts + ot_pts + trip_pts + drv_pts

    # Red-flag tekshiruvlari
    is_bad_phone = item["phone_display"].startswith("Raqam yo'q") or item["phone_display"] == "Kiritilmagan"
    if is_bad_phone:
        raw_score -= 15.0

    score = max(0, min(100, int(round(raw_score))))

    # Kuchli va zaif tomonlarni shakllantirish
    pros: List[str] = []
    cons: List[str] = []

    if expert_tools:
        pros.append(f"100%: {', '.join(expert_tools[:3])}")
    elif strong_tools:
        pros.append(f"75%+: {', '.join(strong_tools[:3])}")
    if exp_pts >= 16:
        pros.append(f"Katta tajriba ({item['experience']})")
    elif exp_pts >= 12:
        pros.append(f"Tajriba: {item['experience']}")
    if has_port:
        pros.append("Portfolio yuklangan")
    if ru_pts >= 3.5 or en_pts >= 3.5:
        langs_good = []
        if ru_pts >= 3.5:
            langs_good.append(f"Rus ({item['russian_level']})")
        if en_pts >= 3.5:
            langs_good.append(f"Ingliz ({item['english_level']})")
        pros.append("Til: " + ", ".join(langs_good))
    if has_pc:
        pros.append("O'z kompyuteri bor")

    if is_bad_phone:
        cons.append("Telefon raqam kiritilmagan")
    if max_pct == 0:
        cons.append("Dasturlar bilimi 0%")
    elif avg_skill_pct < 35:
        cons.append(f"Dasturlar o'rtacha {int(round(avg_skill_pct))}%")
    if not has_port:
        cons.append("Portfolio yuklanmagan")
    if not has_pc:
        cons.append("Shaxsiy kompyuteri yo'q")
    if exp_pts <= 3:
        cons.append("Tajribasi yo'q")
    if trip_pts == 0:
        cons.append("Safarga chiqa olmaydi")

    if score >= 80:
        tier_emoji = "🏆"
        tier_label = "Eng kuchli (TOP tavsiya)"
        verdict = "Darhol suhbatga chaqirish tavsiya etiladi."
    elif score >= 65:
        tier_emoji = "⭐"
        tier_label = "Yaxshi nomzod"
        verdict = "Suhbatga chaqirishga munosib kuchli nomzod."
    elif score >= 50:
        tier_emoji = "👍"
        tier_label = "O'rtacha nomzod"
        verdict = "Asosiy nomzodlardan keyin qo'shimcha ko'rib chiqish mumkin."
    else:
        tier_emoji = "⚠️"
        tier_label = "Kuchsiz nomzod"
        verdict = "Hozirgi talablar bo'yicha ustuvor tavsiya etilmaydi."

    salary_mid = _match_score(item["expected_salary"], _SALARY_MID_MLN, 0.0)
    value_ratio = (score / salary_mid) if salary_mid > 0 else (score / 10.0)

    enriched = dict(item)
    enriched["analysis"] = {
        "score": score,
        "avg_skill_pct": int(round(avg_skill_pct)),
        "exp_pts": exp_pts,
        "has_portfolio": has_port,
        "has_pc": has_pc,
        "is_bad_phone": is_bad_phone,
        "tier_emoji": tier_emoji,
        "tier_label": tier_label,
        "verdict": verdict,
        "pros": pros[:4] if pros else ["Boshlang'ich ko'rsatkichlar"],
        "cons": cons[:3],
        "salary_mid": salary_mid,
        "value_ratio": round(value_ratio, 2),
    }
    return enriched


def rank_applicants(
    applicants: List[Dict[str, Any]],
    direction: Optional[str] = None,
    status_filter: str = "all",
    days: int = 0,
) -> List[Dict[str, Any]]:
    """Nomzodlarni yo'nalish/holat/muddat bo'yicha saralab, reyting bo'yicha tartiblaydi."""
    filtered_raw = filter_applicants(
        applicants,
        direction=direction or "ALL",
        status_filter=status_filter,
        days=days,
    )
    scored = [score_applicant(raw) for raw in filtered_raw]

    scored.sort(
        key=lambda x: (
            -x["analysis"]["score"],
            0 if x["analysis"]["has_portfolio"] else 1,
            -x["analysis"]["avg_skill_pct"],
            -x["analysis"]["exp_pts"],
            -x["sort_ts"],
            -(x["id"] or 0),
        )
    )
    return scored


def analyze_batch_of_5(
    ranked_items: List[Dict[str, Any]],
    page: int = 0,
    page_size: int = 5,
) -> Dict[str, Any]:
    """Tartiblangan nomzodlardan 5 tadan kesim olib, qiyosiy tahlil va tavsiya qaytaradi."""
    total = len(ranked_items)
    total_pages = max(1, (total + page_size - 1) // page_size)
    safe_page = max(0, min(page, total_pages - 1))
    start = safe_page * page_size
    end = min(total, start + page_size)
    batch = ranked_items[start:end]

    if not batch:
        return {
            "batch": [],
            "page": 0,
            "total_pages": 1,
            "total": 0,
            "start_rank": 0,
            "end_rank": 0,
            "recommendation_text": "Tanlangan filtr bo'yicha nomzodlar topilmadi.",
        }

    best = batch[0]
    best_a = best["analysis"]

    # Narx/sifat (Value) bo'yicha eng foydali nomzodni aniqlash (kamida 65 ball va maosh ko'rsatilgan)
    best_value = None
    value_candidates = [x for x in batch if x["analysis"]["score"] >= 65 and x["analysis"]["salary_mid"] > 0]
    if value_candidates:
        best_value = max(value_candidates, key=lambda x: x["analysis"]["value_ratio"])

    avg_score = round(sum(x["analysis"]["score"] for x in batch) / len(batch))
    top_names = [f"#{x['id']} {x['full_name']}" for x in batch if x["analysis"]["score"] >= 75]

    reasons = ", ".join(best_a["pros"][:3])
    rec_lines = [
        f"🥇 <b>Eng zo'ri: #{best['id']} {html.escape(best['full_name'])}</b> — <b>{best_a['score']}/100</b>",
        f"   <i>Sababi:</i> {html.escape(reasons)}.",
    ]
    if best_value and best_value["id"] != best["id"]:
        rec_lines.append(
            f"💎 <b>Narx/Sifat bo'yicha maqbul:</b> #{best_value['id']} {html.escape(best_value['full_name'])} "
            f"({best_value['analysis']['score']}/100, {html.escape(best_value['expected_salary'])})"
        )
    if len(top_names) >= 2:
        rec_lines.append(
            f"💡 <b>Bot tavsiyasi:</b> Ushbu 5 talikda o'rtacha ball <b>{avg_score}/100</b>. "
            f"Birinchi navbatda <b>{html.escape(', '.join(top_names[:3]))}</b> ni suhbatga chaqirish tavsiya etiladi."
        )
    elif best_a["score"] >= 65:
        rec_lines.append(
            f"💡 <b>Bot tavsiyasi:</b> Ushbu 5 talikda o'rtacha ball <b>{avg_score}/100</b>. "
            f"Eng munosib nomzod — <b>#{best['id']} {html.escape(best['full_name'])}</b>, suhbatga chaqirish maqsadga muvofiq."
        )
    else:
        rec_lines.append(
            f"💡 <b>Bot tavsiyasi:</b> Ushbu 5 talikning o'rtacha bali past (<b>{avg_score}/100</b>). "
            "Kuchliroq nomzodlar uchun oldingi/keyingi guruhlarni ko'rish tavsiya etiladi."
        )

    return {
        "batch": batch,
        "page": safe_page,
        "total_pages": total_pages,
        "total": total,
        "start_rank": start + 1,
        "end_rank": end,
        "recommendation_text": "\n".join(rec_lines),
    }


def format_batch_analysis_message(
    batch_info: Dict[str, Any],
    direction_title: str,
    status_filter: str,
    days: int = 0,
) -> str:
    """5 talik analiz va tavsiyalarni Telegram HTML xabariga chiroyli joylaydi."""
    filter_labels = {
        "all": "Barcha nomzodlar",
        "new": "Faqat ko'rilmagan (Yangi)",
        "accepted": "Suhbatga taklif qilinganlar",
        "rejected": "Rad etilganlar",
        "active": "Rad etilmaganlar",
    }
    flt_text = filter_labels.get(status_filter, "Barchasi")
    days_text = f"Oxirgi {days} kun" if days and days > 0 else "Barcha vaqt"

    if not batch_info["batch"]:
        return (
            f"🏆 <b>{html.escape(direction_title.upper())} — TOP ANALIZ</b>\n"
            f"📌 Filtr: <i>{html.escape(flt_text)}</i>  •  📅 <i>{html.escape(days_text)}</i>\n\n"
            "Bu so'rov va muddat bo'yicha nomzodlar topilmadi."
        )

    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
    status_short = {"new": "🟡 Yangi", "accepted": "🟢 Suhbatga", "rejected": "🔴 Rad"}

    header = (
        f"🏆 <b>{html.escape(direction_title.upper())} — TOP ANALIZ "
        f"({batch_info['start_rank']}–{batch_info['end_rank']} / {batch_info['total']} ta)</b>\n"
        f"📌 Filtr: <i>{html.escape(flt_text)}</i>  •  📅 <i>{html.escape(days_text)}</i>  •  "
        f"Sahifa: <b>{batch_info['page'] + 1}/{batch_info['total_pages']}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🤖 <b>BOT XULOSASI VA TAVSIYASI:</b>\n"
        f"{batch_info['recommendation_text']}\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )

    cards: List[str] = []
    for idx, item in enumerate(batch_info["batch"]):
        rank_num = batch_info["start_rank"] + idx
        medal = medals[idx] if idx < len(medals) else f"{rank_num}."
        a = item["analysis"]
        st_lbl = status_short.get(item["status"], "🟡 Yangi")
        pros_str = html.escape(" • ".join(a["pros"][:2]))
        cons_str = html.escape(" • ".join(a["cons"][:2])) if a["cons"] else "Kamchilik aniqlanmadi"

        card = (
            f"\n{medal} <b>{rank_num}. {html.escape(item['full_name'])}</b> "
            f"(<code>#{item['id']}</code>) — <b>{a['score']}/100</b> {a['tier_emoji']}\n"
            f"   📅 {html.escape(item['created_at_display'])}  |  {st_lbl}  |  💼 {html.escape(item['experience'])}\n"
            f"   💰 {html.escape(item['expected_salary'])}  |  🎯 {html.escape(item['direction'])}\n"
            f"   ✅ <i>{pros_str}</i>\n"
            f"   ⚠️ <i>{cons_str}</i>"
        )
        cards.append(card)

    footer = "\n\n👇 <i>Batafsil ko'rish yoki qaror qabul qilish uchun pastdagi ID raqamini bosing:</i>"
    return header + "\n".join(cards) + footer


def get_direction_counts(applicants: List[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {d: 0 for d in DIRECTION_ORDER}
    for raw in applicants:
        d = normalize_applicant(raw)["direction"]
        counts[d] = counts.get(d, 0) + 1
    return counts
