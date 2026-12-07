# LUMARC | HR Bot — Oxirgi Holat Hisoboti

- **Sana:** `2026-12-07 16:15` (Toshkent vaqti, `UTC+5`)
- **Telegram bot:** `@lumarc_hr_bot` (`id=8876471739`)
- **Framework:** Python 3.11 + `aiogram 3` + `aiosqlite` + `openpyxl` + `reportlab`
- **Asosiy fayl:** `main.py`

---

## 1. Joriy Ma'lumotlar Bazasi (`database.db`) Holati

Baza eski test yozuvlaridan tozalangan va `VACUUM` bajarilgan (jami **82 ta** haqiqiy nomzod):

| Ko'rsatkich | Qiymat |
|---|---|
| **Jami nomzodlar** | **82 ta** |
| **Yangi arizalar (`new`)** | 54 ta |
| **Suhbatga taklif (`accepted`)** | 9 ta |
| **Rad etilgan (`rejected`)** | 19 ta |
| **Arxitektor** | 24 ta |
| **IT mutaxassis** | 36 ta |
| **Dizayner** | 21 ta |
| **Video montajchi** | 1 ta |
| **Menejer** | 0 ta |

- **Eng oxirgi tushgan ariza:** `#95` — `Jumayev Bobur` (`Dizayner`, `2026-12-07 10:54 UTC`).
- **Adminlar (`admins` jadvali):** `1649296` (`@Said_Akromkhan`). (`6651310885` faqat `.env` dagi `ADMIN_IDS` da raqam sifatida qoldirilgan, ism-familiya bazadan o'chirilgan.)

---

## 2. Amalga Oshirilgan Barcha Yangilanishlar

1. **Yangi Bot Token va Jonli Ishlash**
   - `.env` fayli yangi token (`8876471739:AAEWGq...`) bilan yangilangan (`BOT_TOKEN` xavfsizlik uchun faqat `.env` ichida saqlanadi).

2. **Test Ismlarni Tozalash va Doimiy Cheklov**
   - Eski test yozuvlari (`#1..#6, #8, #9, #11, #12, #13, #19, #51`) bazadan butkul olib tashlangan.
   - `Anvarbek Juraqulov / Joraqulov / Jöraqulov` (lotin va kirilldagi barcha imlo variantlari) `utils/normalizer.py` -> `is_excluded_owner_name()`, `database.py` -> `add_applicant()` / `get_all_applicants()` va `handlers/anketa.py` -> `process_confirm()` orqali yangidan topshirilsa ham ro'yxatga qo'shilmaydi.
   - `Saidakrom Azimov`, `Bekmirza`, `Samandar`, `Oybek Tog'ayev` va boshqa familiyali nomzodlar (`Samandar Hamrayev`, `Samandar Jumabayev`, `Anvar Karimov` va h.k.) yangi topshirsa odatdagidek qabul qilinadi.

3. **Xronologik Tartib (Eski 1, 2... -> Yangi oxirgi raqam)**
   - Excel (`utils/excel_exporter.py`), PDF (`utils/pdf_exporter.py`) va filtr (`utils/normalizer.py`) da nomzodlar `(sort_ts, id)` bo'yicha eskisidan yangisiga qarab raqamlanadi.

4. **«So'rov va Muddat bo'yicha olish» (`/admin`)**
   - Yo'nalish (`Barchasi` yoki aniq kasb), holat (`Hammasi`, `Yangi`, `Suhbat`, `Rad`) va kunlik muddat (`1`, `3`, `7`, `15`, `30` kun, `Barchasi` yoki **✍️ Boshqa kun**: `1..3650` kun) tanlash, jonli hisoblash va Excel/PDF yuklash (`handlers/admin.py`, `keyboards/inline.py`, `states/applicant.py`).
   - **5 tadan TOP Analiz (`utils/analyzer.py`)** ham muddat filtri (`7 kun`, `30 kun`, `Barchasi` yoki filtrdan kelgan istalgan kun) bilan ishlaydi.

5. **Yangilangan Excel va PDF Dizayni**
   - **Excel:** Grid chiziqlarsiz toza ko'rinish, 6 ta KPI kartochka, yo'nalishlar kesimida `O'rtacha ball` va `JAMI` qatorlari, alohida listlarda qatorlab chiqarilgan dasturlar hamda `G5` muzlatilgan panel.
   - **PDF:** Toza shrift (emojisiz bo'sh qutichalar chiqmasligi uchun tozalash), 5 ta KPI muqova, ball/holat pillari va har bir nomzod kartochkasida «BOT TAVSIYASI» qutisi.

6. **Tuzatilgan Live Xatolik (`2026-12-07`)**
   - `#95` anketa topshirilganda aniqlangan `ValueError: too many values to unpack` (`handlers/anketa.py` dagi FSM `programs_list` va `utils/analyzer.py` -> `score_applicant()` to'qnashuvi) to'liq bartaraf etildi.

---

## 3. Serverga Joylash Bo'yicha Eslatma

1. Ushbu ZIP arxiv ichidagi **`HR-bot/`** papkasini serverga (masalan `/opt/HR-bot`) yuklang.
2. **MUHIM:** Serverda ishga tushirishdan avval kompyuterdagi lokal bot nusxasini to'xtating (aks holda Telegram API `409 Conflict` beradi).
3. Ubuntu VPS serverda ishga tushirish:
   ```bash
   cd /opt/HR-bot
   chmod +x deploy_ubuntu.sh
   ./deploy_ubuntu.sh
   sudo journalctl -u lumarc-hr-bot -f
   ```
4. **Maxfiylik:** `.env` (bot token) va `database.db` (nomzodlarning shaxsiy ma'lumotlari) ni ommaviy (Public) GitHub repozitoriyga yuklamang.
