# STRUCTURE.md — المرجع المعماري الكامل لمشروع `haithem-agents`

> **الغرض من هذا الملف:** مرجع ذاتي الاكتفاء لبدء أي جلسة جديدة مع مساعد ذكاء اصطناعي على الكود والبيانات الفعلية للمستودع دون إعادة شرح، مع توثيق المسارات، العقود البرمجية، الأسرار، الجداول الزمنية، والحالة الواقعية للملفات كما وصلت في الجلسة المرجعية.

---

## 1. الهوية التجارية والثوابت المالية

* **المستودع:** `haithem-feb/haithem-agents` (فرع التشغيل الرئيسي: `main`)
* **العلامة التجارية لطلبات الويب:** `ProSlides DZ` (الواجهة: `order.html`، الأصل: `https://haithem-feb.github.io`)
* **التسعير الثابت:** `1000` دج حتى `10` شرائح + `200` دج لكل `5` شرائح إضافية (مطبّق في `pptx_factory.py` و`order.html` و`haithem-agent` Worker)
* **وسيلة الدفع:** BaridiMob RIP `00799999002910315844`
* **الروابط الافتراضية الموثقة في الكود:**
  * Cloudflare Worker الطلبات: `https://haithem-agent.bhaithem04.workers.dev/web-order`
  * واتساب احتياطي في `zernio_inbox_agent.py`: `https://wa.me/213563494866`
  * Zernio API Base: `https://zernio.com/api/v1`
* **السياسات التشغيلية الحاكمة (`SOUL.md` / `facts.md`):**
  * يمنع اختراع بيانات العملاء أو البريد الإلكتروني في `leads.csv` (يُستخدم `MISSING` عند الغياب)
  * يمنع إنهاء مشروع تجاري بتقرير نصي فقط؛ يجب وجود ملف منتج فعلي + `index.html` مباشر لـ Vercel (بدون Jekyll)
  * الإرسال الخارجي أو التسليم للعملاء يخضع لبوابات تحقق/موافقة أو تأكيد دفع

---

## 2. شجرة المستودع والملفات الموثقة

```text
haithem-agents/
├── .github/workflows/
│   ├── build.yml                    # مجلس البناء متعدد الملفات (agents.py) + نشر Vercel
│   ├── team.yml                     # الشركة المستقلة (team.py) كل 15 دقيقة / يدوي + نشر Vercel
│   ├── tiktok_pptx_factory.yml      # مصنع PPTX/TikTok (جدولة + طلبات خاصة + تقرير يومي)
│   └── zernio_inbox.yml           # فحص والرد على تعليقات/رسائل TikTok كل 10 دقائق
├── assets/
│   ├── templates_manifest.json      # فهرس القوالب الـ 10 (30 شريحة، palettes، key_slots)
│   ├── neon_tech.pptx               # قالب تقني داكن بسيان (30 شريحة)
│   ├── exec_navy.pptx               # قالب كحلي وذهبي/استشاري (30 شريحة)
│   ├── editorial_light.pptx         # قالب تحريري فاتح (30 شريحة)
│   ├── data_focus.pptx              # قالب مخططات ومؤشرات (30 شريحة)
│   ├── grid_compare.pptx            # قالب مقارنات وجداول (30 شريحة)
│   ├── warm_pitch.pptx              # قالب كريمي وتراكوتا (30 شريحة)
│   ├── dark_cards.pptx              # قالب بطاقات داكنة (30 شريحة)
│   ├── minimal_mono.pptx            # قالب أبيض وأسود (30 شريحة)
│   ├── split_hero.pptx              # قالب تقسيم نصفي (30 شريحة)
│   ├── closing_cta.pptx             # قالب ختام ودعوة لاتخاذ إجراء (30 شريحة)
│   ├── sample1.jpg .. sample3.jpg   # صور عينات لواجهة order.html
│   └── music/                       # track1.mp3, track2.mp3, track3.mp3
├── projects/
│   ├── powerpoint-pptx-tiktok/      # مساحة مشروع العرض/الفيديو وحالة التذاكر
│   ├── build-a-simple-landing-page-for-medflow-/
│   ├── todo-list-web-app/
│   ├── patterns-portfolio/
│   ├── ping-test/
│   └── python/
├── pptx_studio/
│   └── studio_log.json              # سجل العروض المنتجة والطلبات وروابط Drive
├── agents.py                        # محرك المجلس متعدد الملفات (3 جولات)
├── pptx_factory.py                  # محرك إنتاج PPTX/TikTok (6 مراحل)
├── team.py                          # محرك الشركة المستقلة + ذاكرة ثلاثية + بوابة QA
├── team_state.json                  # حالة تشغيل team.py الحالية
├── BOARD.json                       # لوحة تذاكر T1..T5
├── PLAN.md                          # خطة التنفيذ وسجل الخطوات
├── SOUL.md                          # الهوية والممنوعات التشغيلية
├── README.md                        # ملخص بناء المجلس
├── order.html                       # بوابة طلبات ProSlides DZ
└── zernio_inbox_agent.py            # وكيل الرد التلقائي على Zernio
```

---

## 3. الطبقات البرمجية وتفاصيل عملها الدقيقة

### 3.1 واجهة الطلب (`order.html`)
* تدعم التبديل الفوري بين `ar` (`RTL`) و`fr` و`en` (`LTR`).
* تعرض معرضاً من 3 بطاقات (`assets/sample1.jpg`، `assets/sample2.jpg`، `assets/sample3.jpg`) و6 خيارات ستايل (`Apple Dark Cyan`، `Swiss Editorial Light`، `Corporate Consulting Pro`، `Warm Magazine Editorial`، `Crimson Noir Keynote`، `Carbon Amber Luxury`).
* تحسب السعر عبر `calcPrice(n)` وتقرأ `pages` من `5` إلى `30`، وتنسخ RIP إلى الحافظة.
* تحوّل ملف الوصل (`<input type="file" id="receipt">`) إلى Base64 وترسل `POST` إلى `WORKER_ORDER_URL` بالحقول: `topic`، `language`، `pages`، `style`، `outline`، `price`، `email`، `contact`، `ui_lang`، `receipt_base64`، `receipt_mime`.

### 3.2 منسّق Cloudflare Worker (`haithem-agent`)
* **المسارات العامة والخاصة:**
  * `OPTIONS`: استجابة CORS (`204`) للـ origin المسموح أو `localhost`/`127.0.0.1`.
  * `POST /web-order`: يتحقق من `topic` وصحة `email` ووجود `receipt_base64` (حد `7 * 1024 * 1024` حرف)، يولّد `WEB-...`، يحفظه في KV تحت `tiktok_order:<id>` و`last_tiktok_order_id` بحالة `awaiting_payment`، يرسل إيميل تأكيد عبر Google Apps Script (`send_email`)، ويرسل صورة الوصل إلى Telegram مع أزرار `pay_ok:<id>` و`pay_no:<id>`.
  * `POST /tiktok-order` و`POST /deliver-order`: يتطلبان `X-Agent-Secret` مطابقاً لـ `TIKTOK_WEBHOOK_SECRET` (أو `PHONE_SECRET`). `/tiktok-order` يخطّط الطلب عبر Tavily + Gemini ويسجل `TTK-...`؛ `/deliver-order` يحدث الحالة إلى `delivered`، يسجّل `drive_url`، ويرسل إشعار Gmail وTelegram.
  * `POST /register-pc`: يتحقق من `secret` (`PC_SECRET`) و`https://` ويحدّث `pc_tunnel_url` في KV مع تنبيه Telegram عند التغيير.
  * `POST /phone-report` و`POST /phone-file`: يتطلبان `X-Agent-Secret` (`PHONE_SECRET`) و`ALLOWED_CHAT_ID`؛ يستقبلان لقطات/تقارير/ملفات Poco F7 ويحللان الصور عبر Gemini Vision.
  * Webhook تيليغرام + `callback_query`: يعالج `pay_ok:` (يحدّث إلى `paid_processing` ويشغّل `tiktok_pptx_factory.yml` بـ `paid=true` و`order_id`)، `pay_no:`، التفريغ الصوتي عبر Groq `whisper-large-v3-turbo`، والأوامر النصية (`/myid`، `/clear`، `/pay`، `/status`، `/pptx`، `/team`، `/setpc`، `/setphone`، `/open`، `/url`، `/file`، `/pcstatus`، `/screen`، `/pc`، `/groq`، `/council`، `/build`).
* **أدوات Gemini Function Calling (`TOOLS`):** `web_search`، `search_drive`، `search_gmail`، `send_email`، `get_calendar_events`، `add_calendar_event`، `check_pc_status`، `see_pc_screen`، `run_pc_shell`، `run_pc_browser`، `set_pc_url`، `trigger_phone_action`، `set_phone_webhook`، `build_app`، `produce_pptx_tiktok`، `create_test_tiktok_order`، `get_tiktok_order`، `confirm_tiktok_order_payment`، `deliver_tiktok_order`، `run_autonomous_team`، `get_github_status`، `read_project_file`، `ask_groq`، `clear_memory`.

### 3.3 جسر Google Apps Script
* يستقبل `POST` JSON ويتحقق من `data.secret === SECRET_KEY`.
* يدعم 6 إجراءات: `upload_file` (فك Base64، إنشاء ملف في `folder_id` أو الجذر، محاولة مشاركة `ANYONE_WITH_LINK` / `VIEW`، إرجاع `url` و`drive_url`)، `search_drive`، `search_gmail`، `send_email`، `get_calendar_events`، `add_calendar_event`.
* يحتوي `testDriveAccess()` لاختبار المجلد `1756e9SwGesoNL7LTE6Jh5VBxR2ljOJ46`.

### 3.4 مصنع PPTX وTikTok (`pptx_factory.py` + `tiktok_pptx_factory.yml`)
* **الأوضاع (`--mode`):** `produce` (الافتراضي)، `report`، `add_order`.
* **المراحل الست لـ `produce`:**
  1. `agent_trend_scout`: يبحث عبر Tavily أو يعتمد `--topic`.
  2. `agent_art_director` + `generate_all_slides_by_chapter`: يبني الخطة والفصول مع `CUSTOM_STYLE` و`CUSTOM_OUTLINE` ويطبّع الشرائح عبر `normalize_slide_spec`.
  3. `agent_pptx_designer`: يجلب/يولّد الوسائط بالتوازي، يفرّغ البطل عبر `rembg` (`u2netp`)، يطابق القالب عبر `STYLE_TEMPLATE_MAP` / `pick_template_file` ويحقن عبر `_inject_into_template` (مع سقوط احتياطي إلى `creative_v6_5`، مخططات `matplotlib`، وجداول).
  4. `agent_final_qa_loop`: فحص برمجي (`inspect_pptx_programmatically`) + ناقد LLM مع `time_budget_sec`.
  5. `agent_video_producer`: تسجيل مباشر عبر `Xvfb` + `libreoffice --impress --show` + `xdotool`؛ وعند الفشل أو السواد يتحول إلى `libreoffice --headless --convert-to pdf` → `pdftoppm` → إطارات `1080x1920` عبر `compose_tiktok_frame` و`ffmpeg` مع موسيقى من `assets/music/`.
  6. **التسليم:** إذا وُجد `--order-id` يتخطى TikTok ويرفع إلى Drive عبر `deliver_to_drive_and_worker` ويحدّث `WORKER_DELIVER_URL`؛ وإلا ينشر عبر Zernio (`auto_post_tiktok_zernio`) ويرسل إلى Telegram ويسجّل في `pptx_studio/studio_log.json`.

### 3.5 مجلس البناء (`agents.py` + `build.yml`)
* يقرأ `APP_PROMPT` و`BUILD_MODE` (`council` | `fast`).
* ينفّذ: بناء متوازٍ متعدد الملفات → نقد متبادل (`council`) → دمج نهائي داخل `projects/<slug>/` مع حظر `.github/`، `.git/`، `node_modules/`، `.vercel/`.
* ينشر `build.yml` آخر مجلد تحت `projects/` على Vercel عند توفر `index.html` أو `public/index.html` أو `vercel.json` ومفتاح `VERCEL_TOKEN`.

### 3.6 الفريق التنفيذي المستقل (`team.py` + `team.yml`)
* يعتمد `BOARD.json` (تذاكر `T1`–`T5`)، الذاكرة الثلاثية (`memory/facts.md`، `memory/logbook.md`، `memory/lessons.md`)، `SOUL.md`، مهارات `skills/*.md`، وحالة `team_state.json` + `PLAN.md`.
* يبدأ بـ `run_council_kickoff` (4 أدوار + Chair)، يوقف عند `HTTP 429` (`QuotaPausedError`) أو `ask_user` (`waiting_for_user`)، ويمرر `finish` عبر `run_self_verification` و`run_qa_icp_gate`.
* يُجدول في `team.yml` كل 15 دقيقة (`*/15 * * * *`) وينشر على Vercel عند `status == "completed"`.

### 3.7 وكيل صندوق الوارد (`zernio_inbox_agent.py` + `zernio_inbox.yml`)
* يُشغّل كل 10 دقائق (`*/10 * * * *`).
* يعالج التعليقات (رد قصير يدعو للخاص دون ذكر أسعار) والرسائل الخاصة (تسعيرة وRIP عند الطلب)، ويمنع التكرار عبر `pptx_studio/inbox_state.json`.

---

## 4. المتغيرات والأسرار المطلوبة

| النطاق | المتغيرات / الأسرار |
| :--- | :--- |
| **LLM والبحث** | `GEMINI_API_KEY`، `GROQ_API_KEY`، `SAMBANOVA_API_KEY`، `NVIDIA_API_KEY`، `OPENROUTER_API_KEY`، `TAVILY_API_KEY` |
| **Cloudflare وGitHub** | `CLOUDFLARE_API_TOKEN`، `CLOUDFLARE_ACCOUNT_ID`، `GITHUB_TOKEN`، `PPTX_WORKFLOW_FILE` |
| **Telegram وTikTok** | `TELEGRAM_TOKEN`، `TELEGRAM_CHAT_ID`، `ALLOWED_CHAT_ID`، `WHATSAPP_LINK`، `ZERNIO_API_KEY`، `ZERNIO_ACCOUNT_ID`، `TIKTOK_PUBLISH_MODE`، `TIKTOK_PRIVACY_LEVEL` |
| **Drive وWorker والتسليم** | `GOOGLE_SCRIPT_URL`، `GOOGLE_SECRET`، `DRIVE_FOLDER_ID`، `WORKER_DELIVER_URL`، `TIKTOK_WEBHOOK_SECRET`، `VERCEL_TOKEN` |
| **الأجهزة والتواصل** | `PC_SECRET`، `PC_TUNNEL_URL`، `PHONE_SECRET`، `PHONE_WEBHOOK_URL`، `CHECKOUT_URL`، `RESEND_API_KEY`، `OUTREACH_FROM_EMAIL`، `OUTREACH_WEBHOOK_URL` |

---

## 5. الفجوات والمخاطر المعروفة (للمراجعة الفورية في أي جلسة قادمة)

* **ملفات غير مرفقة بعد:** كود وكيل الحاسوب المحلي (`pc_agent`) وأي workflows إضافية خارج الملفات الأربعة المذكورة.
* **أمن Google Apps Script:** `SECRET_KEY` مضمّن نصياً في الكود المرسل؛ يُنصح بتدويره ونقله إلى Script Properties.
* **تباين الأسماء/المسارات:** راجع تطابق أسماء ملفات القوالب في `assets/` مع `templates_manifest.json` و`STYLE_TEMPLATE_MAP`، وتحقق من `team_state.json` (حالة `waiting_for_user` بعد 30 خطوة) وملاحظات `lessons.md` قبل أي تشغيل إنتاجي.
* **ملاحظة استخدام في شات جديد:** هذا الملف يغنيك عن إعادة شرح المعمارية والعقود، لكن عند تعديل سطر محدد أو تتبع خطأ تشغيل جديد يُفضّل إرفاق الملف المعني أو لقطة السجل الأخيرة.