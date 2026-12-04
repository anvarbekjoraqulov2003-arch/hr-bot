from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from data.constants import (
    DIRECTIONS, PERCENTAGES, AGE_RANGES, REGIONS,
    HOUSING_TYPES, EDUCATION_LEVELS, EXPERIENCE_LEVELS,
    LANGUAGE_LEVELS, DEVICE_OPTIONS, DRIVING_OPTIONS,
    TRIP_OPTIONS, OVERTIME_OPTIONS, SALARY_OPTIONS
)

def get_directions_keyboard() -> InlineKeyboardMarkup:
    """Yo'nalishlar (Vakansiyalar) ro'yxati"""
    buttons = []
    for key, name in DIRECTIONS.items():
        buttons.append([InlineKeyboardButton(text=name, callback_data=f"dir:{key}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_program_percentage_keyboard(program_index: int) -> InlineKeyboardMarkup:
    """Dasturlarni bilish foizlari (0%, 25%, 50%, 75%, 100%)"""
    row = []
    for pct in PERCENTAGES:
        row.append(InlineKeyboardButton(text=pct, callback_data=f"prog_pct:{program_index}:{pct}"))
    return InlineKeyboardMarkup(inline_keyboard=[row])

def get_age_keyboard() -> InlineKeyboardMarkup:
    """Yosh toifalari tugmalari"""
    buttons = []
    row = []
    for idx, age in enumerate(AGE_RANGES):
        row.append(InlineKeyboardButton(text=age, callback_data=f"age:{idx}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_regions_keyboard() -> InlineKeyboardMarkup:
    """Viloyatlar va Toshkent shahri (2 tadan qatorda)"""
    buttons = []
    row = []
    for idx, region in enumerate(REGIONS):
        # Qisqaroq nom berish tugmaga sig'ishi uchun
        short_name = region.replace(" viloyati", " vil.").replace(" Resp.", "")
        row.append(InlineKeyboardButton(text=short_name, callback_data=f"reg:{idx}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_housing_keyboard() -> InlineKeyboardMarkup:
    """Yashash sharoiti (Hovli / Dom)"""
    buttons = [
        [InlineKeyboardButton(text=h, callback_data=f"house:{idx}") for idx, h in enumerate(HOUSING_TYPES)]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_education_keyboard() -> InlineKeyboardMarkup:
    """Ma'lumoti darajalari"""
    buttons = []
    for idx, edu in enumerate(EDUCATION_LEVELS):
        buttons.append([InlineKeyboardButton(text=edu, callback_data=f"edu:{idx}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_experience_keyboard() -> InlineKeyboardMarkup:
    """Ish tajribasi"""
    buttons = []
    for idx, exp in enumerate(EXPERIENCE_LEVELS):
        buttons.append([InlineKeyboardButton(text=exp, callback_data=f"exp:{idx}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_language_keyboard(lang_code: str) -> InlineKeyboardMarkup:
    """Til bilish darajalari: ru yoki en"""
    buttons = []
    row = []
    for idx, level in enumerate(LANGUAGE_LEVELS):
        row.append(InlineKeyboardButton(text=level, callback_data=f"lang:{lang_code}:{idx}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_device_keyboard() -> InlineKeyboardMarkup:
    """Kompyuter mavjudligi"""
    buttons = []
    for idx, dev in enumerate(DEVICE_OPTIONS):
        buttons.append([InlineKeyboardButton(text=dev, callback_data=f"dev:{idx}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_driving_keyboard() -> InlineKeyboardMarkup:
    """Haydovchilik / Mashina"""
    buttons = []
    for idx, drv in enumerate(DRIVING_OPTIONS):
        buttons.append([InlineKeyboardButton(text=drv, callback_data=f"drv:{idx}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_trip_keyboard() -> InlineKeyboardMarkup:
    """Komandirovka"""
    buttons = [
        [InlineKeyboardButton(text=trip, callback_data=f"trip:{idx}") for idx, trip in enumerate(TRIP_OPTIONS)]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_overtime_keyboard() -> InlineKeyboardMarkup:
    """Qo'shimcha vaqt ishlash"""
    buttons = []
    for idx, ot in enumerate(OVERTIME_OPTIONS):
        buttons.append([InlineKeyboardButton(text=ot, callback_data=f"overtime:{idx}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_salary_keyboard() -> InlineKeyboardMarkup:
    """Kutilayotgan maosh"""
    buttons = []
    row = []
    for idx, sal in enumerate(SALARY_OPTIONS):
        row.append(InlineKeyboardButton(text=sal, callback_data=f"sal:{idx}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_skip_keyboard() -> InlineKeyboardMarkup:
    """O'tkazib yuborish tugmasi"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏭ O'tkazib yuborish", callback_data="port:skip")]
    ])

def get_portfolio_keyboard(count: int = 0) -> InlineKeyboardMarkup:
    """Portfolio yuklash bosqichi uchun tugmalar"""
    buttons = []
    if count > 0:
        buttons.append([InlineKeyboardButton(text=f"✅ Tayyor, davom etish ({count} ta)", callback_data="port:done")])
    else:
        buttons.append([InlineKeyboardButton(text="⏭ O'tkazib yuborish", callback_data="port:skip")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_confirm_keyboard() -> InlineKeyboardMarkup:
    """Tasdiqlash yoki qayta boshlash"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Tasdiqlash va Yuborish", callback_data="confirm:yes")],
        [InlineKeyboardButton(text="🔄 Qayta to'ldirish", callback_data="confirm:restart")]
    ])

def get_admin_keyboard() -> InlineKeyboardMarkup:
    """Admin panel tugmalari"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 So'rov va Muddat bo'yicha olish", callback_data="flt:menu")],
        [InlineKeyboardButton(text="🏆 TOP Analiz va Tavsiya (5 tadan)", callback_data="anl:menu")],
        [
            InlineKeyboardButton(text="📊 Excel (Hammasi)", callback_data="admin:excel"),
            InlineKeyboardButton(text="📄 PDF (Hammasi)", callback_data="admin:pdf"),
        ],
        [InlineKeyboardButton(text="📦 Excel + PDF (Hammasi)", callback_data="admin:export_both")],
        [InlineKeyboardButton(text="📋 So'nggi arizalarni ko'rish", callback_data="admin:recent")],
        [InlineKeyboardButton(text="📈 Statistika", callback_data="admin:stats")],
        [InlineKeyboardButton(text="👥 Adminlar boshqaruvi", callback_data="admin:manage_admins")]
    ])


ANALYZE_DIR_CODES = {
    "all": "ALL",
    "arch": "Arxitektor",
    "des": "Dizayner",
    "it": "IT mutaxassis",
    "mgr": "Menejer",
    "vid": "Video montajchi",
}


def get_query_filter_keyboard(code: str, st: str, days: int) -> InlineKeyboardMarkup:
    """So'rov (yo'nalish + holat) va oxirgi N kunlik muddat tanlash tugmalari."""
    preset_days = {1, 3, 7, 15, 30, 0}

    def _d_btn(label: str, val: int) -> InlineKeyboardButton:
        active = days == val
        return InlineKeyboardButton(
            text=f"✅ {label}" if active else label,
            callback_data="noop" if active else f"flt:v:{code}:{st}:{val}",
        )

    custom_label = f"✅ {days} kun (Boshqa)" if days not in preset_days else "✍️ Boshqa kun"

    def _dir_btn(label: str, c: str) -> InlineKeyboardButton:
        active = code == c
        return InlineKeyboardButton(
            text=f"✅ {label}" if active else label,
            callback_data="noop" if active else f"flt:v:{c}:{st}:{days}",
        )

    def _st_btn(label: str, s: str) -> InlineKeyboardButton:
        active = st == s
        return InlineKeyboardButton(
            text=f"✅ {label}" if active else label,
            callback_data="noop" if active else f"flt:v:{code}:{s}:{days}",
        )

    return InlineKeyboardMarkup(inline_keyboard=[
        # 1. Oxirgi necha kunlik
        [_d_btn("1 kun", 1), _d_btn("3 kun", 3), _d_btn("7 kun", 7), _d_btn("15 kun", 15)],
        [
            _d_btn("30 kun", 30),
            _d_btn("Barchasi", 0),
            InlineKeyboardButton(text=custom_label, callback_data=f"flt:cd:{code}:{st}:{days}"),
        ],
        # 2. Yo'nalish bo'yicha so'rov
        [_dir_btn("🌟 Barcha yo'nalishlar", "all")],
        [_dir_btn("🏛 Arxitektor", "arch"), _dir_btn("🎨 Dizayner", "des")],
        [_dir_btn("💻 IT mutaxassis", "it"), _dir_btn("💼 Menejer", "mgr")],
        [_dir_btn("🎬 Video montajchi", "vid")],
        # 3. Holat bo'yicha so'rov
        [
            _st_btn("Hammasi", "all"),
            _st_btn("🟡 Yangi", "new"),
            _st_btn("🟢 Suhbat", "accepted"),
            _st_btn("🔴 Rad", "rejected"),
        ],
        # 4. Amallar (yuklab olish yoki analiz)
        [
            InlineKeyboardButton(text="📊 Excel yuklash", callback_data=f"flt:exp:xlsx:{code}:{st}:{days}"),
            InlineKeyboardButton(text="📄 PDF yuklash", callback_data=f"flt:exp:pdf:{code}:{st}:{days}"),
        ],
        [InlineKeyboardButton(text="📦 Excel + PDF (Ikkalasi)", callback_data=f"flt:exp:both:{code}:{st}:{days}")],
        [InlineKeyboardButton(text="🏆 Shu so'rovni 5 tadan Analiz", callback_data=f"anl:p:{code}:{st}:0:{days}")],
        [InlineKeyboardButton(text="🏠 Admin menyu", callback_data="admin:back")],
    ])


def get_cancel_custom_days_keyboard(code: str, st: str, days: int) -> InlineKeyboardMarkup:
    """Kun sonini kiritishni bekor qilish tugmasi."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Bekor qilish", callback_data=f"flt:v:{code}:{st}:{days}")]
    ])


def get_analyze_directions_keyboard(dir_counts: dict, total: int, new_total: int) -> InlineKeyboardMarkup:
    """5 talik analiz va tavsiya uchun yo'nalish tanlash tugmalari"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 So'rov va Muddat bo'yicha tanlash", callback_data="flt:menu")],
        [InlineKeyboardButton(text=f"🌟 Barcha yo'nalishlar ({total} ta)", callback_data="anl:p:all:all:0:0")],
        [InlineKeyboardButton(text=f"🟡 Faqat yangi arizalar ({new_total} ta)", callback_data="anl:p:all:new:0:0")],
        [
            InlineKeyboardButton(text=f"🏛 Arxitektor ({dir_counts.get('Arxitektor', 0)})", callback_data="anl:p:arch:all:0:0"),
            InlineKeyboardButton(text=f"🎨 Dizayner ({dir_counts.get('Dizayner', 0)})", callback_data="anl:p:des:all:0:0"),
        ],
        [
            InlineKeyboardButton(text=f"💻 IT ({dir_counts.get('IT mutaxassis', 0)})", callback_data="anl:p:it:all:0:0"),
            InlineKeyboardButton(text=f"💼 Menejer ({dir_counts.get('Menejer', 0)})", callback_data="anl:p:mgr:all:0:0"),
        ],
        [
            InlineKeyboardButton(text=f"🎬 Video montajchi ({dir_counts.get('Video montajchi', 0)})", callback_data="anl:p:vid:all:0:0"),
        ],
        [InlineKeyboardButton(text="🔙 Asosiy menyu", callback_data="admin:back")],
    ])


def get_analyze_batch_keyboard(
    batch_items: list,
    code: str,
    flt: str,
    page: int,
    total_pages: int,
    days: int = 0,
) -> InlineKeyboardMarkup:
    """5 tadan ajratilgan analiz sahifasi uchun navigatsiya, muddat va tezkor ochish tugmalari"""
    rows = []

    # 1. Filtr almashtirish
    rows.append([
        InlineKeyboardButton(
            text="✅ Faqat yangilar" if flt == "new" else "🟡 Faqat yangilar",
            callback_data="noop" if flt == "new" else f"anl:p:{code}:new:0:{days}",
        ),
        InlineKeyboardButton(
            text="✅ Hammasi" if flt == "all" else "📋 Hammasi",
            callback_data="noop" if flt == "all" else f"anl:p:{code}:all:0:{days}",
        ),
    ])

    # 1b. Muddatni tez almashtirish
    rows.append([
        InlineKeyboardButton(
            text="✅ 7 kun" if days == 7 else "7 kun",
            callback_data="noop" if days == 7 else f"anl:p:{code}:{flt}:0:7",
        ),
        InlineKeyboardButton(
            text="✅ 30 kun" if days == 30 else "30 kun",
            callback_data="noop" if days == 30 else f"anl:p:{code}:{flt}:0:30",
        ),
        InlineKeyboardButton(
            text="✅ Barchasi" if days == 0 else "Barchasi",
            callback_data="noop" if days == 0 else f"anl:p:{code}:{flt}:0:0",
        ),
        InlineKeyboardButton(
            text="🔍 Filtr",
            callback_data=f"flt:v:{code}:{flt}:{days}",
        ),
    ])

    # 2. Ushbu 5 ta nomzodning batafsil kartochkasini ochish
    if batch_items:
        id_row = [
            InlineKeyboardButton(
                text=f"#{item['id']}",
                callback_data=f"anl:d:{item['id']}:{code}:{flt}:{page}:{days}",
            )
            for item in batch_items
        ]
        rows.append(id_row)

    # 3. 5 tadan varoqlash
    if total_pages > 1:
        nav_row = []
        if page > 0:
            nav_row.append(InlineKeyboardButton(text="⬅️ Oldingi 5 ta", callback_data=f"anl:p:{code}:{flt}:{page - 1}:{days}"))
        nav_row.append(InlineKeyboardButton(text=f"📄 {page + 1}/{total_pages}", callback_data="noop"))
        if page < total_pages - 1:
            nav_row.append(InlineKeyboardButton(text="Keyingi 5 ta ➡️", callback_data=f"anl:p:{code}:{flt}:{page + 1}:{days}"))
        rows.append(nav_row)

    # 4. Qaytish
    rows.append([
        InlineKeyboardButton(text="🔙 Yo'nalishlar", callback_data="anl:menu"),
        InlineKeyboardButton(text="🏠 Admin menyu", callback_data="admin:back"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_analyze_detail_keyboard(
    applicant_id: int,
    status: str,
    code: str,
    flt: str,
    page: int,
    days: int = 0,
) -> InlineKeyboardMarkup:
    """Analizdan ochilgan nomzod kartochkasi tugmalari"""
    buttons = []
    if status == "new":
        buttons.append([
            InlineKeyboardButton(text="✅ Suhbatga chaqirish", callback_data=f"hr_decision:accept:{applicant_id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"hr_decision:reject:{applicant_id}"),
        ])
    buttons.append([InlineKeyboardButton(text="📄 PDF Rezyume yuklash", callback_data=f"admin:app_pdf:{applicant_id}")])
    buttons.append([InlineKeyboardButton(text="🔙 5 talik analizga qaytish", callback_data=f"anl:p:{code}:{flt}:{page}:{days}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_admins_manage_keyboard(admins: list, current_user_id: int) -> InlineKeyboardMarkup:
    """Adminlar ro'yxati va boshqaruv tugmalari"""
    buttons = []
    for adm in admins:
        uid = adm["user_id"]
        name = adm.get("full_name") or adm.get("username") or f"ID: {uid}"
        if uid != current_user_id:
            buttons.append([InlineKeyboardButton(text=f"🗑 O'chirish: {name}", callback_data=f"admin:del_admin:{uid}")])
        else:
            buttons.append([InlineKeyboardButton(text=f"👤 {name} (Siz)", callback_data="noop")])
            
    buttons.append([InlineKeyboardButton(text="➕ Yangi admin qo'shish", callback_data="admin:add_admin")])
    buttons.append([InlineKeyboardButton(text="🔙 Asosiy menyu", callback_data="admin:back")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_cancel_admin_keyboard() -> InlineKeyboardMarkup:
    """Bekor qilish tugmasi"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Bekor qilish", callback_data="admin:manage_admins")]
    ])

def get_hr_decision_keyboard(applicant_id: int, include_decision: bool = True) -> InlineKeyboardMarkup:
    """HR qaror va yakka PDF rezyume tugmalari"""
    buttons = []
    if include_decision:
        buttons.append([
            InlineKeyboardButton(text="✅ Suhbatga chaqirish", callback_data=f"hr_decision:accept:{applicant_id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"hr_decision:reject:{applicant_id}")
        ])
    buttons.append([
        InlineKeyboardButton(text="📄 PDF Rezyume yuklash", callback_data=f"admin:app_pdf:{applicant_id}")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

