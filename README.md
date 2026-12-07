# LUMARC | HR Telegram Bot

Kompaniyaga yangi xodimlarni jalb qilish, anketalarni avtomatik qabul qilish, nomzodlarni 100 ballik tizimda baholash hamda Excel/PDF hisobotlarni shakllantirish uchun mo'ljallangan HR Telegram bot (`@lumarc_hr_bot`).

---

## Asosiy Imkoniyatlar

### 1. Nomzodlar uchun qulay 1-click anketa
- **Yo'nalishlar:** `Dizayner`, `Arxitektor`, `IT mutaxassis`, `Menejer`, `Video montajchi`.
- **Dasturlar bo'yicha daraja:** Har bir kasbga mos dasturlar uchun `[0%] [25%] [50%] [75%] [100%]` tugmalari.
- **Shaxsiy ma'lumotlar:** F.I.O, Telegram kontakt/telefon (`+998...`), yosh, hudud, yashash joyi, ma'lumoti, ish tajribasi, rus/ingliz tillari, kompyuter, haydovchilik, safar va qo'shimcha ish roziligi, kutilayotgan oylik maosh hamda portfolio (havola, PDF/rasm fayllar).
- **Test F.I.O himoyasi:** [`is_excluded_owner_name`](utils/normalizer.py) orqali `Anvarbek Juraqulov / Joraqulov` imlo variantlari topshirilsa ham nomzodlar bazasi (`database.db`) va ro'yxatlarga qo'shilmaydi; boshqa familiyali `Anvar` lar esa odatdagidek qabul qilinadi.

### 2. HR Admin paneli (`/admin`)
- **🔍 So'rov va Muddat bo'yicha olish:** Yo'nalish (`Hammasi` yoki aniq kasb), holat (`Hammasi`, `Yangi`, `Suhbat`, `Rad`) va muddat (`1`, `3`, `7`, `15`, `30` kun, `Barchasi` yoki ixtiyoriy `1..3650` kun) bo'yicha jonli hisoblash va Excel/PDF yuklash.
- **🏆 TOP Analiz va Tavsiya (5 tadan):** Nomzodlarni dastur bilimi (40%), tajriba/ma'lumot (25%), portfolio (12%), tillar (10%) va texnika/sharoit (13%) bo'yicha **100 ballik** reytingda saralab, 5 ta — 5 ta qilib solishtirish, muddat filtri va avtomatik bot tavsiyasi.
- **📊 Dizaynerlik Excel (`.xlsx`):** `Umumiy hisobot` (6 ta KPI kartochka, yo'nalishlar taqsimoti, eng zo'r nomzodlar, yagona jadval) + har bir yo'nalish uchun alohida rangli list (`G5` muzlatilgan ustun/sarlavha va `JAMI / O'RTACHA` qatori).
- **📄 Dizaynerlik PDF (`.pdf`):** Muqova sahifasi (`5 ta KPI`, taqsimot va katalog) + har bir nomzod uchun progress-barlar va «Bot tavsiyasi» kartochkalari; shuningdek bitta nomzod uchun yakka PDF rezyume.
- **Xronologik tartib:** Eksport ro'yxatlarida nomzodlar eski -> yangi (`№ 1, 2 ... N`) tartibida beriladi.
- **⚡ HR Qarorlari va Adminlar boshqaruvi:** Suhbatga chaqirish / rad etish (nomzodga Telegramdan avtomatik xabar yuboriladi), yangi admin qo'shish/o'chirish.

---

## Loyiha Tuzilmasi

```text
HR-bot/
├── main.py                    # Botni ishga tushirish (aiogram 3 + optional aiohttp healthcheck)
├── config.py                  # .env dan BOT_TOKEN, ADMIN_IDS, HR_CHANNEL_ID, DB_PATH o'qish
├── database.py                # SQLite (aiosqlite) bilan ishlash va bazani tozalash/normallashtirish
├── requirements.txt           # Python kutubxonalari
├── Dockerfile                 # Docker konteyner konfiguratsiyasi
├── .env / .env.example        # Token va admin sozlamalari
├── data/constants.py          # Yo'nalishlar, dasturlar va anketa variantlari
├── states/applicant.py        # FSM holatlari (ApplicantForm, AdminState)
├── keyboards/
│   ├── inline.py              # Anketa, admin, filtr va 5-talik analiz tugmalari
│   └── reply.py               # Telefon va F.I.O taklif tugmalari
├── handlers/
│   ├── start.py               # /start komandasi
│   ├── anketa.py              # Anketa bosqichlari va HR xabarnomalari
│   └── admin.py               # /admin paneli, eksportlar, filtr, tahlil, HR qarorlar
├── utils/
│   ├── normalizer.py          # Sana (UTC+5), telefon, yo'nalish, filtr va F.I.O himoyasi
│   ├── analyzer.py            # 100 ballik baholash va 5 tadan qiyosiy tahlil
│   ├── excel_exporter.py      # Yo'nalishlar kesimida dizaynerlik Excel generatori
│   └── pdf_exporter.py        # ReportLab asosidagi dizaynerlik PDF generatori
└── assets/fonts/              # PDF uchun DejaVuSans shriftlari (lotin/kirill to'liq)
```

---

## Ishga Tushirish

### 1. Muhit o'zgaruvchilari (`.env`)
```env
BOT_TOKEN=BOT_TOKEN_SHU_YERGA
ADMIN_IDS=1649296,6651310885
HR_CHANNEL_ID=
DB_PATH=database.db
```

### 2. Lokal (Windows / Linux)
```bash
pip install -r requirements.txt
python main.py
```

### 3. Ubuntu VPS Serverda (24/7 `systemd`)
```bash
chmod +x deploy_ubuntu.sh
./deploy_ubuntu.sh
sudo journalctl -u lumarc-hr-bot -f
```

### 4. Docker orqali
```bash
docker build -t lumarc-hr-bot .
docker run -d --name lumarc-hr-bot --restart unless-stopped --env-file .env lumarc-hr-bot
```
