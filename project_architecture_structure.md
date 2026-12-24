# STRUCTURE.md — المرجع المعماري الكامل لمشروع `haithem-agents`

> **الغرض من هذا الملف:** مرجع ذاتي الاكتفاء لبدء أي جلسة جديدة مع مساعد ذكاء اصطناعي على الكود والبيانات الفعلية للمستودع دون إعادة شرح، مع فصل واضح بين **مصنع عروض PowerPoint وفيديوهات TikTok** وبين **الفريق المستقل والمشاريع متعددة الملفات**، وتوثيق الحالة النهائية بعد تفعيل الإبداع الحر وذاكرة الأداء وتعلّم المهارات.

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

## 2. شجرة المستودع والملفات الموثقة

```text
haithem-agents/
├── .github/workflows/
│   ├── tiktok_pptx_factory.yml      # [مسار 1 - محدّث] CREATIVE_FREEDOM=true + حفظ الذاكرة والمهارات
│   ├── zernio_inbox.yml             # [مسار 1] فحص والرد على تعليقات/رسائل TikTok كل 10 دقائق
│   ├── build.yml                    # [مسار 2] مجلس البناء متعدد الملفات (agents.py) + نشر Vercel
│   └── team.yml                     # [مسار 2] الشركة المستقلة (team.py) كل 15 دقيقة / يدوي + نشر Vercel
├── assets/                          # [مسار 1] أصول وقوالب العروض والصوت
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
├── skills/
│   └── auto/                        # [مسار 1 - تلقائي] ملاحظات التخطيط والمهارات المكتسبة (layout_*.md)
├── pptx_studio/                     # [مسار 1] مخرجات وسجلات مصنع PPTX/TikTok
│   ├── studio_log.json              # سجل العروض المنتجة والطلبات وروابط Drive
│   └── performance_memory.json      # [مسار 1 - تلقائي] ذاكرة الأداء (آخر 60 تشغيلاً)
├── projects/                        # [مسار 2] مشاريع متعددة الملفات والأصول التجارية
│   ├── powerpoint-pptx-tiktok/      # [ملاحظة بيانات] slug تجريبي سابق في سجلات team.py
│   ├── build-a-simple-landing-page-for-medflow-/
│   ├── todo-list-web-app/
│   ├── patterns-portfolio/
│   ├── ping-test/
│   └── python/
├── pptx_factory.py                  # [مسار 1 - محدّث] CREATIVE_FREEDOM + ذاكرة الأداء + تعلّم المهارات
├── order.html                       # [مسار 1 - محدّث] Auto Creative + 10 قوالب + إرسال creative_freedom/template
├── zernio_inbox_agent.py            # [مسار 1] وكيل الرد التلقائي على Zernio
├── agents.py                        # [مسار 2] محرك المجلس متعدد الملفات (3 جولات)
├── team.py                          # [مسار 2] محرك الشركة المستقلة + ذاكرة ثلاثية + بوابة QA
├── team_state.json                  # [مسار 2] حالة تشغيل team.py الحالية
├── BOARD.json                       # [مسار 2] لوحة تذاكر T1..T5
├── PLAN.md                          # [مسار 2] خطة التنفيذ وسجل الخطوات
├── SOUL.md                          # [مسار 2] الهوية والممنوعات التشغيلية
└── README.md                        # [مسار 2] ملخص بناء المجلس
```

## 3. الفصل الوظيفي بين المسارين

### المسار 1: مصنع عروض PowerPoint وفيديوهات TikTok (لا علاقة لـ `team.py` بتوليد شرائحه)

* **الواجهة (`order.html`):** تدعم `ar` (`RTL`) و`fr` و`en` (`LTR`)، تعرض عينات `assets/sample1.jpg`–`sample3.jpg`، تضع خيار `Auto Creative (إبداع حر)` في الصدارة بجانب القوالب العشرة، تحسب السعر عبر `calcPrice(n)` (`5` إلى `30` شريحة)، تنسخ RIP، وترسل `POST` إلى `WORKER_ORDER_URL` متضمناً `template` و`creative_freedom` و`receipt_base64`.

* **المحرك (`pptx_factory.py` + `tiktok_pptx_factory.yml`):**

  * الأوضاع (`--mode`): `produce`، `report`، `add_order`.

  * وضع الإبداع الحر (`CREATIVE_FREEDOM`): مفعّل افتراضياً (`true`) ما لم يُطلب وضع صارم (`strict` / `strict_template`) أو ملف `.pptx` صريح؛ يجعل القوالب مرجعاً اختيارياً لا قيداً ثابتاً.

  * ذاكرة الأداء وتعلّم المهارات: `load_auto_skill_hints()` لحقن تلميحات قصيرة من `skills/auto/*.md`، `record_performance_memory()` لحفظ آخر `60` تشغيلاً في `pptx_studio/performance_memory.json`، و`evolve_creative_skill_note()` لتحديث `skills/auto/layout_<lang>.md` بعد التشغيلات المقبولة.

  * المراحل الست لـ `produce`: `agent_trend_scout` ← `agent_art_director` + `generate_all_slides_by_chapter` ← `agent_pptx_designer` (وسائط بالتوازي، `rembg`، مسار `creative_v6_5` أو حقن القوالب عند الطلب الصريح، `matplotlib`، جداول) ← `agent_final_qa_loop` ← `agent_video_producer` (تسجيل `Xvfb` + `libreoffice` + `xdotool` أو سقوط إلى `pdf` + `pdftoppm` + `ffmpeg` + `assets/music/`) ← التسليم (طلب خاص `--order-id` يرفع إلى Drive ويحدّث `WORKER_DELIVER_URL`؛ أو نشر عام عبر Zernio + Telegram + `pptx_studio/studio_log.json`).

  * الحفظ التلقائي في `tiktok_pptx_factory.yml`: يلتزم `pptx_studio/studio_log.json` و`pptx_studio/performance_memory.json` و`skills/auto` بعد كل تشغيل.

* **صندوق الوارد (`zernio_inbox_agent.py` + `zernio_inbox.yml`):** يُشغّل كل `10` دقائق (`*/10 * * * *`)، يرد على التعليقات دون ذكر أسعار، يوضح التسعيرة والـ RIP في الخاص عند الطلب، ويمنع التكرار عبر `pptx_studio/inbox_state.json`.

### المسار 2: الفريق التنفيذي المستقل ومجلس البناء (مستقل عن إنتاج `.pptx` / TikTok)

* **الفريق المستقل (`team.py` + `team.yml`):** يدير أصولاً تجارية ومشاريع عبر `BOARD.json` (`T1`–`T5`)، الذاكرة الثلاثية (`memory/facts.md`، `memory/logbook.md`، `memory/lessons.md`)، `SOUL.md`، مهارات `skills/*.md`، وحالة `team_state.json` + `PLAN.md`. يُجدول كل `15` دقيقة (`*/15 * * * *`) وينشر على Vercel عند `status == "completed"`.

* **مجلس البناء (`agents.py` + `build.yml`):** يقرأ `APP_PROMPT` و`BUILD_MODE` (`council` | `fast`)، ينفّذ بناءً متوازياً متعدد الملفات → نقد متبادل → دمج نهائي داخل `projects/<slug>/` مع حظر `.github/`، `.git/`، `node_modules/`، `.vercel/`.

* **ملاحظة حول السجلات السابقة:** ظهور `powerpoint-pptx-tiktok` كـ `project_slug` في `team_state.json` و`BOARD.json` و`PLAN.md` كان هدفاً تجريبياً سُجّل داخل مسار الفريق المستقل فقط.

## 4. المنسّق السحابي وجسر Google Apps Script

### 4.1 منسّق Cloudflare Worker (`haithem-agent`)

* `OPTIONS`: استجابة CORS (`204`) للأصل المسموح أو `localhost`/`127.0.0.1`.

* `POST /web-order`: يتحقق من `topic` و`email` و`receipt_base64` (حد `7 * 1024 * 1024` حرف)، يحفظ `template` و`creative_freedom` ضمن `WEB-...` في KV (`tiktok_order:<id>` و`last_tiktok_order_id`)، يرسل تأكيداً عبر Google Apps Script (`send_email`)، ويرسل الوصل إلى Telegram مع أزرار `pay_ok:<id>` و`pay_no:<id>`.

* ربط التأكيد بالمصنع: دالة `resolveFactoryTemplate(order)` تمرّر `creative` عند تفعيل `creative_freedom` أو اسم القالب عند تعطيله في كل من `handleTelegramCallback` (`pay_ok:`) و`executeTool` (`confirm_tiktok_order_payment`) و`/pay`.

* `POST /tiktok-order` و`POST /deliver-order`: محميان بـ `X-Agent-Secret` (`TIKTOK_WEBHOOK_SECRET` أو `PHONE_SECRET`).

* `POST /register-pc`: يحدّث `pc_tunnel_url` في KV مع تنبيه Telegram.

* `POST /phone-report` و`POST /phone-file`: محميان بـ `X-Agent-Secret` (`PHONE_SECRET`) و`ALLOWED_CHAT_ID`؛ يحللان الصور عبر Gemini Vision.

* Webhook تيليغرام + `callback_query`: يعالج `pay_ok:`، `pay_no:`، التفريغ الصوتي عبر Groq `whisper-large-v3-turbo`، والأوامر (`/myid`، `/clear`، `/pay`، `/status`، `/pptx`، `/team`، `/setpc`، `/setphone`، `/open`، `/url`، `/file`، `/pcstatus`، `/screen`، `/pc`، `/groq`، `/council`، `/build`).

* أدوات Gemini Function Calling (`TOOLS`): `web_search`، `search_drive`، `search_gmail`، `send_email`، `get_calendar_events`، `add_calendar_event`، `check_pc_status`، `see_pc_screen`، `run_pc_shell`، `run_pc_browser`، `set_pc_url`، `trigger_phone_action`، `set_phone_webhook`، `build_app`، `produce_pptx_tiktok`، `create_test_tiktok_order`، `get_tiktok_order`، `confirm_tiktok_order_payment`، `deliver_tiktok_order`، `run_autonomous_team`، `get_github_status`، `read_project_file`، `ask_groq`، `clear_memory`.

### 4.2 جسر Google Apps Script

* يتحقق من `data.secret === SECRET_KEY`.

* يدعم: `upload_file` (فك Base64، إنشاء في `folder_id` أو الجذر، مشاركة `ANYONE_WITH_LINK` / `VIEW`، إرجاع `url` و`drive_url`)، `search_drive`، `search_gmail`، `send_email`، `get_calendar_events`، `add_calendar_event`.

* يتضمن `testDriveAccess()` لاختبار المجلد `1756e9SwGesoNL7LTE6Jh5VBxR2ljOJ46`.

## 5. المتغيرات والأسرار المطلوبة

| النطاق | المتغيرات / الأسرار |
| :--- | :--- |
| **LLM والبحث** | `GEMINI_API_KEY`، `GROQ_API_KEY`، `SAMBANOVA_API_KEY`، `NVIDIA_API_KEY`، `OPENROUTER_API_KEY`، `TAVILY_API_KEY` |
| **Cloudflare وGitHub** | `CLOUDFLARE_API_TOKEN`، `CLOUDFLARE_ACCOUNT_ID`، `GITHUB_TOKEN`، `PPTX_WORKFLOW_FILE` |
| **Telegram وTikTok** | `TELEGRAM_TOKEN`، `TELEGRAM_CHAT_ID`، `ALLOWED_CHAT_ID`، `WHATSAPP_LINK`، `ZERNIO_API_KEY`، `ZERNIO_ACCOUNT_ID`، `TIKTOK_PUBLISH_MODE`، `TIKTOK_PRIVACY_LEVEL` |
| **Drive وWorker والتسليم** | `GOOGLE_SCRIPT_URL`، `GOOGLE_SECRET`، `DRIVE_FOLDER_ID`، `WORKER_DELIVER_URL`، `TIKTOK_WEBHOOK_SECRET`، `VERCEL_TOKEN` |
| **الأجهزة والتواصل** | `PC_SECRET`، `PC_TUNNEL_URL`، `PHONE_SECRET`، `PHONE_WEBHOOK_URL`، `CHECKOUT_URL`، `RESEND_API_KEY`، `OUTREACH_FROM_EMAIL`، `OUTREACH_WEBHOOK_URL` |

## 6. الفجوات والمخاطر المعروفة

* **ملفات غير مرفقة بعد:** كود وكيل الحاسوب المحلي (`pc_agent`) وأي workflows إضافية خارج الملفات الأربعة المذكورة.

* **تباين الأسماء/المسارات:** راجع تطابق أسماء ملفات القوالب في `assets/` مع `templates_manifest.json` و`STYLE_TEMPLATE_MAP` عند طلب قالب صريح.

* **ملاحظة استخدام في شات جديد:** هذا الملف يغنيك عن إعادة شرح المعمارية والعقود، لكن عند تعديل سطر محدد أو تتبع خطأ تشغيل جديد يُفضّل إرفاق الملف المعني أو لقطة السجل الأخيرة.