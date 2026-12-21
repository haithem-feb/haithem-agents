import os
import re
import json
import urllib.request
from datetime import datetime

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
CHAT_ID = os.environ["CHAT_ID"]
USER_PROMPT = os.environ["USER_PROMPT"]
GITHUB_REPO = os.environ["GITHUB_REPOSITORY"]


def send_telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    data = json.dumps({"chat_id": CHAT_ID, "text": text}).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=20)
    except Exception as e:
        print("Telegram error:", e)


def clean_text(text):
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def extract_json(text):
    text = clean_text(text)
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if match:
        text = match.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            text = text[start : end + 1]
    return json.loads(text)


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
    with urllib.request.urlopen(req, timeout=90) as res:
        result = json.loads(res.read().decode("utf-8"))
        return result["candidates"][0]["content"]["parts"][0]["text"]


def call_openai_compatible(url, api_key, model, system_prompt, user_content, json_mode=False, extra_headers=None):
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    if extra_headers:
        headers.update(extra_headers)

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=90) as res:
        result = json.loads(res.read().decode("utf-8"))
        return clean_text(result["choices"][0]["message"]["content"])


def get_groq_model():
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/models",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        data = json.loads(res.read().decode("utf-8"))
    models = [
        m["id"]
        for m in data.get("data", [])
        if not re.search(r"whisper|tts|guard|embed|moderation", m["id"], re.I)
    ]
    for pattern in [r"qwen", r"llama-4", r"llama-3\.3", r"deepseek"]:
        for m in models:
            if re.search(pattern, m, re.I):
                return m
    return models[0]


def call_github_models(system_prompt, user_content):
    return call_openai_compatible(
        "https://models.github.ai/inference/chat/completions",
        GITHUB_TOKEN,
        "openai/gpt-4o-mini",
        system_prompt,
        user_content,
    )


def call_openrouter(model, system_prompt, user_content):
    return call_openai_compatible(
        "https://openrouter.ai/api/v1/chat/completions",
        OPENROUTER_API_KEY,
        model,
        system_prompt,
        user_content,
        extra_headers={
            "HTTP-Referer": f"https://github.com/{GITHUB_REPO}",
            "X-Title": "Haithem Multi-Agent",
        },
    )


def call_groq(system_prompt, user_content, json_mode=False):
    model = get_groq_model()
    return call_openai_compatible(
        "https://api.groq.com/openai/v1/chat/completions",
        GROQ_API_KEY,
        model,
        system_prompt,
        user_content,
        json_mode=json_mode,
    )


def run_agent(primary_fn, fallback_fn, label):
    try:
        return primary_fn(), label
    except Exception as e:
        print(f"{label} failed ({e}), switching to fallback...")
        return fallback_fn(), f"{label} ↩️ Gemini"


def main():
    send_telegram(f"🚀 انطلق فريق الـ 5 وكلاء الهجين للعمل على طلبك:\n{USER_PROMPT}")

    # 1. مدير المنتج (ChatGPT عبر GitHub Models)
    send_telegram("📋 [1/5] مدير المنتج (ChatGPT) يحدد الميزات والمتطلبات...")
    pm_sys = "أنت مدير منتج (Product Manager). حوّل فكرة المستخدم إلى وثيقة متطلبات مختصرة وواضحة: الهدف، الميزات الأساسية (MVP)، وحالات الاستخدام."
    pm_specs, _ = run_agent(
        lambda: call_github_models(pm_sys, USER_PROMPT),
        lambda: call_gemini(pm_sys, USER_PROMPT),
        "ChatGPT",
    )

    # 2. مصمم الواجهات (DeepSeek عبر OpenRouter)
    send_telegram("🎨 [2/5] مصمم الواجهات (DeepSeek) يضع نظام الألوان والتصميم...")
    ux_sys = "أنت مصمم واجهات محترف (UI/UX Designer). بناءً على متطلبات المنتج، حدد لوحة الألوان (Hex codes)، الخطوط، تخطيط الصفحة (Layout)، وتجربة المستخدم المتجاوبة مع الهاتف (Mobile-first) بشكل مختصر ودقيق."
    ux_in = f"الطلب: {USER_PROMPT}\n\nمتطلبات المنتج:\n{pm_specs}"
    design_specs, _ = run_agent(
        lambda: call_openrouter("deepseek/deepseek-r1:free", ux_sys, ux_in),
        lambda: call_gemini(ux_sys, ux_in),
        "DeepSeek",
    )

    # 3. المبرمج الرئيسي (Gemini)
    send_telegram("💻 [3/5] المبرمج الرئيسي (Gemini) يبني الكود الكامل...")
    code_sys = 'أنت مبرمج واجهات محترف (Lead Developer). اكتب الكود الكامل والجاهز للتشغيل (HTML, CSS, JS) مطبّقاً متطلبات المنتج وتصميم الواجهات بدقة. أرجع النتيجة بصيغة JSON فقط بهذا الشكل: {"files": [{"name": "index.html", "content": "..."}, {"name": "style.css", "content": "..."}, {"name": "app.js", "content": "..."}]}'
    code_in = f"الطلب: {USER_PROMPT}\n\nمتطلبات المنتج:\n{pm_specs}\n\nالتصميم:\n{design_specs}"
    raw_code, _ = run_agent(
        lambda: call_gemini(code_sys, code_in, json_mode=True),
        lambda: call_groq(code_sys, code_in, json_mode=True),
        "Gemini",
    )

    # 4. وكيل الفحص والأمان (Qwen عبر Groq)
    send_telegram("🛡️ [4/5] وكيل الفحص والأمان (Qwen/Groq) يراجع الكود ويصلح الأخطاء...")
    qa_sys = 'أنت مهندس جودة وأمان (QA & Security Reviewer). راجع الملفات التالية، أصلح أي أخطاء برمجية أو ثغرات، وتأكد من ربط HTML بـ CSS وJS بشكل سليم وتجاوب التصميم مع الهاتف. أرجع النتيجة بصيغة JSON فقط بنفس الهيكل: {"files": [{"name": "...", "content": "..."}]}'
    reviewed_raw, _ = run_agent(
        lambda: call_groq(qa_sys, raw_code, json_mode=True),
        lambda: call_gemini(qa_sys, raw_code, json_mode=True),
        "Groq/Qwen",
    )

    try:
        files_data = extract_json(reviewed_raw)["files"]
    except Exception:
        files_data = extract_json(raw_code)["files"]

    # 5. وكيل التسويق والتوثيق (Mistral/Llama عبر OpenRouter)
    send_telegram("📢 [5/5] وكيل التسويق (Llama/Mistral) يجهّز التوثيق وملخص الإطلاق...")
    mkt_sys = "أنت خبير تسويق وتوثيق برمجي (Growth & Docs). اكتب ملخصاً احترافياً ومختصراً بالعربية (في 4 أسطر كحد أقصى) يشرح قيمة التطبيق وأفضل طريقة لعرضه أو تطويره لاحقاً."
    mkt_in = f"الطلب: {USER_PROMPT}\n\nالمتطلبات:\n{pm_specs}"
    marketing_summary, _ = run_agent(
        lambda: call_openrouter("meta-llama/llama-3.3-70b-instruct:free", mkt_sys, mkt_in),
        lambda: call_gemini(mkt_sys, mkt_in),
        "Llama/OpenRouter",
    )

    folder_name = "builds/app_" + datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    os.makedirs(folder_name, exist_ok=True)

    saved_names = []
    for f in files_data:
        path = os.path.join(folder_name, f["name"])
        with open(path, "w", encoding="utf-8") as fp:
            fp.write(f["content"])
        saved_names.append(f["name"])

    readme_path = os.path.join(folder_name, "README.md")
    with open(readme_path, "w", encoding="utf-8") as fp:
        fp.write(f"# {USER_PROMPT}\n\n## ملخص المشروع\n{marketing_summary}\n\n## المتطلبات\n{pm_specs}\n\n## التصميم\n{design_specs}\n")
    saved_names.append("README.md")

    owner, repo = GITHUB_REPO.split("/")
    repo_url = f"https://github.com/{GITHUB_REPO}/tree/main/{folder_name}"
    live_url = f"https://{owner}.github.io/{repo}/{folder_name}/"

    send_telegram(
        f"✅ أنجز فريق الـ 5 وكلاء الهجين التطبيق بنجاح!\n\n"
        f"📢 ملاحظة وكيل التسويق:\n{marketing_summary}\n\n"
        f"📁 الملفات: {', '.join(saved_names)}\n"
        f"🌐 الرابط الحي (يجهز خلال 30 ثانية):\n{live_url}\n\n"
        f"💻 الكود على GitHub:\n{repo_url}"
    )


if __name__ == "__main__":
    main()
