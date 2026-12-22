# Autonomous Council & Action Team
- **Project**: `1-web_search-browse_url-10-leads-csv-2-i`
- **Status**: `waiting_for_user`
- **Steps Executed**: `2/25`
- **Updated**: `2026-12-22T11:44:20Z`
- **Goal**: نفّذ مشروعاً تجارياً كاملاً دون توقف: 1) ابحث عبر web_search و browse_url عن 10 شركات حقيقية في مجال واحد واستخرج إيميلاتها ومواقعها الفعلية من صفحاتها واحفظها في leads.csv (يُمنع اختراع أي إيميل). 2) ابنِ صفحة هبوط احترافية (index.html) مع صورة مولّدة عبر generate_image وملف منتج حقيقي (Excel أو PDF) عبر run_python. 3) أرسل إيميلات عرض مخصصة عبر أداة send_outreach لـ 3 عملاء من القائمة، واحفظ رد Resend الحقيقي (نجاح أو خطأ مع الـ ID) داخل ملف outreach_log.md. لا تستدعِ finish إلا بعد حفظ كل هذه الملفات.

## Agreed Council Plan
إليك خطة التنفيذ المعتمدة من مجلس الإدارة:

1. **البحث والتحقق:** استخدم `web_search` و `browse_url` للبحث عن 10 شركات حقيقية في مجال واحد، وتحقق من مواقعها واستخرج برامجه وإيميلاتها الفعلية دون أي اختراع.
2. **حفظ العملاء:** احفظ البيانات التي تم التحقق منها مباشرة في ملف `leads.csv` بالصيغة المطلوبة.
3. **توليد الأصول البصرية:** استدعِ `generate_image` لإنشاء صورة احترافية مخصصة لصفحة الهبوط وحفظها محلياً.
4. **إنشاء ملف المنتج:** استدعِ `run_python` لتوليد ملف منتج حقيقي (PDF أو Excel) والتحقق من سلامته وفتحه.
5. **بناء صفحة الهبوط:** أنشئ صفحة الهبوط الكاملة والمتجاوبة في ملف `index.html` مستخدماً الصورة وملف المنتج المُجهزين.
6. **إرسال العروض:** استدعِ `send_outreach` لإرسال إيميلات عرض مخصصة لـ 3 عملاء تم استخراجهم من القائمة.
7. **توثيق النتائج:** سجّل ردود Resend الحقيقية (سواء نجاح أو خطأ مع الـ ID) في ملف `outreach_log.md`، ثم استدعِ `finish`.

## Execution History
- **1. `web_search`** (Gemini) — We need to search for 10 real companies in digital marketing / web development in Saudi Arabia or UAE, verify their real contact emails from
- **2. `web_search`** (Gemini) — Now let's search for more digital marketing agencies in Riyadh/UAE to get at least 10 real companies with verified emails and websites.

## Blocked — User Help Needed
- **Reason**: النموذج (Gemini) أصرّ على تكرار الأداة `web_search` رغم المنع.
- **Action Required**: أرسل `/team approve` مع توجيه واضح (مثلاً: احفظ النتيجة في ملف وانهِ المهمة).
