import os
import re
import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

# ================= إعدادات البيئة =================
PROMPT = os.getenv("APP_PROMPT", "Build a modern multi-file task manager web app with dark mode").strip()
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

BLOCKED_PREFIXES = (".github/", ".git/", "node_modules/", ".vercel/")


# ================= إشعارات تيليغرام =================
def notify(text: str):
    print(f"[LOG] {text}")
    if not TELEGRAM_TOKEN or not CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = json.dumps({"chat_id": CHAT_ID, "text": text[:3900], "disable_web_page_preview": True}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15):
            pass
    except Exception as e:
        print(f"[TELEGRAM_ERR] {e}")


# ================= محرك الاستدعاء الموحد مع Retry =================
def http_post_json(url: str, headers: dict, payload: dict, timeout: int = 75, retries: int = 2) -> dict:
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
        "temperature": 0.35,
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
            and not re.search(r"whisper|tts|guard|embed|moderation|audio|vision|rerank|reward|parse|cosmos", m["id"], re.I)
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
        "generationConfig": {"temperature": 0.35, "maxOutputTokens": 8192},
    }
    res = http_post_json(url, HEADERS_BASE, payload)
    return res["candidates"][0]["content"]["parts"][0]["text"]


# ================= تعريف الوكلاء المتاحين =================
def get_active_agents():
    agents = {}
    if KEYS["gemini"]:
        agents["Gemini (Auto Flash)"] = {"role": "Architecture, UI/UX & Full Project Structure", "fn": call_gemini}
    if KEYS["groq"]:
        m = pick_openai_model(
            "https://api.groq.com/openai/v1/models",
            KEYS["groq"],
            "llama-3.3-70b-versatile",
            (r"llama-4", r"qwen", r"llama-3\.3", r"deepseek", r"llama"),
        )
        agents[f"Groq ({m})"] = {
            "role": "Core Logic, JS/Python Modules & State Management",
            "fn": lambda s, u, mod=m: call_openai_compat("https://api.groq.com/openai/v1/chat/completions", KEYS["groq"], mod, s, u),
        }
    if KEYS["cf_token"] and KEYS["cf_account"]:
        agents["Cloudflare AI"] = {
            "role": "Fast Modular Full-Stack Implementation",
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
            "role": "Clean Modular CSS/HTML & Documentation",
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
        m = pick_openai_model(
            "https://integrate.api.nvidia.com/v1/models",
            KEYS["nvidia"],
            "meta/llama-3.3-70b-instruct",
            (r"llama-4", r"qwen", r"deepseek", r"llama-3\.3", r"mistral"),
        )
        agents[f"NVIDIA ({m.split('/')[-1]})"] = {
            "role": "Security, Bug Detection & Cross-File Review",
            "fn": lambda s, u, mod=m: call_openai_compat("https://integrate.api.nvidia.com/v1/chat/completions", KEYS["nvidia"], mod, s, u),
        }
    if KEYS["sambanova"]:
        m = pick_openai_model(
            "https://api.sambanova.ai/v1/models",
            KEYS["sambanova"],
            "Meta-Llama-3.3-70B-Instruct",
            (r"llama-4", r"qwen", r"deepseek", r"llama-3\.3", r"llama"),
        )
        agents[f"SambaNova ({m})"] = {
            "role": "Final Architect & Multi-File Synthesizer",
            "fn": lambda s, u, mod=m: call_openai_compat("https://api.sambanova.ai/v1/chat/completions", KEYS["sambanova"], mod, s, u),
        }
    return agents


# ================= استخراج وحفظ الملفات المتعددة =================
def parse_multifile_output(text: str) -> tuple[str, dict]:
    slug_match = re.search(r"=== PROJECT:\s*([a-zA-Z0-9_-]+)\s*===", text)
    slug = slug_match.group(1).lower() if slug_match else f"project-{int(time.time()) % 100000}"

    files = {}
    pattern = re.compile(r"=== FILE:\s*([^\n=]+?)\s*===\n(.*?)(?=\n=== FILE:|\n=== END FILE ===|\Z)", re.DOTALL)
    for m in pattern.finditer(text):
        rel_path = m.group(1).strip().lstrip("/\\").replace("\\", "/")
        content = m.group(2).strip()
        fence = re.match(r"^```[a-zA-Z0-9_-]*\n(.*?)```$", content, flags=re.DOTALL)
        if fence:
            content = fence.group(1).strip()
        if not rel_path or ".." in rel_path.split("/") or not content:
            continue
        if rel_path.startswith(BLOCKED_PREFIXES):
            continue
        files[rel_path] = content

    # شبكة أمان: إذا أرجع النموذج HTML عادياً دون وسوم FILE
    if not files and "<html" in text.lower():
        html_match = re.search(r"<!DOCTYPE html>.*?</html>", text, flags=re.IGNORECASE | re.DOTALL)
        if html_match:
            files["index.html"] = html_match.group(0).strip()

    # ضمان وجود صفحة دخول أساسية إذا لم يُنتج النموذج أي ملف ويب/خادم معروف
    entry_files = {"index.html", "index.htm", "package.json", "requirements.txt", "main.py", "app.py"}
    if files and not (set(files.keys()) & entry_files):
        file_list_html = "\n".join(f"<li><code>{k}</code></li>" for k in sorted(files.keys()))
        files["index.html"] = (
            "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            f"<title>{slug}</title></head><body><h1>{slug}</h1><ul>{file_list_html}</ul></body></html>"
        )

    return slug, files


def write_project_files(slug: str, files: dict) -> Path:
    project_dir = Path("projects") / slug
    project_dir.mkdir(parents=True, exist_ok=True)
    for rel_path, content in files.items():
        target = project_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return project_dir


# ================= التشغيل الرئيسي للمجلس متعدد الملفات =================
def main():
    agents = get_active_agents()
    if not agents:
        notify("❌ لا توجد أي مفاتيح API مفعلة في GitHub Secrets.")
        raise SystemExit(1)

    mode_label = "مجلس النماذج متعدد الملفات (Council)" if MODE == "council" else "البناء السريع متعدد الملفات (Fast)"
    notify(f"🚀 بدأ العمل بوضع: {mode_label}\n📝 الطلب: {PROMPT[:120]}\n🤖 الوكلاء المتاحون: {len(agents)}")

    all_names = list(agents.keys())
    if MODE == "fast":
        builder_names = all_names[:2]
    else:
        preferred = [n for n in all_names if not n.startswith(("SambaNova", "NVIDIA"))]
        builder_names = preferred if preferred else all_names

    # --- الجولة 1: البناء المتوازي لمشاريع متعددة الملفات ---
    build_sys = (
        "You are a senior software engineer. Build a COMPLETE, modular, multi-file project (not a single monolithic file unless trivial). "
        "Create all necessary folders and files (e.g., index.html, css/style.css, js/app.js, js/storage.js, README.md, or Python/Node files as needed). "
        "Output ONLY using this exact format:\n"
        "=== PROJECT: short-kebab-name ===\n"
        "=== FILE: index.html ===\n"
        "<code here>\n"
        "=== END FILE ===\n"
        "=== FILE: css/style.css ===\n"
        "<code here>\n"
        "=== END FILE ===\n"
        "Ensure all relative paths, imports, and IDs match across files. "
        "Never output files under .github/, .git/, .vercel/, or node_modules/. For web/demo requests, always include a root index.html."
    )

    drafts = {}

    def run_builder(name):
        t0 = time.time()
        role = agents[name]["role"]
        out = agents[name]["fn"](build_sys, f"Strength: {role}\nProject Request: {PROMPT}")
        slug, files = parse_multifile_output(out)
        if not files:
            raise RuntimeError("No valid files parsed")
        return name, slug, files, out, round(time.time() - t0, 1)

    with ThreadPoolExecutor(max_workers=len(builder_names)) as ex:
        futures = {ex.submit(run_builder, n): n for n in builder_names}
        for f in as_completed(futures):
            name = futures[f]
            try:
                _, slug, files, raw, secs = f.result()
                drafts[name] = {"slug": slug, "files": files, "raw": raw}
                notify(f"✅ [{name}] بنى مشروعاً من {len(files)} ملفات في {secs} ثانية.")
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
                    _, slug, files, raw, secs = f.result()
                    drafts[name] = {"slug": slug, "files": files, "raw": raw}
                    notify(f"✅ [{name}] (احتياطي) بنى مشروعاً من {len(files)} ملفات في {secs} ثانية.")
                except Exception as e:
                    notify(f"⚠️ [{name}] فشل ({e}).")

    if not drafts:
        notify("❌ فشلت جميع النماذج في الجولة الأولى.")
        raise SystemExit(1)

    # --- الجولة 2: النقد المتبادل ---
    critiques = []
    if MODE == "council":
        critics = [n for n in all_names if n.startswith(("NVIDIA", "Gemini", "SambaNova"))][:3]
        preview = ""
        for idx, (b_name, d) in enumerate(drafts.items(), 1):
            file_list = ", ".join(d["files"].keys())
            preview += f"\n--- DRAFT {idx} ({b_name}) | Files: {file_list} ---\n{d['raw'][:4500]}\n"

        critique_sys = (
            "You are a senior architect & QA reviewer. Review these multi-file project drafts. "
            "List concisely: 1) Broken imports/paths between files, 2) JS/logic bugs, 3) Best architecture & files to combine. Max 130 words."
        )

        with ThreadPoolExecutor(max_workers=max(1, len(critics))) as ex:
            futures = {ex.submit(agents[c]["fn"], critique_sys, f"Request: {PROMPT}\n{preview}"): c for c in critics}
            for f in as_completed(futures):
                c_name = futures[f]
                try:
                    critiques.append(f"[{c_name}]:\n{f.result()}")
                except Exception as e:
                    notify(f"⚠️ الناقد [{c_name}] تعثر ({e}) — تم التجاوز.")

        notify(f"⚔️ انتهت جولة النقد المتبادل ({len(critiques)} تقارير مراجعة).")

    # --- الجولة 3: الحَكَم والدمج النهائي متعدد الملفات ---
    judge_priority = ("Gemini", "Cloudflare", "SambaNova", "NVIDIA", "Groq", "OpenRouter")
    judge_order = sorted(
        all_names,
        key=lambda n: next((i for i, p in enumerate(judge_priority) if n.startswith(p)), 99),
    )

    final_slug = ""
    final_files = {}
    judge_used = ""

    if len(drafts) == 1 and not critiques:
        only = next(iter(drafts.items()))
        judge_used, final_slug, final_files = only[0], only[1]["slug"], only[1]["files"]
    else:
        synth_sys = (
            "You are the Lead Architect & Final Judge. Combine the best files, clean modular structure, and features from all drafts, "
            "fixing every bug or broken path mentioned in the critiques. Output the COMPLETE multi-file project using ONLY:\n"
            "=== PROJECT: short-kebab-name ===\n"
            "=== FILE: path/to/file ===\n"
            "<complete file content>\n"
            "=== END FILE ==="
        )
        synth_user = f"Project Request: {PROMPT}\n\n"
        for b_name, d in drafts.items():
            synth_user += f"=== DRAFT ({b_name}) ===\n{d['raw'][:5500]}\n\n"
        if critiques:
            synth_user += "=== CRITIQUES ===\n" + "\n\n".join(critiques)

        for j_name in judge_order:
            try:
                raw_final = agents[j_name]["fn"](synth_sys, synth_user)
                slug, files = parse_multifile_output(raw_final)
                if files:
                    final_slug, final_files, judge_used = slug, files, j_name
                    notify(f"⚖️ الحَكَم [{j_name}] أتمّ الدمج النهائي ({len(files)} ملفات).")
                    break
            except Exception as e:
                notify(f"⚠️ الحَكَم [{j_name}] فشل ({e}) — جاري التحويل للحَكَم البديل...")

        if not final_files:
            best_name, best_d = max(drafts.items(), key=lambda kv: len(kv[1]["files"]))
            judge_used, final_slug, final_files = best_name, best_d["slug"], best_d["files"]
            notify(f"🛡️ تم اعتماد أفضل مشروع ناجح من [{judge_used}] ({len(final_files)} ملفات).")

    # --- حفظ المشروع بالكامل في مجلد مستقل ---
    write_project_files(final_slug, final_files)
    file_tree = "\n".join(f"- `{p}`" for p in sorted(final_files.keys()))

    has_index = "index.html" in final_files
    pages_line = f"\n🌐 رابط GitHub Pages (خلال دقيقة): https://haithem-feb.github.io/haithem-agents/projects/{final_slug}/" if has_index else ""
    repo_line = f"📁 الملفات في GitHub: https://github.com/haithem-feb/haithem-agents/tree/main/projects/{final_slug}"

    notify(
        f"🎉 **اكتمل بناء المشروع متعدد الملفات!**\n"
        f"⚖️ الحَكَم: {judge_used}\n"
        f"📂 المجلد: `projects/{final_slug}/` ({len(final_files)} ملفات)\n"
        f"{file_tree}\n\n"
        f"{repo_line}{pages_line}"
    )


if __name__ == "__main__":
    main()
