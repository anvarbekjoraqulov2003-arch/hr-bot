import html
import os
import re
import tempfile
import uuid
from aiogram import Router, types, F, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import FSInputFile
from config import ADMIN_IDS
from database import (
    get_all_applicants, get_stats, get_applicant_by_id, update_applicant_status,
    add_admin_db, remove_admin_db, get_all_admins_db, is_admin_db
)
from utils.excel_exporter import export_applicants_to_excel
from utils.pdf_exporter import export_applicants_to_pdf, export_single_applicant_pdf
from utils.normalizer import DIRECTION_ORDER
from utils.analyzer import (
    analyze_batch_of_5,
    format_batch_analysis_message,
    get_direction_counts,
    rank_applicants,
    score_applicant,
)
from keyboards.inline import (
    ANALYZE_DIR_CODES,
    get_admin_keyboard, get_hr_decision_keyboard,
    get_admins_manage_keyboard, get_cancel_admin_keyboard,
    get_analyze_directions_keyboard, get_analyze_batch_keyboard,
    get_analyze_detail_keyboard,
)
from states.applicant import AdminState
from handlers.anketa import format_progress_bar

def format_applicant_card(app: dict) -> str:
    """Ma'lumotlar bazasidagi nomzodni Telegramda minimalist va toza kartochka qilib ko'rsatish"""
    item = score_applicant(app)
    a = item["analysis"]
    programs_lines = []
    if item["programs_list"]:
        for prog_name, _, pct_str in item["programs_list"]:
            bar = format_progress_bar(pct_str)
            programs_lines.append(f"  • {html.escape(prog_name)}:\n    <code>[{bar}]</code>")
        programs_text = "\n".join(programs_lines)
    else:
        programs_text = "  <i>Ko'rsatilmadi</i>"

    status_map = {
        "new": "Ko'rib chiqilmoqda",
        "accepted": "Suhbatga chaqirilgan",
        "rejected": "Rad etilgan"
    }
    status_title = status_map.get(item["status"], "Ko'rib chiqilmoqda")
    pros_line = html.escape(", ".join(a["pros"][:3]))
    cons_line = html.escape(", ".join(a["cons"][:2])) if a["cons"] else "Yo'q"

    card = (
        f"📄 <b>ARIZA #{item['id']} — {status_title}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"<b>Yo'nalish:</b> {html.escape(item['direction'])}\n"
        f"<b>To'ldirilgan sanasi:</b> {html.escape(item['created_at_display'])}\n"
        f"<b>Nomzod:</b> {html.escape(item['username_display'])}\n\n"
        f"<b>Shaxsiy ma'lumotlar:</b>\n"
        f"  • F.I.O: <b>{html.escape(item['full_name'])}</b>\n"
        f"  • Telefon: <code>{html.escape(item['phone_display'])}</code>\n"
        f"  • Yoshi: {html.escape(item['age_range'])}\n"
        f"  • Hudud: {html.escape(item['region'])}\n"
        f"  • Yashash joyi: {html.escape(item['housing'])}\n"
        f"  • Ma'lumoti: {html.escape(item['education'])}\n"
        f"  • Ish tajribasi: {html.escape(item['experience'])}\n\n"
        f"<b>Dasturlar va ko'nikmalar:</b>\n"
        f"{programs_text}\n\n"
        f"<b>Tillar:</b>\n"
        f"  • Rus tili: {html.escape(item['russian_level'])}\n"
        f"  • Ingliz tili: {html.escape(item['english_level'])}\n\n"
        f"<b>Qo'shimcha ma'lumotlar:</b>\n"
        f"  • Kompyuter: {html.escape(item['device'])}\n"
        f"  • Haydovchilik: {html.escape(item['driving'])}\n"
        f"  • Xizmat safari: {html.escape(item['trip_ready'])}\n"
        f"  • Qo'shimcha ishlash: {html.escape(item['overtime_ready'])}\n\n"
        f"<b>Kutilayotgan maosh:</b> {html.escape(item['expected_salary'])}\n"
        f"<b>Portfolio:</b> {html.escape(item['portfolio_display'])}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🤖 <b>BOT TAHLILI:</b> {a['tier_emoji']} <b>{a['score']}/100</b> ({html.escape(a['tier_label'])})\n"
        f"  • Kuchli: {pros_line}\n"
        f"  • Kamchilik: {cons_line}\n"
        f"  • Tavsiya: <i>{html.escape(a['verdict'])}</i>"
    )
    return card

admin_router = Router()

async def check_is_admin(user_id: int) -> bool:
    if user_id in ADMIN_IDS:
        return True
    return await is_admin_db(user_id)

@admin_router.message(Command("admin"))
async def cmd_admin(message: types.Message, state: FSMContext):
    await state.clear()
    if not await check_is_admin(message.from_user.id):
        # Oddiy foydalanuvchiga javob bermaymiz (faqat haqiqiy adminlarga ko'rinadi)
        return

    stats = await get_stats()
    total = stats.get("total", 0)


    text = (
        "🔐 <b>HR ADMIN BOSHQARUV PANELI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🆔 Sizning Telegram ID: <code>{message.from_user.id}</code>\n"
        f"📊 Jami arizalar soni: <b>{total} ta</b>\n\n"
        "Quyidagi tugmalar orqali boshqarishingiz mumkin:"
    )
    await message.answer(text, parse_mode="HTML", reply_markup=get_admin_keyboard())

@admin_router.callback_query(F.data == "admin:back")
async def process_admin_back(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    stats = await get_stats()
    total = stats.get("total", 0)

    text = (
        "🔐 <b>HR ADMIN BOSHQARUV PANELI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🆔 Sizning Telegram ID: <code>{callback.from_user.id}</code>\n"
        f"📊 Jami arizalar soni: <b>{total} ta</b>\n\n"
        "Quyidagi tugmalar orqali boshqarishingiz mumkin:"
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_admin_keyboard())
    await callback.answer()

def _build_export_caption(stats: dict, fmt_label: str, desc: str) -> str:
    total = stats.get("total", 0)
    by_status = stats.get("by_status", {})
    new_c = by_status.get("new", 0)
    acc_c = by_status.get("accepted", 0)
    rej_c = by_status.get("rejected", 0)
    return (
        f"📊 <b>NOMZODLAR BAZASI ({fmt_label})</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 Jami nomzodlar: <b>{total} ta</b>\n"
        f"🟡 Yangi ko'rilmagan: <b>{new_c} ta</b>\n"
        f"🟢 Suhbatga taklif qilingan: <b>{acc_c} ta</b>\n"
        f"🔴 Rad etilgan: <b>{rej_c} ta</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📁 <i>{desc}</i>"
    )


def _temp_export_path(filename: str) -> str:
    stem, ext = os.path.splitext(filename)
    return os.path.join(tempfile.gettempdir(), f"{stem}_{uuid.uuid4().hex[:8]}{ext}")


def _remove_silent(path: str) -> None:
    if path and os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


@admin_router.callback_query(F.data == "admin:excel")
async def process_export_excel(callback: types.CallbackQuery):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    await callback.answer("Excel fayl tayyorlanmoqda... ⏳")
    applicants = await get_all_applicants()
    if not applicants:
        await callback.message.answer("Hozircha hech qanday ariza kelib tushmagan.")
        return

    stats = await get_stats()
    filepath = export_applicants_to_excel(applicants, _temp_export_path("nomzodlar_bazasi.xlsx"))
    try:
        caption = _build_export_caption(
            stats,
            "EXCEL — YO'NALISHLAR BO'YICHA",
            "Har bir yo'nalish (Arxitektor, Dizayner, IT, Menejer, Video montajchi) alohida listga ajratilgan va to'ldirilgan sanasi bilan tartiblangan.",
        )
        doc = FSInputFile(filepath, filename="Nomzodlar_HR_LUMARC.xlsx")
        await callback.message.answer_document(document=doc, caption=caption, parse_mode="HTML")
    finally:
        _remove_silent(filepath)


@admin_router.callback_query(F.data == "admin:pdf")
async def process_export_pdf(callback: types.CallbackQuery):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    await callback.answer("PDF fayl tayyorlanmoqda... ⏳")
    applicants = await get_all_applicants()
    if not applicants:
        await callback.message.answer("Hozircha hech qanday ariza kelib tushmagan.")
        return

    stats = await get_stats()
    filepath = export_applicants_to_pdf(applicants, _temp_export_path("nomzodlar_bazasi.pdf"))
    try:
        caption = _build_export_caption(
            stats,
            "PDF REZYUME TO'PLAMI",
            "Umumiy hisobot va har bir yo'nalish bo'yicha alohida sahifalangan dizaynerlik rezyume kartochkalari.",
        )
        doc = FSInputFile(filepath, filename="Nomzodlar_HR_LUMARC.pdf")
        await callback.message.answer_document(document=doc, caption=caption, parse_mode="HTML")
    finally:
        _remove_silent(filepath)


@admin_router.callback_query(F.data == "admin:export_both")
async def process_export_both(callback: types.CallbackQuery):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    await callback.answer("Excel + PDF fayllari tayyorlanmoqda... ⏳")
    applicants = await get_all_applicants()
    if not applicants:
        await callback.message.answer("Hozircha hech qanday ariza kelib tushmagan.")
        return

    stats = await get_stats()
    xlsx_path = export_applicants_to_excel(applicants, _temp_export_path("nomzodlar_bazasi.xlsx"))
    pdf_path = export_applicants_to_pdf(applicants, _temp_export_path("nomzodlar_bazasi.pdf"))
    try:
        await callback.message.answer_document(
            document=FSInputFile(xlsx_path, filename="Nomzodlar_HR_LUMARC.xlsx"),
            caption=_build_export_caption(
                stats,
                "1/2 EXCEL (.xlsx)",
                "Yo'nalishlar bo'yicha alohida listlar, umumiy hisobot va to'ldirilgan sanasi.",
            ),
            parse_mode="HTML",
        )
        await callback.message.answer_document(
            document=FSInputFile(pdf_path, filename="Nomzodlar_HR_LUMARC.pdf"),
            caption=_build_export_caption(
                stats,
                "2/2 PDF (.pdf)",
                "Yo'nalishlar kesimida to'liq rezyume to'plami.",
            ),
            parse_mode="HTML",
        )
    finally:
        _remove_silent(xlsx_path)
        _remove_silent(pdf_path)


@admin_router.callback_query(F.data.startswith("admin:app_pdf:"))
async def process_single_applicant_pdf(callback: types.CallbackQuery):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    applicant_id = int(callback.data.split(":")[2])
    applicant = await get_applicant_by_id(applicant_id)
    if not applicant:
        await callback.answer("Nomzod topilmadi!", show_alert=True)
        return

    await callback.answer("PDF rezyume tayyorlanmoqda... ⏳")
    safe_name = re.sub(r"[^a-zA-Z0-9_\-]", "_", applicant.get("full_name") or "nomzod").strip("_") or "nomzod"
    filepath = export_single_applicant_pdf(applicant, _temp_export_path(f"rezyume_{applicant_id}.pdf"))
    try:
        doc = FSInputFile(filepath, filename=f"Rezyume_{applicant_id}_{safe_name}.pdf")
        await callback.message.answer_document(
            document=doc,
            caption=f"📄 <b>#{applicant_id} {html.escape(str(applicant.get('full_name')))}</b> — PDF Rezyume",
            parse_mode="HTML",
        )
    finally:
        _remove_silent(filepath)


@admin_router.callback_query(F.data == "admin:recent")
async def process_recent_applicants(callback: types.CallbackQuery):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    applicants = await get_all_applicants()
    if not applicants:
        await callback.answer("Hozircha hech qanday ariza yo'q.", show_alert=True)
        return

    await callback.answer("Oxirgi arizalar chiqarilmoqda... 📋")
    
    recent = applicants[:5]
    await callback.message.answer(
        f"📋 <b>Oxirgi {len(recent)} ta ariza:</b>\n"
        "<i>(Har bir arizani ko'rib chiqib, qaror qabul qilishingiz yoki PDF rezyumesini yuklashingiz mumkin)</i>",
        parse_mode="HTML"
    )

    for app in recent:
        card = format_applicant_card(app)
        markup = get_hr_decision_keyboard(app["id"], include_decision=(app.get("status") == "new"))
        await callback.message.answer(card, parse_mode="HTML", reply_markup=markup)


# ----------------- TOP ANALIZ VA TAVSIYA (5 TADAN) -----------------

@admin_router.callback_query(F.data == "anl:menu")
async def process_analyze_menu(callback: types.CallbackQuery):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    applicants = await get_all_applicants()
    if not applicants:
        await callback.answer("Hozircha arizalar mavjud emas.", show_alert=True)
        return

    dir_counts = get_direction_counts(applicants)
    new_total = sum(1 for a in applicants if (a.get("status") or "new") == "new")
    text = (
        "🏆 <b>NOMZODLARNI ANALIZ QILISH VA TAVSIYA (5 TADAN)</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Bot har bir nomzodni dastur bilimi (40%), tajriba va ma'lumot (25%), "
        "portfolio (12%), tillar (10%) hamda ish sharoiti/texnika (13%) bo'yicha "
        "<b>100 ballik tizimda</b> baholaydi.\n\n"
        "Natijalarni <b>5 ta — 5 ta</b> qilib saralab ko'rish va eng zo'r nomzod bo'yicha "
        "bot tavsiyasini olish uchun bo'limni tanlang:"
    )
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=get_analyze_directions_keyboard(dir_counts, len(applicants), new_total),
    )
    await callback.answer()


@admin_router.callback_query(F.data.startswith("anl:p:"))
async def process_analyze_page(callback: types.CallbackQuery):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    parts = callback.data.split(":")
    code = parts[2] if len(parts) > 2 else "all"
    flt = parts[3] if len(parts) > 3 else "all"
    page = int(parts[4]) if len(parts) > 4 and parts[4].isdigit() else 0

    direction = ANALYZE_DIR_CODES.get(code, "ALL")
    dir_title = "Barcha yo'nalishlar" if direction == "ALL" else direction

    applicants = await get_all_applicants()
    ranked = rank_applicants(applicants, direction=direction, status_filter=flt)
    batch_info = analyze_batch_of_5(ranked, page=page, page_size=5)

    text = format_batch_analysis_message(batch_info, dir_title, flt)
    markup = get_analyze_batch_keyboard(
        batch_info["batch"], code, flt, batch_info["page"], batch_info["total_pages"]
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=markup)
    await callback.answer()


@admin_router.callback_query(F.data.startswith("anl:d:"))
async def process_analyze_detail(callback: types.CallbackQuery):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    parts = callback.data.split(":")
    applicant_id = int(parts[2])
    code = parts[3] if len(parts) > 3 else "all"
    flt = parts[4] if len(parts) > 4 else "all"
    page = int(parts[5]) if len(parts) > 5 and parts[5].isdigit() else 0

    applicant = await get_applicant_by_id(applicant_id)
    if not applicant:
        await callback.answer("Nomzod topilmadi!", show_alert=True)
        return

    card = format_applicant_card(applicant)
    markup = get_analyze_detail_keyboard(applicant_id, applicant.get("status", "new"), code, flt, page)
    await callback.message.edit_text(card, parse_mode="HTML", reply_markup=markup)
    await callback.answer()


@admin_router.callback_query(F.data == "noop")
async def process_noop(callback: types.CallbackQuery):
    await callback.answer()

@admin_router.callback_query(F.data == "admin:stats")
async def process_show_stats(callback: types.CallbackQuery):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    stats = await get_stats()
    total = stats.get("total", 0)
    by_dir = stats.get("by_direction", {})
    by_status = stats.get("by_status", {})

    ordered_keys = [d for d in DIRECTION_ORDER if d in by_dir] + sorted(d for d in by_dir if d not in DIRECTION_ORDER)
    dir_text = ""
    for d in ordered_keys:
        dir_text += f"  • {d}: <b>{by_dir[d]} ta</b>\n"
    if not dir_text:
        dir_text = "  Arizalar mavjud emas\n"

    status_map = {
        "new": "🟡 Yangi ko'rilmagan",
        "accepted": "🟢 Suhbatga taklif qilingan",
        "rejected": "🔴 Rad etilgan"
    }
    status_text = ""
    for s, count in by_status.items():
        s_title = status_map.get(s, s)
        status_text += f"  • {s_title}: <b>{count}</b>\n"
    if not status_text:
        status_text = "  Arizalar mavjud emas\n"

    text = (
        "📈 <b>BATAFSIL STATISTIKA</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 <b>Jami nomzodlar:</b> {total} ta\n\n"
        f"🎯 <b>Yo'nalishlar bo'yicha:</b>\n{dir_text}\n"
        f"📌 <b>Holat bo'yicha:</b>\n{status_text}"
        "━━━━━━━━━━━━━━━━━━━━━━"
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_admin_keyboard())
    await callback.answer()

# ----------------- ADMINLAR BOSHQARUVI -----------------

@admin_router.callback_query(F.data == "admin:manage_admins")
async def process_manage_admins(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    # Asosiy adminlarni DB da borligini ta'minlash
    for aid in ADMIN_IDS:
        await add_admin_db(aid, "", f"Admin {aid}")
    await add_admin_db(callback.from_user.id, callback.from_user.username or "", callback.from_user.full_name)

    admins = await get_all_admins_db()
    text = (
        "👥 <b>ADMINLAR VA HR XODIMLAR BOSHQARUVI</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"Hozirda ro'yxatda <b>{len(admins)} ta</b> admin mavjud.\n\n"
        "Barcha qo'shilgan adminlar:\n"
        "• Yangi kelgan arizalarni Telegramda qabul qiladi\n"
        "• Excel va PDF fayllarni yuklab olishi mumkin\n"
        "• Nomzodni suhbatga chaqirish yoki rad etish huquqiga ega\n\n"
        "Adminni o'chirish uchun uning yonidagi 🗑 tugmasini bosing yoki yangi admin qo'shing:"
    )
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=get_admins_manage_keyboard(admins, callback.from_user.id)
    )
    await callback.answer()

@admin_router.callback_query(F.data == "admin:add_admin")
async def process_add_admin_prompt(callback: types.CallbackQuery, state: FSMContext):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    text = (
        "➕ <b>Yangi admin qo'shish:</b>\n\n"
        "Qo'shmoqchi bo'lgan xodimingizning <b>Telegram ID raqamini</b> yozib yuboring:\n"
        "<i>(yoki uning Telegramdagi biror xabarini shu yerga <b>Forward</b> qilib yuboring)</i>\n\n"
        "<i>Eslatma: ID raqamni bilish uchun u xodim @userinfobot ga kirib /start bosishi kifoya.</i>"
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_cancel_admin_keyboard())
    await state.set_state(AdminState.waiting_for_admin_id)
    await callback.answer()

@admin_router.message(AdminState.waiting_for_admin_id)
async def process_new_admin_input(message: types.Message, state: FSMContext, bot: Bot):
    new_id = None
    new_username = ""
    new_name = ""

    if message.forward_from:
        new_id = message.forward_from.id
        new_username = message.forward_from.username or ""
        new_name = message.forward_from.full_name
    elif message.text and message.text.strip().isdigit():
        new_id = int(message.text.strip())
        new_name = f"Admin {new_id}"
    else:
        await message.answer(
            "Iltimos, to'g'ri Telegram ID raqamini (faqat sonlar) kiriting "
            "yoki xodim yozgan xabarni Forward qilib yuboring:",
            reply_markup=get_cancel_admin_keyboard()
        )
        return

    await add_admin_db(new_id, new_username, new_name)
    if new_id not in ADMIN_IDS:
        ADMIN_IDS.append(new_id)

    await state.clear()
    await message.answer(
        f"✅ <b>Yangi admin muvaffaqiyatli qo'shildi!</b>\n\n"
        f"• ID: <code>{new_id}</code>\n"
        f"• Ism: <b>{new_name}</b>\n\n"
        "Endi ushbu xodim ham yangi arizalarni qabul qilishi va /admin panelidan foydalanishi mumkin.",
        parse_mode="HTML"
    )

    # Yangi adminga bildirishnoma va maxsus menyu
    try:
        from aiogram.types import BotCommand, BotCommandScopeChat
        admin_commands = [
            BotCommand(command="start", description="Anketani boshlash"),
            BotCommand(command="anketa", description="Qayta to'ldirish"),
            BotCommand(command="admin", description="HR Admin paneli")
        ]
        await bot.set_my_commands(admin_commands, scope=BotCommandScopeChat(chat_id=new_id))

        await bot.send_message(
            chat_id=new_id,
            text=(
                "Assalomu alaykum! Siz kompaniyamizning HR botiga admin sifatida qo'shildingiz.\n\n"
                "Endi siz yangi nomzodlar anketalarini qabul qilib, /admin paneli orqali ularni ko'rib chiqishingiz mumkin."
            )
        )
    except Exception:
        pass

@admin_router.callback_query(F.data.startswith("admin:del_admin:"))
async def process_del_admin(callback: types.CallbackQuery):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q!", show_alert=True)
        return

    del_id = int(callback.data.split(":")[2])
    await remove_admin_db(del_id)
    if del_id in ADMIN_IDS:
        ADMIN_IDS.remove(del_id)

    try:
        from aiogram.types import BotCommandScopeChat
        await callback.bot.delete_my_commands(scope=BotCommandScopeChat(chat_id=del_id))
    except Exception:
        pass

    await callback.answer("Admin muvaffaqiyatli o'chirildi.", show_alert=True)

    admins = await get_all_admins_db()
    text = (
        "👥 <b>ADMINLAR VA HR XODIMLAR BOSHQARUVI</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"Hozirda ro'yxatda <b>{len(admins)} ta</b> admin mavjud.\n\n"
        "Adminni o'chirish uchun uning yonidagi 🗑 tugmasini bosing yoki yangi admin qo'shing:"
    )
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=get_admins_manage_keyboard(admins, callback.from_user.id)
    )

# ----------------- HR QARORLARI -----------------

@admin_router.callback_query(F.data.startswith("hr_decision:"))
async def process_hr_decision(callback: types.CallbackQuery, bot: Bot):
    if not await check_is_admin(callback.from_user.id):
        await callback.answer("Faqat HR xodimlar ushbu tugmani bosa oladi!", show_alert=True)
        return

    parts = callback.data.split(":")
    decision = parts[1]
    applicant_id = int(parts[2])

    applicant = await get_applicant_by_id(applicant_id)
    if not applicant:
        await callback.answer("Nomzod topilmadi!", show_alert=True)
        return

    admin_username = f"@{callback.from_user.username}" if callback.from_user.username else callback.from_user.full_name

    if decision == "accept":
        await update_applicant_status(applicant_id, "accepted")
        await callback.answer("Nomzod suhbatga chaqirildi!")

        if applicant.get("user_id"):
            try:
                user_msg = (
                    "<b>Tabriklaymiz!</b>\n\n"
                    f"Hurmatli <b>{html.escape(str(applicant.get('full_name')))}</b>, sizning kompaniyamizga topshirgan anketangiz "
                    "HR mutaxassislarimiz tomonidan ma'qullandi.\n\n"
                    "Siz <b>suhbat (intervyu)</b> bosqichiga taklif etilasiz! "
                    "Tez orada mas'ul xodimimiz siz bilan bog'lanadi."
                )
                await bot.send_message(chat_id=applicant["user_id"], text=user_msg, parse_mode="HTML")
            except Exception as e:
                print(f"Nomzodga xabar yuborib bo'lmadi: {e}")

        base_html = callback.message.html_text or html.escape(callback.message.text or "")
        new_text = base_html + f"\n\n<b>QAROR: Suhbatga chaqirildi ({html.escape(str(admin_username))})</b>"
        await callback.message.edit_text(
            new_text,
            parse_mode="HTML",
            reply_markup=get_hr_decision_keyboard(applicant_id, include_decision=False),
        )

    elif decision == "reject":
        await update_applicant_status(applicant_id, "rejected")
        await callback.answer("Nomzod arizasi rad etildi.")

        if applicant.get("user_id"):
            try:
                user_msg = (
                    f"Hurmatli <b>{html.escape(str(applicant.get('full_name')))}</b>,\n\n"
                    "Kompaniyamizga qiziqish bildirganingiz uchun tashakkur bildiramiz. "
                    "Afsuski, ayni vaqtdagi ochiq o'rin bo'yicha talablarimizga to'liq mos kelmadingiz.\n\n"
                    "Kelgusi faoliyatingizda muvaffaqiyat tilaymiz!"
                )
                await bot.send_message(chat_id=applicant["user_id"], text=user_msg, parse_mode="HTML")
            except Exception as e:
                print(f"Nomzodga xabar yuborib bo'lmadi: {e}")

        base_html = callback.message.html_text or html.escape(callback.message.text or "")
        new_text = base_html + f"\n\n<b>QAROR: Rad etildi ({html.escape(str(admin_username))})</b>"
        await callback.message.edit_text(
            new_text,
            parse_mode="HTML",
            reply_markup=get_hr_decision_keyboard(applicant_id, include_decision=False),
        )
