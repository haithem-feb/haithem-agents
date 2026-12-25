# STRUCTURE.md — هيكل مصنع العروض وفيديو TikTok (`pptx_factory.py`)

## 1. نظرة عامة
نظام متكامل لتوليد عروض PowerPoint (`pptx`) متعددة اللغات (العربية، الفرنسية، الإنجليزية) مع فيديو عمودي (`1080x1920`) للترويج على TikTok أو تسليم الطلبات الخاصة عبر Google Drive وTelegram وWorker، مع إعطاء الأولوية للجودة قبل السرعة.

## 2. شجرة الملفات والمجلدات
* `pptx_factory.py`: المحرك الرئيسي للوكلاء، التصميم، الرسوم البيانية، الفيديو، النشر، والتسليم.
* `assets/`
  * `templates_manifest.json`: فهرس القوالب الجاهزة.
  * `*.pptx`: قوالب مرتبطة بالأنماط (`neon_tech.pptx`, `editorial_light.pptx`, `exec_navy.pptx`, `warm_pitch.pptx`, `dark_cards.pptx`, `minimal_mono.pptx`).
  * `music/*.mp3`: مسارات موسيقية محلية للاختيار التلقائي.
* `skills/auto/layout_<lang>.md`: ملاحظات التعلّم الذاتي المستخرجة من الجولات المقبولة.
* `pptx_studio/`
  * `studio_log.json`: سجل المشاريع (`projects`) والطلبات (`orders`).
  * `performance_memory.json`: ذاكرة الأداء لآخر 60 تشغيلاً.
  * `run_YYYYMMDD_HHMM/`: ملفات العمل المؤقتة لكل تشغيل (`presentation_*.pptx`, `*_tiktok.mp4`, صور `hero_cutout.png`, `chart_*.png`, `slide-*.png`).

## 3. خط الأنابيب والوكلاء (6 مراحل)
1. **Trend Scout (`[1/6]`)**: تحديد الموضوع واللغة والمزاج الموسيقي (أو اعتماد الموضوع الممرر)، مع البحث عبر Tavily عند الحاجة.
2. **Art Director & Chapter Writer (`[2/6]`)**: اختيار الأسلوب البصري (`DESIGN_STYLES`) وتقسيم الفصول وتوليد الشرائح مع تطبيعها (`normalize_slide_spec`)، ومنع KPIs غير الرقمية، وتصفية روابط المراجع.
3. **PPTX Designer (`[3/6]`)**:
   * جلب الوسائط بالتوازي (`prefetch_all_media_parallel`) عبر Cloudflare Workers AI / Tavily.
   * تفريغ صورة الـ 3D عبر `rembg` (`u2netp`) مع فحص الجودة.
   * البناء البرمجي (`creative_v6_5`) أو الحقن في قالب مكتبة (`_inject_into_template`) مع انتقالات `Morph` وحركات دخول `p:timing`.
4. **Final QA Critic Loop (`[4/6]`)**:
   * فحص برمجي (`inspect_pptx_programmatically`) + نقد LLM (`max_rounds=3`, `time_budget_sec=240`).
   * شرط قبول صارم: `approved and score >= 8 and not auto_issues`.
   * فصل ترتيب المزوّدين في QA عن الفصول (`openrouter`, `nvidia`, `gemini`, `groq`, `cloudflare`).
5. **Video Producer (`[5/6]`)**:
   * **المسار الأساسي**: تسجيل حي عبر `Xvfb (1920x1080)` + `LibreOffice Impress` + `xdotool` (`seconds_per_slide=4.5`) مع فحص المدة (`ffprobe`) والحركة الفعلية (`_has_real_slide_motion`).
   * **المسار الاحتياطي**: `LibreOffice --convert-to pdf` -> `pdftoppm` -> `compose_tiktok_frame` -> مقاطع `1080x1920` بـ `fade` ودمج الصوت (`ffmpeg`).
6. **Publish & Deliver (`[6/6]`)**:
   * **الطلبات الخاصة (`--order-id`)**: تخطي TikTok، رفع `.pptx` إلى Drive، تحديث Worker، وإرسال الملف إلى Telegram.
   * **النشر العام**: تنسيق الوصف مع `ORDER_PORTAL_URL` (أو `WHATSAPP_LINK`)، النشر عبر Zernio، الرفع إلى Drive، والإرسال إلى Telegram.

## 4. إدارة المزوّدات والاعتمادية
* `_LLM_SKIP_PROVIDERS`: استبعاد المزوّدين ذوي أخطاء المصادقة/الفوترة (`401/402/403`)، أو `cloudflare` عند `400`، أو تكرار `429` خلال نفس التشغيل.
* `record_performance_memory` و`evolve_creative_skill_note`: توثيق نتائج كل تشغيل لتتبع الاستقرار.

## 5. المتغيرات والأسرار الرئيسية (Env / GitHub Secrets)
* **الروابط والهوية**: `ORDER_PORTAL_URL`, `WHATSAPP_LINK`, `CUSTOM_STYLE`, `CUSTOM_OUTLINE`, `CREATIVE_FREEDOM`.
* **النماذج والبحث والصور**: `GEMINI_API_KEY`, `GROQ_API_KEY`, `SAMBANOVA_API_KEY`, `NVIDIA_API_KEY`, `OPENROUTER_API_KEY`, `TAVILY_API_KEY`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`.
* **النشر والتسليم**: `ZERNIO_API_KEY`, `ZERNIO_ACCOUNT_ID`, `TIKTOK_PUBLISH_MODE`, `TIKTOK_PRIVACY_LEVEL`, `GOOGLE_SCRIPT_URL`, `GOOGLE_SECRET`, `DRIVE_FOLDER_ID`, `WORKER_DELIVER_URL`, `TIKTOK_WEBHOOK_SECRET`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`.