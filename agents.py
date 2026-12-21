import os
import json
import urllib.request
from datetime import datetime

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
USER_PROMPT = os.environ["USER_PROMPT"]
GITHUB_REPO = os.environ["GITHUB_REPOSITORY"]

def send_telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    data = json.dumps({"chat_id": CHAT_ID, "text": text}).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req)
    except Exception as e:
        print("Telegram error:", e)

def call_gemini(system_prompt, user_content, json_mode=False):
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_content}]}],
    }
    if json_mode:
        payload["generationConfig"] = {"responseMimeType": "application/json"}

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY,
        },
    )
    with urllib.request.urlopen(req) as res:
        result = json.loads(res.read().decode("utf-8"))
        return result["candidates"][0]["content"]["parts"][0]["text"]

def main():
    send_telegram(f"🚀 بدأ فريق الوكلاء العمل السحابي على طلبك:\n{USER_PROMPT}")

    # 1. وكيل التخطيط (Architect)
    send_telegram("🧠 [1/3] وكيل التخطيط يضع هندسة التطبيق...")
    plan = call_gemini(
        "أنت مهندس برمجيات (Architect). اكتب خطة تقنية مختصرة وواضحة لبناء التطبيق المطلوب كملفات ويب نظيفة (HTML, CSS, JS) مع تحديد أسماء الملفات ووظيفة كل ملف.",
        USER_PROMPT,
    )

    # 2. وكيل البرمجة (Coder)
    send_telegram("💻 [2/3] وكيل البرمجة يكتب الكود الكامل...")
    raw_code = call_gemini(
        'أنت مبرمج محترف (Coder). بناءً على الخطة، اكتب الكود الكامل والجاهز للتشغيل. أرجع النتيجة بصيغة JSON فقط بهذا الشكل: {"files": [{"name": "index.html", "content": "..."}, {"name": "style.css", "content": "..."}, {"name": "app.js", "content": "..."}]}',
        f"الطلب الأصلي: {USER_PROMPT}\n\nالخطة:\n{plan}",
        json_mode=True,
    )

    # 3. وكيل المراجعة (Reviewer)
    send_telegram("🔍 [3/3] وكيل المراجعة يفحص الكود ويصلح الأخطاء...")
    reviewed_json = call_gemini(
        'أنت مراجع كود (Reviewer). راجع الملفات التالية وأصلح أي أخطاء برمجية أو نواقص وتأكد من ربط HTML بـ CSS وJS بشكل صحيح. أرجع النتيجة بصيغة JSON فقط بنفس الهيكل: {"files": [{"name": "...", "content": "..."}]}',
        raw_code,
        json_mode=True,
    )

    files_data = json.loads(reviewed_json)["files"]
    folder_name = "builds/app_" + datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    os.makedirs(folder_name, exist_ok=True)

    saved_names = []
    for f in files_data:
        path = os.path.join(folder_name, f["name"])
        with open(path, "w", encoding="utf-8") as fp:
            fp.write(f["content"])
        saved_names.append(f["name"])

    owner, repo = GITHUB_REPO.split("/")
    repo_url = f"https://github.com/{GITHUB_REPO}/tree/main/{folder_name}"
    live_url = f"https://{owner}.github.io/{repo}/{folder_name}/"

    send_telegram(
        f"✅ اكتمل بناء التطبيق بنجاح!\n\n"
        f"📁 الملفات: {', '.join(saved_names)}\n"
        f"🌐 الرابط الحي (يجهز خلال 30 ثانية):\n{live_url}\n\n"
        f"💻 الكود على GitHub:\n{repo_url}"
    )

if __name__ == "__main__":
    main()
