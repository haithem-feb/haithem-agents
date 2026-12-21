import os
import re
import json
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

# ================= إعدادات البيئة =================
PROMPT = os.getenv("APP_PROMPT", "Build a modern interactive task manager app with dark mode and Arabic/English support").strip()
MODE = os.getenv("BUILD_MODE", "council").strip().lower()  # fast | council
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()

KEYS = {
    "groq": os.getenv("GROQ_API_KEY", "").strip(),
    "openrouter": os.getenv("OPENROUTER_API_KEY", "").strip(),
    "gemini": os.getenv("GEMINI_API_KEY", "").strip(),
    "sambanova": os.getenv("SAMBANOVA_API_KEY", "").strip(),
    "nvidia": os.getenv("NVIDIA_API_KEY", "").strip(),
    "cf_token": os.getenv("CLOUDFLARE_API_TOKEN", "").strip(),
    "cf_account": os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip(),
}

HEADERS_BASE = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}


# ================= إشعارات تيليغرام =================
def notify(text: str):
    print(f"[LOG] {text}")
    if not TELEGRAM_TOKEN or not CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = json.dumps({"chat_id": CHAT_ID, "text": text, "disable_web_page_preview": True}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15):
            pass
    except Exception as e:
        print(f"[TELEGRAM_ERR] {e}")


# ================= محرك الاستدعاء الموحد مع Retry =================
def http_post_json(url: str, headers: dict, payload: dict, timeout: int = 65, retries: int = 2) -> dict:
    data = json.dumps(payload).encode("utf-8")
    last_err = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as res:
                raw = res.read().decode("utf-8", errors="ignore").strip()
                if not raw:
                    raise ValueError("Empty response body")
                return json.loads(raw)
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            if e.code in (429, 503, 502, 504) and attempt < retries:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError(last_err)
        except Exception as e:
            last_err = str(e)
            if attempt < retries:
                time.sleep(2)
                continue
            raise RuntimeError(last_err)
    raise RuntimeError(last_err or "Unknown error")


def call_openai_compat(url: str, api_key: str, model: str, system_prompt: str, user_prompt: str, extra_headers=None) -> str:
    headers = dict(HEADERS_BASE)
    headers["Authorization"] = f"Bearer {api_key}"
    if extra_headers:
        headers.update(extra_headers)
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.4,
        "max_tokens": 8000,
    }
    res = http_post_json(url, headers, payload)
    return res["choices"][0]["message"]["content"]


# ================= الاكتشاف التلقائي للنماذج النشطة =================
def pick_openai_model(models_url: str, api_key: str, fallback: str, preferred_patterns: tuple) -> str:
    try:
        req = urllib.request.Request(
            models_url,
            headers={"Authorization": f"Bearer {api_key}", "User-Agent": HEADERS_BASE["User-Agent"]},
        )
        with urllib.request.urlopen(req, timeout=15) as res:
            data = json.loads(res.read().decode("utf-8", errors="ignore"))
        models = [
            m["id"]
            for m in data.get("data", [])
            if m.get("id")
            and not re.search(r"whisper|tts|guard|embed|moderation|audio|vision|rerank|reward|parse|cosmos|nemotron-parse", m["id"], re.I)
        ]
        for pattern in preferred_patterns:
            for m in models:
                if re.search(pattern, m, re.I):
                    return m
        if models:
            return models[0]
    except Exception:
        pass
    return fallback


def pick_gemini_model() -> str:
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={KEYS['gemini']}"
        req = urllib.request.Request(url, headers={"User-Agent": HEADERS_BASE["User-Agent"]})
        with urllib.request.urlopen(req, timeout=15) as res:
            data = json.loads(res.read().decode("utf-8", errors="ignore"))
        candidates = [
            m["name"]
            for m in data.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
            and re.search(r"flash", m.get("name", ""), re.I)
            and not re.search(r"tts|image|audio|embedding|robotics|computer-use|live", m.get("name", ""), re.I)
        ]
        for preferred in ("models/gemini-3.5-flash-lite", "models/gemini-3.5-flash", "models/gemini-3.0-flash"):
            if preferred in candidates:
                return preferred
        if candidates:
            return sorted(candidates, reverse=True)[0]
    except Exception:
        pass
    return "models/gemini-3.5-flash-lite"


def call_gemini(system_prompt: str, user_prompt: str) -> str:
    model_name = pick_gemini_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={KEYS['gemini']}"
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 8192},
    }
    res = http_post_json(url, HEADERS_BASE, payload)
    return res["candidates"][0]["content"]["parts"][0]["text"]


# ================= تعريف الوكلاء المتاحين =================
def get_active_agents():
    agents = {}

    if KEYS["gemini"]:
        agents["Gemini (Auto Flash)"] = {
            "role": "UI/UX Design, Colors & Copywriting",
            "fn": call_gemini,
        }

    if KEYS["groq"]:
        groq_model = pick_openai_model(
            "https://api.groq.com/openai/v1/models",
            KEYS["groq"],
            "llama-3.3-70b-versatile",
            (r"llama-4", r"qwen", r"llama-3\.3", r"deepseek", r"llama"),
        )
        agents[f"Groq ({groq_model})"] = {
            "role": "Logic, Interactivity & localStorage",
            "fn": lambda s, u, m=groq_model: call_openai_compat(
                "https://api.groq.com/openai/v1/chat/completions",
                KEYS["groq"],
                m,
                s,
                u,
            ),
        }

    if KEYS["cf_token"] and KEYS["cf_account"]:
        agents["Cloudflare AI"] = {
            "role": "Lightweight Fast Architecture",
            "fn": lambda s, u: call_openai_compat(
                f"https://api.cloudflare.com/client/v4/accounts/{KEYS['cf_account']}/ai/v1/chat/completions",
                KEYS["cf_token"],
                "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
                s,
                u,
            ),
        }

    if KEYS["openrouter"]:
        agents["OpenRouter (Auto Free)"] = {
            "role": "Clean HTML/CSS Structure & Responsiveness",
            "fn": lambda s, u: call_openai_compat(
                "https://openrouter.ai/api/v1/chat/completions",
                KEYS["openrouter"],
                "openrouter/free",
                s,
                u,
                {"HTTP-Referer": "https://github.com/haithem-feb/haithem-agents", "X-Title": "Haithem AI Council"},
            ),
        }

    if KEYS["nvidia"]:
        nv_model = pick_openai_model(
            "https://integrate.api.nvidia.com/v1/models",
            KEYS["nvidia"],
            "meta/llama-3.3-70b-instruct",
            (r"llama-4", r"qwen.*coder", r"qwen", r"deepseek", r"llama-3\.3", r"mistral"),
        )
        agents[f"NVIDIA ({nv_model.split('/')[-1]})"] = {
            "role": "Security, Bug Detection & Code Review",
            "fn": lambda s, u, m=nv_model: call_openai_compat(
                "https://integrate.api.nvidia.com/v1/chat/completions",
                KEYS["nvidia"],
                m,
                s,
                u,
            ),
        }

    if KEYS["sambanova"]:
        sb_model = pick_openai_model(
            "https://api.sambanova.ai/v1/models",
            KEYS["sambanova"],
            "Meta-Llama-3.3-70B-Instruct",
            (r"llama-4", r"qwen", r"deepseek", r"llama-3\.3", r"llama"),
        )
        agents[f"SambaNova ({sb_model})"] = {
            "role": "Final Judge & Synthesizer",
            "fn": lambda s, u, m=sb_model: call_openai_compat(
                "https://api.sambanova.ai/v1/chat/completions",
                KEYS["sambanova"],
                m,
                s,
                u,
            ),
        }

    return agents


# ================= استخراج وفحص HTML برمجياً =================
def extract_html(text: str) -> str:
    if not text:
        return ""
    match = re.search(r"<!DOCTYPE html>.*?</html>", text, flags=re.IGNORECASE | re.DOTALL)
    if match:
        return match.group(0).strip()
    match = re.search(r"<html.*?</html>", text, flags=re.IGNORECASE | re.DOTALL)
    if match:
        return "<!DOCTYPE html>\n" + match.group(0).strip()
    return text.strip()


def static_validate(html: str) -> list:
    issues = []
    lower = html.lower()
    if "<html" not in lower or "</html>" not in lower:
        issues.append("ملف HTML مقطوع أو يفتقد وسم الإغلاق </html>")
    if "viewport" not in lower:
        issues.append("يفتقد وسم meta viewport للتجاوب مع الهاتف")
    if "<script" in lower and "</script>" not in lower:
        issues.append("وسم <script> غير مغلق")
    if len(html) < 400:
        issues.append("الكود قصير جداً وقد يكون غير مكتمل")
    return issues


# ================= التشغيل الرئيسي للمجلس =================
def main():
    agents = get_active_agents()
    if not agents:
        notify("❌ لا توجد أي مفاتيح API مفعلة في GitHub Secrets.")
        raise SystemExit(1)

    mode_label = "مجلس النماذج الكامل (Council)" if MODE == "council" else "البناء السريع (Fast)"
    notify(f"🚀 بدأ العمل بوضع: {mode_label}\n📝 الطلب: {PROMPT[:120]}\n🤖 الوكلاء المتاحون: {len(agents)}")

    all_names = list(agents.keys())
    if MODE == "fast":
        builder_names = all_names[:2]
    else:
        preferred_builders = [n for n in all_names if not n.startswith(("SambaNova", "NVIDIA"))]
        builder_names = preferred_builders if preferred_builders else all_names

    # --- الجولة 1: البناء المتوازي ---
    build_sys = (
        "You are an expert frontend engineer. Build a complete, single-file production web app (HTML + CSS + JS in one index.html). "
        "Use modern responsive CSS, clean UI, working JavaScript logic with localStorage where appropriate, and RTL support if Arabic is requested. "
        "Return ONLY raw HTML starting with <!DOCTYPE html> and ending with </html>. No markdown fences or explanations."
    )

    drafts = {}

    def run_builder(name):
        t0 = time.time()
        role = agents[name]["role"]
        user_msg = f"Focus especially on your strength ({role}).\nUser Request: {PROMPT}"
        out = agents[name]["fn"](build_sys, user_msg)
        html = extract_html(out)
        if len(html) < 300:
            raise RuntimeError("Output too short / invalid HTML")
        return name, html, round(time.time() - t0, 1)

    with ThreadPoolExecutor(max_workers=len(builder_names)) as ex:
        futures = {ex.submit(run_builder, n): n for n in builder_names}
        for f in as_completed(futures):
            name = futures[f]
            try:
                _, html, secs = f.result()
                drafts[name] = html
                notify(f"✅ [{name}] أنهى مسودته في {secs} ثانية.")
            except Exception as e:
                notify(f"⚠️ [{name}] فشل ({e}) — تم استبعاده والبقية مستمرون.")

    # شبكة أمان: إذا فشل البناة المختارون، جرّب بقية الوكلاء المتاحين
    if not drafts and len(builder_names) < len(all_names):
        backup_builders = [n for n in all_names if n not in builder_names]
        notify(f"🔄 جاري التحويل التلقائي للوكلاء الاحتياطيين ({len(backup_builders)})...")
        with ThreadPoolExecutor(max_workers=len(backup_builders)) as ex:
            futures = {ex.submit(run_builder, n): n for n in backup_builders}
            for f in as_completed(futures):
                name = futures[f]
                try:
                    _, html, secs = f.result()
                    drafts[name] = html
                    notify(f"✅ [{name}] (احتياطي) أنهى مسودته في {secs} ثانية.")
                except Exception as e:
                    notify(f"⚠️ [{name}] فشل ({e}).")

    if not drafts:
        notify("❌ فشلت جميع النماذج في الجولة الأولى. تحقق من المفاتيح أو الحدود المجانية.")
        raise SystemExit(1)

    # --- الجولة 2: النقد المتبادل ---
    critiques = []
    if MODE == "council":
        critics = [n for n in all_names if n.startswith(("NVIDIA", "Gemini", "SambaNova"))][:3]
        combined_preview = ""
        for idx, (b_name, code) in enumerate(drafts.items(), 1):
            combined_preview += f"\n--- DRAFT {idx} by {b_name} ---\n{code[:4500]}\n"

        critique_sys = (
            "You are a senior code & UX reviewer. Review the provided HTML app drafts for the user's request. "
            "List concisely: 1) JS bugs or broken buttons, 2) UI/Responsive flaws, 3) Best parts to keep from each draft. Max 120 words."
        )

        def run_critic(name):
            return name, agents[name]["fn"](critique_sys, f"Request: {PROMPT}\n{combined_preview}")

        with ThreadPoolExecutor(max_workers=max(1, len(critics))) as ex:
            futures = {ex.submit(run_critic, c): c for c in critics}
            for f in as_completed(futures):
                c_name = futures[f]
                try:
                    _, review = f.result()
                    critiques.append(f"[{c_name}]:\n{review}")
                except Exception as e:
                    notify(f"⚠️ الناقد [{c_name}] تعثر ({e}) — تم التجاوز.")

        notify(f"⚔️ انتهت جولة النقد المتبادل ({len(critiques)} تقارير مراجعة).")

    # --- الجولة 3: الحَكَم والدمج النهائي (البدء بالأسرع والأعلى سعة) ---
    final_html = ""
    judge_priority = ("Gemini", "Cloudflare", "SambaNova", "NVIDIA", "Groq", "OpenRouter")
    judge_order = sorted(
        all_names,
        key=lambda n: next((i for i, p in enumerate(judge_priority) if n.startswith(p)), 99),
    )

    if len(drafts) == 1 and not critiques:
        final_html = next(iter(drafts.values()))
        judge_used = next(iter(drafts.keys()))
    else:
        synth_sys = (
            "You are the Lead Architect & Final Judge. Combine the best UI, cleanest code, and working features from all drafts, "
            "and fix every single bug mentioned in the critiques. Output ONLY the final complete single-file HTML starting with <!DOCTYPE html> and ending with </html>."
        )
        synth_user = f"User Request: {PROMPT}\n\n"
        for b_name, code in drafts.items():
            synth_user += f"=== DRAFT ({b_name}) ===\n{code[:5500]}\n\n"
        if critiques:
            synth_user += "=== CRITIQUES ===\n" + "\n\n".join(critiques)

        judge_used = "Fallback Best Draft"
        for j_name in judge_order:
            try:
                raw_final = agents[j_name]["fn"](synth_sys, synth_user)
                candidate = extract_html(raw_final)
                if len(candidate) >= 400 and "</html>" in candidate.lower():
                    final_html = candidate
                    judge_used = j_name
                    notify(f"⚖️ الحَكَم [{j_name}] أتمّ الدمج النهائي بنجاح.")
                    break
            except Exception as e:
                notify(f"⚠️ الحَكَم [{j_name}] فشل ({e}) — جاري التحويل للحَكَم البديل...")

        if not final_html:
            judge_used, final_html = max(drafts.items(), key=lambda kv: len(kv[1]))
            notify(f"🛡️ تم اعتماد أفضل مسودة ناجحة من [{judge_used}] كنسخة نهائية.")

    # --- الفحص البرمجي المحلي وحفظ الملفات ---
    issues = static_validate(final_html)
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(final_html)

    readme = (
        f"# Multi-Agent AI Council Build\n\n"
        f"- **Prompt:** {PROMPT}\n"
        f"- **Mode:** `{MODE}`\n"
        f"- **Successful Builders:** {', '.join(drafts.keys())}\n"
        f"- **Critics:** {len(critiques)}\n"
        f"- **Final Judge:** {judge_used}\n"
        f"- **Static Check:** {'Passed' if not issues else '; '.join(issues)}\n"
    )
    with open("README.md", "w", encoding="utf-8") as f:
        f.write(readme)

    status_note = "✅ الفحص البرمجي سليم." if not issues else f"⚠️ ملاحظات فحص: {', '.join(issues)}"
    notify(
        f"🎉 اكتمل البناء وجاري النشر على GitHub Pages!\n"
        f"⚖️ الحَكَم: {judge_used}\n"
        f"{status_note}\n"
        f"🔗 الرابط (خلال دقيقة): https://haithem-feb.github.io/haithem-agents/"
    )


if __name__ == "__main__":
    main()
