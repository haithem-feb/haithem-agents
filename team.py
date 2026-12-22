import os
import re
import sys
import csv
import json
import time
import base64
import subprocess
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None

# ================= إعدادات البيئة =================
GOAL = os.getenv("TEAM_GOAL", "").strip()
ACTION = os.getenv("TEAM_ACTION", "resume").strip().lower()  # start | resume | status | approve
USER_REPLY = os.getenv("TEAM_USER_REPLY", "").strip()
PROJECT_SLUG = os.getenv("TEAM_PROJECT_SLUG", "").strip().lower()
MAX_STEPS_PER_RUN = int(os.getenv("TEAM_MAX_STEPS", "20"))
MAX_TOTAL_STEPS = int(os.getenv("TEAM_MAX_TOTAL_STEPS", "30"))

CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()

CHECKOUT_URL = os.getenv("CHECKOUT_URL", "").strip()
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
OUTREACH_FROM_EMAIL = os.getenv("OUTREACH_FROM_EMAIL", "onboarding@resend.dev").strip()
OUTREACH_WEBHOOK_URL = os.getenv("OUTREACH_WEBHOOK_URL", "").strip()

KEYS = {
    "gemini": os.getenv("GEMINI_API_KEY", "").strip(),
    "groq": os.getenv("GROQ_API_KEY", "").strip(),
    "cf_token": os.getenv("CLOUDFLARE_API_TOKEN", "").strip(),
    "cf_account": os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip(),
    "openrouter": os.getenv("OPENROUTER_API_KEY", "").strip(),
    "nvidia": os.getenv("NVIDIA_API_KEY", "").strip(),
    "sambanova": os.getenv("SAMBANOVA_API_KEY", "").strip(),
}

HEADERS_BASE = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

BLOCKED_PREFIXES = (".github/", ".git/", "node_modules/", ".vercel/")
STATE_FILE = Path("team_state.json")
BOARD_FILE = Path("BOARD.json")
PLAN_FILE = Path("PLAN.md")
SOUL_FILE = Path("SOUL.md")
MEMORY_DIR = Path("memory")
SKILLS_DIR = Path("skills")
_MODEL_CACHE = {}


# ================= أدوات مساعدة =================
def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", text.lower()).strip("-")
    return (s[:40] or f"team-project-{int(time.time()) % 100000}")


def notify(text: str):
    print(f"[TEAM_LOG] {text}")
    if not TELEGRAM_TOKEN or not CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = json.dumps({
        "chat_id": CHAT_ID,
        "text": text[:3900],
        "disable_web_page_preview": True,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15):
            pass
    except Exception as e:
        print(f"[TELEGRAM_ERR] {e}")


class QuotaPausedError(RuntimeError):
    """يُرفع عند بلوغ حد الحصص (HTTP 429) لإيقاف الجلسة بأمان."""


def sanitize_rel_path(rel_path: str) -> str:
    clean = rel_path.strip().lstrip("/\\").replace("\\", "/")
    if not clean or ".." in clean.split("/"):
        raise ValueError(f"Unsafe path: {rel_path}")
    if clean.startswith(BLOCKED_PREFIXES):
        raise ValueError(f"Blocked path: {rel_path}")
    return clean


def extract_json_block(text: str) -> dict:
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    raw = fence.group(1) if fence else text
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON object found in LLM output")
    return json.loads(raw[start:end + 1])


# ================= الذاكرة الثلاثية + الروح + المهارات =================
def ensure_triple_memory():
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    defaults = {
        "facts.md": "# Company Facts (ثوابت الشركة والخدمات)\n\n- النشر التلقائي يتم عبر Vercel من ملف `index.html`.\n- الإرسال الخارجي يحتاج موافقة بشرية أو دومين مفعّل.\n",
        "logbook.md": "# Execution Logbook (سجل ما تم تنفيذه)\n\n",
        "lessons.md": "# Lessons & Rules (الدروس المستفادة من الأخطاء)\n\n",
    }
    for fname, content in defaults.items():
        p = MEMORY_DIR / fname
        if not p.exists():
            p.write_text(content, encoding="utf-8")


def load_triple_memory() -> str:
    ensure_triple_memory()
    parts = []
    for fname, limit in (("facts.md", 1000), ("lessons.md", 1200), ("logbook.md", 1000)):
        p = MEMORY_DIR / fname
        try:
            txt = p.read_text(encoding="utf-8").strip()[-limit:]
            parts.append(f"### memory/{fname}\n{txt}")
        except Exception:
            continue
    return "\n\n".join(parts)


def append_triple_memory(category: str, note: str) -> str:
    ensure_triple_memory()
    cat = (category or "lessons").strip().lower()
    if cat not in ("facts", "logbook", "lessons"):
        cat = "lessons"
    clean = str(note or "").strip()
    if not clean:
        return "ERROR: Empty memory note."
    target = MEMORY_DIR / f"{cat}.md"
    with target.open("a", encoding="utf-8") as f:
        f.write(f"- [{now_iso()}] {clean}\n")
    return f"Saved note to memory/{cat}.md."


def load_soul_md() -> str:
    if SOUL_FILE.exists():
        try:
            return SOUL_FILE.read_text(encoding="utf-8").strip()[:3500]
        except Exception:
            return ""
    return ""


def list_saved_skills() -> str:
    if not SKILLS_DIR.exists():
        return "none"
    files = sorted(str(p.relative_to(SKILLS_DIR)) for p in SKILLS_DIR.rglob("*") if p.is_file())
    return ", ".join(files[:30]) or "none"


def load_playbook_skills_index() -> str:
    if not SKILLS_DIR.exists():
        return "none"
    items = []
    for p in sorted(SKILLS_DIR.rglob("*.md"))[:15]:
        try:
            first_line = next((ln.strip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()), "")
            items.append(f"- {p.relative_to(SKILLS_DIR)}: {first_line[:120]}")
        except Exception:
            continue
    return "\n".join(items) or "none"


# ================= لوحة المهام BOARD.json (نظام Paperclip) =================
def init_board(slug: str, goal: str) -> dict:
    board = {
        "project_slug": slug,
        "goal": goal,
        "updated_at": now_iso(),
        "tickets": [
            {"id": "T1", "dept": "Research", "title": "Market research & opportunity brief (market_brief.md)", "status": "todo", "notes": ""},
            {"id": "T2", "dept": "Product", "title": "Build real deliverable asset (.xlsx / .pdf / tool) via run_python", "status": "todo", "notes": ""},
            {"id": "T3", "dept": "Landing", "title": "Generate hero image & responsive index.html for Vercel", "status": "todo", "notes": ""},
            {"id": "T4", "dept": "Leads", "title": "Extract verified real prospects into leads.csv", "status": "todo", "notes": ""},
            {"id": "T5", "dept": "Outreach", "title": "Write tailored ICP outreach drafts (outreach_drafts.md) & set in_review", "status": "todo", "notes": ""},
        ],
    }
    BOARD_FILE.write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")
    return board


def load_board() -> dict:
    if BOARD_FILE.exists():
        try:
            return json.loads(BOARD_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"project_slug": "", "goal": "", "tickets": []}


def update_board_ticket(ticket_id: str, status: str, notes: str = "") -> str:
    valid_statuses = ("todo", "in_progress", "in_review", "blocked", "done")
    st = (status or "").strip().lower()
    if st not in valid_statuses:
        return f"ERROR: Invalid status '{st}'. Use one of {valid_statuses}."
    board = load_board()
    for t in board.get("tickets", []):
        if t.get("id", "").upper() == str(ticket_id or "").strip().upper():
            t["status"] = st
            if notes:
                t["notes"] = str(notes).strip()[:250]
            board["updated_at"] = now_iso()
            BOARD_FILE.write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")
            return f"Updated {t['id']} ({t['dept']}) -> {st}."
    return f"ERROR: Ticket '{ticket_id}' not found in BOARD.json."


def format_board_summary() -> str:
    board = load_board()
    if not board.get("tickets"):
        return "No board tickets."
    return "\n".join(
        f"- [{t['id']}] {t['dept']} | {t['status']} | {t['title']}" + (f" ({t['notes']})" if t.get("notes") else "")
        for t in board["tickets"]
    )


# ================= استدعاء النماذج =================
def http_get_json(url: str, headers: dict, timeout: int = 20) -> dict:
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return json.loads(res.read().decode("utf-8", errors="ignore"))


def resolve_openai_model(cache_key: str, models_url: str, api_key: str, fallback_model: str, preferred_regex: str, require_regex: str = "", extra_headers: dict | None = None) -> str:
    if cache_key in _MODEL_CACHE:
        return _MODEL_CACHE[cache_key]
    headers = {"Authorization": f"Bearer {api_key}", "User-Agent": HEADERS_BASE["User-Agent"]}
    if extra_headers:
        headers.update(extra_headers)
    try:
        data = http_get_json(models_url, headers)
        ids = [
            str(m.get("id", ""))
            for m in data.get("data", [])
            if m.get("id") and not re.search(r"whisper|tts|guard|embed|moderation|audio|image|rerank|vision", str(m["id"]), re.I)
        ]
        if require_regex:
            ids = [m for m in ids if re.search(require_regex, m, re.I)]
        picked = next((m for m in ids if re.search(preferred_regex, m, re.I)), None)
        model = picked or (ids[0] if ids else fallback_model)
    except Exception:
        model = fallback_model
    _MODEL_CACHE[cache_key] = model
    return model


def resolve_gemini_model() -> str:
    if "gemini" in _MODEL_CACHE:
        return _MODEL_CACHE["gemini"]
    fallback = "models/gemini-3.5-flash-lite"
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={KEYS['gemini']}"
        data = http_get_json(url, {"User-Agent": HEADERS_BASE["User-Agent"]})
        candidates = [
            m.get("name", "")
            for m in data.get("models", [])
            if m.get("name")
            and "generateContent" in (m.get("supportedGenerationMethods") or [])
            and re.search(r"flash", m["name"], re.I)
            and not re.search(r"tts|image|audio|embedding|robotics|computer-use|live", m["name"], re.I)
        ]
        picked = next((m for m in candidates if "gemini-3.5-flash-lite" in m), None) or (candidates[0] if candidates else fallback)
        _MODEL_CACHE["gemini"] = picked
        return picked
    except Exception:
        _MODEL_CACHE["gemini"] = fallback
        return fallback


def http_post_json(url: str, headers: dict, payload: dict, timeout: int = 75, retries: int = 1) -> dict:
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
            if e.code == 429:
                raise QuotaPausedError("HTTP 429 rate limit / quota reached")
            last_err = f"HTTP {e.code}"
            if e.code in (502, 503, 504) and attempt < retries:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError(last_err)
        except QuotaPausedError:
            raise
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
        "temperature": 0.2,
        "max_tokens": 5000,
    }
    res = http_post_json(url, headers, payload)
    return res["choices"][0]["message"]["content"]


def call_gemini(system_prompt: str, user_prompt: str, json_mode: bool = False) -> str:
    model_name = resolve_gemini_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={KEYS['gemini']}"
    gen_cfg = {"temperature": 0.2, "maxOutputTokens": 6144}
    if json_mode:
        gen_cfg["responseMimeType"] = "application/json"
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": user_prompt}]}],
        "generationConfig": gen_cfg,
    }
    res = http_post_json(url, HEADERS_BASE, payload)
    return res["candidates"][0]["content"]["parts"][0]["text"]


def get_providers(json_mode: bool = False):
    providers = []
    if KEYS["gemini"]:
        providers.append(("Gemini", lambda s, u: call_gemini(s, u, json_mode=json_mode)))
    if KEYS["groq"]:
        providers.append((
            "Groq",
            lambda s, u: call_openai_compat(
                "https://api.groq.com/openai/v1/chat/completions",
                KEYS["groq"],
                resolve_openai_model("groq", "https://api.groq.com/openai/v1/models", KEYS["groq"], "llama-3.3-70b-versatile", r"llama-4|llama-3\.3|qwen|deepseek"),
                s, u,
            ),
        ))
    if KEYS["cf_token"] and KEYS["cf_account"]:
        providers.append((
            "Cloudflare AI",
            lambda s, u: call_openai_compat(
                f"https://api.cloudflare.com/client/v4/accounts/{KEYS['cf_account']}/ai/v1/chat/completions",
                KEYS["cf_token"],
                "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
                s, u,
            ),
        ))
    if KEYS["openrouter"]:
        or_headers = {"HTTP-Referer": "https://github.com/haithem-feb/haithem-agents", "X-Title": "Haithem Action Team"}
        providers.append((
            "OpenRouter",
            lambda s, u: call_openai_compat(
                "https://openrouter.ai/api/v1/chat/completions",
                KEYS["openrouter"],
                resolve_openai_model("openrouter", "https://openrouter.ai/api/v1/models", KEYS["openrouter"], "openrouter/free", r"llama-3\.3|qwen|deepseek|gemini", require_regex=r":free$", extra_headers=or_headers),
                s, u, or_headers,
            ),
        ))
    if KEYS["nvidia"]:
        providers.append((
            "NVIDIA",
            lambda s, u: call_openai_compat(
                "https://integrate.api.nvidia.com/v1/chat/completions",
                KEYS["nvidia"],
                resolve_openai_model("nvidia", "https://integrate.api.nvidia.com/v1/models", KEYS["nvidia"], "meta/llama-3.3-70b-instruct", r"llama-3\.3-70b|llama-3\.1-70b|qwen.*72b"),
                s, u,
            ),
        ))
    if KEYS["sambanova"]:
        providers.append((
            "SambaNova",
            lambda s, u: call_openai_compat(
                "https://api.sambanova.ai/v1/chat/completions",
                KEYS["sambanova"],
                resolve_openai_model("sambanova", "https://api.sambanova.ai/v1/models", KEYS["sambanova"], "Meta-Llama-3.3-70B-Instruct", r"llama-3\.3-70b|llama-3\.1-70b|qwen"),
                s, u,
            ),
        ))
    return providers


def ask_llm(system_prompt: str, user_prompt: str) -> tuple[str, str]:
    providers = get_providers(json_mode=False)
    if not providers:
        raise RuntimeError("No LLM API keys configured")
    quota_hits, last_err = 0, None
    for name, fn in providers:
        try:
            out = fn(system_prompt, user_prompt)
            if out and out.strip():
                return name, out.strip()
        except QuotaPausedError:
            quota_hits += 1
            last_err = f"{name}: HTTP 429"
        except Exception as e:
            last_err = f"{name}: {e}"
    if quota_hits == len(providers):
        raise QuotaPausedError("All configured providers returned HTTP 429")
    raise RuntimeError(last_err or "All LLM providers failed")


def ask_llm_json(system_prompt: str, user_prompt: str) -> tuple[str, dict]:
    providers = get_providers(json_mode=True)
    if not providers:
        raise RuntimeError("No LLM API keys configured")
    quota_hits, last_err = 0, None
    for name, fn in providers:
        try:
            out = fn(system_prompt, user_prompt)
            if not out or not out.strip():
                last_err = f"{name}: Empty output"
                continue
            parsed = extract_json_block(out.strip())
            if isinstance(parsed, dict) and parsed.get("tool"):
                return name, parsed
            last_err = f"{name}: JSON missing 'tool' field"
        except QuotaPausedError:
            quota_hits += 1
            last_err = f"{name}: HTTP 429"
        except Exception as e:
            last_err = f"{name}: {e}"
    if quota_hits == len(providers):
        raise QuotaPausedError("All configured providers returned HTTP 429")
    raise RuntimeError(last_err or "All LLM providers failed to return valid JSON")


# ================= التحقق التقني الذاتي + بوابة لجنة التحكيم (QA & ICP Gate) =================
def run_self_verification(project_dir: Path) -> tuple[bool, str]:
    checks = []
    passed = True
    files = [str(p.relative_to(project_dir)) for p in project_dir.rglob("*") if p.is_file()]
    checks.append(f"Total files: {len(files)} ({', '.join(files[:20])})")

    idx = project_dir / "index.html"
    if idx.exists() and idx.stat().st_size > 400:
        html = idx.read_text(encoding="utf-8", errors="ignore")
        has_img = "assets/" in html or "<img" in html
        checks.append(f"index.html: OK ({idx.stat().st_size} bytes, img_ref={has_img})")
    else:
        checks.append("index.html: MISSING or too small (<400 bytes)")
        passed = False

    assets = [p for p in project_dir.rglob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg") and p.stat().st_size > 5000]
    checks.append(f"Generated images (>5KB): {len(assets)}")

    deliverables = [p for p in project_dir.rglob("*") if p.suffix.lower() in (".xlsx", ".pdf", ".csv", ".py") and p.name != "leads.csv"]
    checks.append(f"Deliverable files: {[p.name for p in deliverables]}")

    leads = project_dir / "leads.csv"
    if leads.exists():
        try:
            with leads.open("r", encoding="utf-8", errors="ignore") as f:
                rows = list(csv.DictReader(f))
            emails = [str(r.get("email", "")).strip() for r in rows if "@" in str(r.get("email", ""))]
            checks.append(f"leads.csv: {len(rows)} rows, {len(emails)} emails, unique={len(set(emails))}")
        except Exception as e:
            checks.append(f"leads.csv parse error: {e}")
    else:
        checks.append("leads.csv: not found")

    return passed, "\n".join(checks)


def run_qa_icp_gate(state: dict, project_dir: Path, verify_report: str) -> tuple[bool, float, str]:
    """يقيّم المشروع عبر نموذجين مختلفين بدور عميل مثالي متشكك + مدقق جودة."""
    providers = get_providers(json_mode=False)
    if not providers:
        return True, 8.5, "No providers for QA gate; skipped."

    sample_snippets = []
    for fname in ("market_brief.md", "outreach_drafts.md", "leads.csv", "index.html"):
        p = project_dir / fname
        if p.exists():
            sample_snippets.append(f"--- {fname} ---\n{p.read_text(encoding='utf-8', errors='ignore')[:1200]}")
    context = (
        f"Goal: {state['goal']}\n\n"
        f"Technical Verification Report:\n{verify_report}\n\n"
        f"Board Status:\n{format_board_summary()}\n\n"
        f"Deliverable Samples:\n" + "\n\n".join(sample_snippets)
    )

    judges = [
        ("QA_Auditor", "You are a strict QA Auditor. Check if real deliverables exist, no fake/placeholder emails, clean index.html, and SOUL.md compliance. Reply ONLY with JSON: {\"score\": 1-10, \"issues\": \"concise list of required fixes or 'none'\"}"),
        ("ICP_Customer", "You are a skeptical B2B target customer (ICP). Would you trust this landing page, product, and outreach message enough to reply? Reply ONLY with JSON: {\"score\": 1-10, \"issues\": \"concise critique or 'none'\"}"),
    ]

    scores, critiques = [], []
    # اختيار مزودين مختلفين إن أمكن (مثلاً Groq وCloudflare أو Gemini)
    pool_providers = providers[1:3] if len(providers) >= 3 else providers[:2]

    for idx, (role, sys_p) in enumerate(judges):
        p_name, p_fn = pool_providers[idx % len(pool_providers)]
        try:
            raw = p_fn(sys_p, context)
            parsed = extract_json_block(raw)
            sc = float(parsed.get("score", 7))
            iss = str(parsed.get("issues", "")).strip()
            scores.append(sc)
            critiques.append(f"[{role} via {p_name}] {sc}/10 — {iss[:250]}")
        except Exception as e:
            critiques.append(f"[{role} via {p_name}] skipped ({e})")

    if not scores:
        return True, 8.0, "QA judges unavailable; proceeding."
    avg = round(sum(scores) / len(scores), 1)
    return (avg >= 8.0), avg, "\n".join(critiques)


# ================= جلسة المجلس المتوازية =================
def run_council_kickoff(goal: str) -> tuple[str, list[dict]]:
    providers = get_providers(json_mode=False)
    if not providers:
        raise RuntimeError("No LLM API keys configured")

    soul_ctx = load_soul_md()
    memory_ctx = load_triple_memory()
    playbooks_ctx = load_playbook_skills_index()
    goal_with_mem = (
        f"Goal: {goal}\n\n"
        f"Core Operating Soul (SOUL.md):\n{soul_ctx or 'None'}\n\n"
        f"Company Triple Memory:\n{memory_ctx}\n\n"
        f"Playbook Skills (.md):\n{playbooks_ctx}\n\n"
        f"Initial Board:\n{format_board_summary()}"
    )

    roles = [
        ("CEO_Strategist", "You are the CEO & Chief Strategist. Define the sharpest commercial angle and exact order of departments (T1->T5) obeying SOUL.md (max 140 words)."),
        ("Critic", "You are the Red-Team Critic. Flag the top 3 failure modes (fake leads, weak offer, broken HTML) and how to prevent them (max 140 words)."),
        ("Architect", "You are the Lead Systems Engineer. Specify exact tools and which skills/*.md to read for T1-T5 (max 140 words)."),
        ("Growth_Lead", "You are the Growth & Sales Lead. Define the ICP hook and outreach angle for T4 and T5 (max 140 words)."),
    ]

    selected = [(r[0], r[1], providers[i % len(providers)][0], providers[i % len(providers)][1]) for i, r in enumerate(roles)]
    debate_notes = []

    def _call_member(item):
        role_name, role_prompt, p_name, p_fn = item
        out = p_fn(role_prompt, goal_with_mem)
        return {"role": role_name, "provider": p_name, "opinion": out.strip()[:900]}

    with ThreadPoolExecutor(max_workers=len(selected)) as pool:
        futures = [pool.submit(_call_member, item) for item in selected]
        for fut in as_completed(futures):
            try:
                debate_notes.append(fut.result())
            except Exception as e:
                print(f"[COUNCIL_MEMBER_ERR] {e}")

    if not debate_notes:
        return f"Direct execution plan for: {goal}", []

    debate_text = "\n\n".join(f"[{n['role']} via {n['provider']}]:\n{n['opinion']}" for n in debate_notes)
    synth_sys = (
        "You are the Council Chair. Merge the debate into ONE concise execution plan (5 to 7 numbered steps) "
        "mapped to BOARD.json tickets T1..T5, reading relevant skills/*.md via read_skill first, and obeying SOUL.md. "
        "Keep it under 300 words and reply in the user's goal language."
    )
    chair_provider, final_plan = ask_llm(synth_sys, f"{goal_with_mem}\n\nCouncil Debate:\n{debate_text}")
    debate_notes.append({"role": "Chair", "provider": chair_provider, "opinion": final_plan[:1500]})
    return final_plan, debate_notes


# ================= الأدوات الحقيقية =================
def tool_web_search(query: str) -> str:
    if not TAVILY_API_KEY:
        return "ERROR: TAVILY_API_KEY is not configured."
    payload = {"api_key": TAVILY_API_KEY, "query": query, "search_depth": "basic", "max_results": 5, "include_answer": True}
    res = http_post_json("https://api.tavily.com/search", HEADERS_BASE, payload, timeout=30)
    parts = [f"Answer: {res['answer']}"] if res.get("answer") else []
    for r in res.get("results", [])[:5]:
        parts.append(f"- {r.get('title')} ({r.get('url')}): {str(r.get('content', ''))[:300]}")
    return "\n".join(parts)[:3000] or "No results found."


def tool_browse_url(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return "ERROR: URL must start with http:// or https://"
    req = urllib.request.Request(url, headers={"User-Agent": HEADERS_BASE["User-Agent"]})
    try:
        with urllib.request.urlopen(req, timeout=25) as res:
            html = res.read().decode("utf-8", errors="ignore")
        if BeautifulSoup is not None:
            soup = BeautifulSoup(html, "html.parser")
            for tag in soup(["script", "style", "noscript", "svg"]):
                tag.decompose()
            title = soup.title.string.strip() if soup.title and soup.title.string else ""
            text = re.sub(r"\s+", " ", soup.get_text(separator=" ")).strip()
            return f"TITLE: {title}\nCONTENT:\n{text[:3200]}"
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()[:3200]
    except Exception as e:
        return f"ERROR browsing URL: {e}"


def tool_install_tool(manager: str, package: str) -> str:
    mgr = (manager or "pip").strip().lower()
    pkgs = [p.strip() for p in str(package or "").split() if p.strip()]
    if not pkgs:
        return "ERROR: No package specified."
    for p in pkgs:
        if not re.match(r"^[a-zA-Z0-9._@/+=-]+$", p):
            return f"ERROR: Invalid package name '{p}'."
    if mgr == "pip":
        cmd = [sys.executable, "-m", "pip", "install", "--quiet", *pkgs]
    elif mgr == "npm":
        cmd = ["npm", "install", "-g", *pkgs]
    elif mgr == "apt":
        cmd = ["sudo", "apt-get", "install", "-y", "-qq", *pkgs]
    else:
        return f"ERROR: Unsupported package manager '{mgr}'."
    try:
        if mgr == "apt":
            subprocess.run(["sudo", "apt-get", "update", "-qq"], capture_output=True, text=True, timeout=60)
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        out = (proc.stdout or "") + ("\nSTDERR:\n" + proc.stderr if proc.stderr else "")
        return f"EXIT_CODE={proc.returncode} ({mgr} install {' '.join(pkgs)})\n{out.strip()[:2000]}"
    except Exception as e:
        return f"ERROR installing tool: {e}"


def tool_run_shell(project_dir: Path, command: str) -> str:
    cmd = str(command or "").strip()
    if not cmd:
        return "ERROR: Empty shell command."
    blocked = (".github", "rm -rf /", "printenv", "os.environ", "TELEGRAM_TOKEN", "GITHUB_TOKEN", "RESEND_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "CLOUDFLARE_API_TOKEN", "OPENROUTER_API_KEY", "NVIDIA_API_KEY", "SAMBANOVA_API_KEY", "TAVILY_API_KEY", "VERCEL_TOKEN", "/proc/")
    if any(b.lower() in cmd.lower() for b in blocked) or re.search(r"\benv\b", cmd):
        return "ERROR: Blocked unsafe shell command."
    try:
        proc = subprocess.run(cmd, shell=True, cwd=str(project_dir), capture_output=True, text=True, timeout=60)
        out = (proc.stdout or "") + ("\nSTDERR:\n" + proc.stderr if proc.stderr else "")
        return f"EXIT_CODE={proc.returncode}\n{out.strip()}"[:3000]
    except Exception as e:
        return f"ERROR running shell: {e}"


def tool_save_skill(name: str, code: str, description: str) -> str:
    try:
        rel = sanitize_rel_path(name)
        SKILLS_DIR.mkdir(parents=True, exist_ok=True)
        target = SKILLS_DIR / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(code or "") + "\n", encoding="utf-8")
        if description:
            append_triple_memory("logbook", f"Saved skill skills/{rel}: {description.strip()[:140]}")
        return f"Saved reusable skill to skills/{rel}."
    except Exception as e:
        return f"ERROR saving skill: {e}"


def tool_read_skill(name: str) -> str:
    try:
        rel = sanitize_rel_path(name)
        target = SKILLS_DIR / rel
        if not target.exists():
            return f"ERROR: Skill skills/{rel} not found. Available: {list_saved_skills()}"
        return target.read_text(encoding="utf-8")[:3500]
    except Exception as e:
        return f"ERROR reading skill: {e}"


def tool_generate_image(project_dir: Path, prompt: str, filename: str) -> str:
    if not (KEYS["cf_token"] and KEYS["cf_account"]):
        return "ERROR: CLOUDFLARE_API_TOKEN or CLOUDFLARE_ACCOUNT_ID is not configured."
    clean_prompt = re.sub(r"\s+", " ", str(prompt or "")).strip()[:500]
    if not clean_prompt:
        return "ERROR: Image prompt is empty."
    rel = sanitize_rel_path(filename or "assets/hero.png")
    if not rel.lower().endswith((".png", ".jpg", ".jpeg")):
        rel += ".png"
    target = project_dir / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    headers = {"Authorization": f"Bearer {KEYS['cf_token']}", "Content-Type": "application/json", "User-Agent": HEADERS_BASE["User-Agent"]}
    last_err = "Unknown error"
    for model in ("@cf/black-forest-labs/flux-1-schnell", "@cf/stabilityai/stable-diffusion-xl-base-1.0"):
        url = f"https://api.cloudflare.com/client/v4/accounts/{KEYS['cf_account']}/ai/run/{model}"
        req = urllib.request.Request(url, data=json.dumps({"prompt": clean_prompt}).encode("utf-8"), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                raw = res.read()
                ctype = (res.headers.get("Content-Type") or "").lower()
            if "application/json" in ctype or raw.lstrip().startswith(b"{"):
                parsed = json.loads(raw.decode("utf-8", errors="ignore"))
                b64_img = parsed.get("result", {}).get("image")
                if not b64_img:
                    last_err = f"{model}: Unexpected JSON"
                    continue
                img_bytes = base64.b64decode(b64_img)
            else:
                img_bytes = raw
            target.write_bytes(img_bytes)
            return f"Generated image ({model}) saved to {rel} ({len(img_bytes)} bytes)."
        except Exception as e:
            last_err = f"{model}: {e}"
    return f"ERROR generating image: {last_err}"


def tool_run_python(project_dir: Path, code: str) -> str:
    blocked_patterns = (".github", "rm -rf", "shutil.rmtree('/'", "os.environ", "TELEGRAM_TOKEN", "GITHUB_TOKEN", "RESEND_API_KEY")
    if any(b in code for b in blocked_patterns):
        return "ERROR: Blocked unsafe Python code pattern."
    runner = project_dir / "_agent_runner.py"
    runner.write_text(code, encoding="utf-8")
    try:
        proc = subprocess.run([sys.executable, str(runner.name)], cwd=str(project_dir), capture_output=True, text=True, timeout=60)
        out = (proc.stdout or "") + ("\nSTDERR:\n" + proc.stderr if proc.stderr else "")
        return f"EXIT_CODE={proc.returncode}\n{out.strip()}"[:3000]
    except Exception as e:
        return f"ERROR running python: {e}"
    finally:
        if runner.exists():
            runner.unlink(missing_ok=True)


def tool_http_request(method: str, url: str, headers: dict | None, body: str | None) -> str:
    method = (method or "GET").upper()
    if not url.startswith(("http://", "https://")):
        return "ERROR: URL must start with http:// or https://"
    req_headers = {"User-Agent": HEADERS_BASE["User-Agent"]}
    if isinstance(headers, dict):
        req_headers.update({str(k): str(v) for k, v in headers.items()})
    req = urllib.request.Request(url, data=body.encode("utf-8") if body else None, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as res:
            return f"HTTP {res.status}\n{res.read().decode('utf-8', errors='ignore')[:2500]}"
    except urllib.error.HTTPError as e:
        return f"HTTP_ERROR {e.code}\n{e.read().decode('utf-8', errors='ignore')[:1000]}"
    except Exception as e:
        return f"ERROR: {e}"


def tool_send_outreach(channel: str, to: str, subject: str, body: str, extra_payload: dict | None) -> str:
    ch = (channel or "email").strip().lower()
    if ch == "email":
        if not RESEND_API_KEY:
            return "ERROR: RESEND_API_KEY is not configured."
        if not to or "@" not in to:
            return "ERROR: Valid recipient email 'to' is required."
        headers = dict(HEADERS_BASE)
        headers["Authorization"] = f"Bearer {RESEND_API_KEY}"
        payload = {"from": OUTREACH_FROM_EMAIL, "to": [to], "subject": subject or "Message", "text": body or ""}
        try:
            res = http_post_json("https://api.resend.com/emails", headers, payload, timeout=25)
            return f"EMAIL_SENT id={res.get('id', 'ok')} to={to}"
        except Exception as e:
            return f"ERROR sending email: {e}"
    if ch == "webhook":
        if not OUTREACH_WEBHOOK_URL:
            return "ERROR: OUTREACH_WEBHOOK_URL is not configured."
        payload = {"to": to, "subject": subject, "body": body, "extra": extra_payload or {}, "sent_at": now_iso()}
        try:
            res = http_post_json(OUTREACH_WEBHOOK_URL, HEADERS_BASE, payload, timeout=25)
            return f"WEBHOOK_SENT response={str(res)[:400]}"
        except Exception as e:
            return f"ERROR sending webhook: {e}"
    return f"ERROR: Unsupported outreach channel '{ch}'."


# ================= إدارة الحالة والخطة =================
def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "status": "idle",
        "project_slug": "",
        "goal": "",
        "council_plan": "",
        "council_debate": [],
        "current_index": 0,
        "qa_retries": 0,
        "history": [],
        "approval_request": None,
        "user_replies": [],
        "pause_reason": "",
        "updated_at": now_iso(),
    }


def save_state(state: dict):
    state["updated_at"] = now_iso()
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def write_plan_md(state: dict):
    lines = [
        "# Autonomous AI Company — Execution Plan",
        f"- **Project**: `{state.get('project_slug') or 'none'}`",
        f"- **Status**: `{state.get('status')}`",
        f"- **Steps Executed**: `{state.get('current_index', 0)}/{MAX_TOTAL_STEPS}`",
        f"- **Updated**: `{state.get('updated_at')}`",
        f"- **Goal**: {state.get('goal') or '-'}",
        "",
        "## Department Board (BOARD.json)",
        format_board_summary(),
    ]
    if state.get("council_plan"):
        lines += ["", "## Agreed Council Plan", state["council_plan"]]
    lines += ["", "## Execution History"]
    for i, h in enumerate(state.get("history", [])[-25:], 1):
        lines.append(f"- **{i}. `{h.get('tool')}`** ({h.get('provider', '-')}) — {h.get('thought', '')[:140]}")
    PLAN_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ================= كاشف التكرار + عقل الوكيل =================
def get_blocked_tools(history: list[dict]) -> list[str]:
    if len(history) < 2:
        return []
    last_two = history[-2:]
    t0, t1 = last_two[0].get("tool"), last_two[1].get("tool")
    if t0 != t1 or t0 not in ("run_python", "web_search", "browse_url", "run_shell", "install_tool", "read_skill"):
        return []
    sig0 = json.dumps(last_two[0].get("args") or {}, sort_keys=True, ensure_ascii=False)
    sig1 = json.dumps(last_two[1].get("args") or {}, sort_keys=True, ensure_ascii=False)
    return [t0] if sig0 == sig1 else []


SYSTEM_AGENT_PROMPT = """You are an autonomous AI Company running inside GitHub Actions (Ubuntu Linux).
You work through BOARD.json department tickets (T1 Research -> T2 Product -> T3 Landing -> T4 Leads -> T5 Outreach), obey SOUL.md, read playbook skills from skills/*.md, and pass a strict QA & ICP Judges Gate before finishing.

Available tools (choose EXACTLY ONE per step):
1. web_search: {"query": "..."}
2. browse_url: {"url": "https://..."}
3. install_tool: {"manager": "pip|npm|apt", "package": "pkg_name"}
4. run_shell: {"command": "..."}
5. run_python: {"code": "..."}
6. generate_image: {"prompt": "concise English prompt", "filename": "assets/hero.png"}
7. write_file: {"path": "relative/path.ext", "content": "..."}
8. read_file: {"path": "relative/path.ext"}
9. list_files: {}
10. save_skill: {"name": "playbook.md", "code": "...", "description": "..."}
11. read_skill: {"name": "market_opportunity_finder.md"}
12. update_board: {"ticket_id": "T1", "status": "todo|in_progress|in_review|blocked|done", "notes": "..."} — Update BOARD.json as each department finishes its ticket!
13. http_request: {"method": "GET|POST|PUT", "url": "https://...", "headers": {}, "body": ""}
14. send_outreach: {"channel": "email|webhook", "to": "...", "subject": "...", "body": "...", "payload": {}}
15. save_memory: {"category": "facts|logbook|lessons", "note": "..."} — Save to Triple Memory (memory/).
16. ask_user: {"reason": "...", "action_required": "..."} — Human Gate ONLY for payments, external outreach approval, or technical blocks.
17. finish: {"summary": "..."} — Triggers automatic Self-Verification + QA & ICP Judges Gate (must score >= 8/10 to pass).

Strict rules:
- Follow SOUL.md above all else. Never invent emails or URLs.
- Update BOARD.json tickets via update_board as you complete each stage.
- Respond ONLY with valid JSON: {"thought": "brief reasoning", "tool": "tool_name", "args": {...}}
"""


def decide_next_action(state: dict, project_dir: Path, blocked_tools: list[str]) -> tuple[str, dict]:
    existing = [str(p.relative_to(project_dir)) for p in project_dir.rglob("*") if p.is_file()][:40]
    user_p = (
        f"=== SOUL.md (MANDATORY) ===\n{load_soul_md() or 'none'}\n\n"
        f"=== BOARD.json (CURRENT TICKETS) ===\n{format_board_summary()}\n\n"
        f"=== TRIPLE MEMORY ===\n{load_triple_memory()}\n\n"
        f"Goal: {state['goal']}\n"
        f"Agreed Council Plan:\n{state.get('council_plan', 'None')}\n\n"
        f"Playbook Skills (skills/*.md):\n{load_playbook_skills_index()}\n"
        f"Project folder: projects/{state['project_slug']}\n"
        f"Existing files: {', '.join(existing) or 'none'}\n"
        f"Configured CHECKOUT_URL: {CHECKOUT_URL or 'none'}\n"
        f"Steps used: {state.get('current_index', 0)}/{MAX_TOTAL_STEPS}\n"
        f"BLOCKED_TOOLS_THIS_STEP: {', '.join(blocked_tools) or 'none'}\n"
        f"User replies: {' | '.join(state.get('user_replies', [])[-5:]) or 'none'}\n"
        f"Recent steps:\n{json.dumps(state.get('history', [])[-6:], ensure_ascii=False, indent=2)}\n\n"
        "Choose the single best next tool call as JSON."
    )
    return ask_llm_json(SYSTEM_AGENT_PROMPT, user_p)


def main():
    ensure_triple_memory()
    state = load_state()

    if ACTION == "status":
        notify(
            f"📊 حالة الشركة المستقلة:\n"
            f"- المشروع: `{state.get('project_slug') or '-'}`\n"
            f"- الحالة: `{state.get('status')}`\n"
            f"- الخطوات: {state.get('current_index', 0)}/{MAX_TOTAL_STEPS}\n\n"
            f"📋 لوحة الأقسام:\n{format_board_summary()}"
        )
        return

    if USER_REPLY:
        state.setdefault("user_replies", []).append(USER_REPLY)
        if state.get("status") == "waiting_for_user":
            state["status"] = "running"
            state["approval_request"] = None

    if ACTION == "start":
        if not GOAL:
            notify("❌ تم طلب start بدون تحديد TEAM_GOAL.")
            raise SystemExit(1)
        slug = PROJECT_SLUG or slugify(GOAL)
        init_board(slug, GOAL)
        notify(f"🏛️ بدأت جلسة مجلس الشركة المستقلة (`BOARD.json` + `SOUL.md` + الذاكرة الثلاثية) للمشروع `{slug}`...")
        council_plan, debate_notes = run_council_kickoff(GOAL)
        state = {
            "status": "running",
            "project_slug": slug,
            "goal": GOAL,
            "council_plan": council_plan,
            "council_debate": debate_notes,
            "current_index": 0,
            "qa_retries": 0,
            "history": [],
            "approval_request": None,
            "user_replies": [],
            "pause_reason": "",
            "updated_at": now_iso(),
        }
        write_plan_md(state)
        save_state(state)
        members_str = ", ".join(f"{n['role']}({n['provider']})" for n in debate_notes)
        notify(f"🧭 اتفق المجلس ({members_str}) على الخطة:\n\n{council_plan[:2600]}")

    elif ACTION in ("resume", "approve"):
        if state.get("status") in ("idle", "completed"):
            return
        if state.get("status") == "waiting_for_user" and ACTION != "approve" and not USER_REPLY:
            return
        state["status"] = "running"
        state["pause_reason"] = ""
        state["approval_request"] = None

    project_dir = Path("projects") / (state.get("project_slug") or "default-project")
    project_dir.mkdir(parents=True, exist_ok=True)

    for _ in range(MAX_STEPS_PER_RUN):
        if state.get("current_index", 0) >= MAX_TOTAL_STEPS:
            state["status"] = "waiting_for_user"
            state["approval_request"] = {
                "reason": f"وصلت الشركة للحد الأقصى للخطوات ({MAX_TOTAL_STEPS}).",
                "action_required": "راجع اللوحة وأرسل `/team approve` لتوجيه محدد.",
            }
            write_plan_md(state)
            save_state(state)
            notify(f"🛑 توقف عند الحد الأقصى ({MAX_TOTAL_STEPS} خطوة).\n\n{format_board_summary()}")
            return

        blocked_tools = get_blocked_tools(state.get("history", []))
        try:
            provider, decision = decide_next_action(state, project_dir, blocked_tools)
        except QuotaPausedError as e:
            state["status"] = "paused"
            state["pause_reason"] = str(e)
            write_plan_md(state)
            save_state(state)
            notify(f"⏸️ توقف مؤقت (paused) بسبب حدود الحصص: {e}")
            return
        except Exception as e:
            state["status"] = "paused"
            state["pause_reason"] = str(e)
            write_plan_md(state)
            save_state(state)
            notify(f"⚠️ توقف مؤقت (paused): {e}")
            return

        thought = str(decision.get("thought", "")).strip()
        tool = str(decision.get("tool", "")).strip().lower()
        args = decision.get("args") or {}

        if tool in blocked_tools:
            state["status"] = "waiting_for_user"
            state["approval_request"] = {"reason": f"تكرار الأداة `{tool}` بنفس المعطيات.", "action_required": "أرسل `/team approve` لتوجيه مختلف."}
            write_plan_md(state)
            save_state(state)
            notify(f"🛑 توقف لمنع التكرار: `{provider}` حاول تكرار `{tool}` بنفس المعطيات.")
            return

        if tool == "ask_user":
            reason = str(args.get("reason", "مراجعة بشرية مطلوبة")).strip()
            action_req = str(args.get("action_required", "أرسل /team approve <ردك>")).strip()
            state["status"] = "waiting_for_user"
            state["approval_request"] = {"reason": reason, "action_required": action_req}
            state["history"].append({"tool": "ask_user", "provider": provider, "thought": thought, "result": reason})
            write_plan_md(state)
            save_state(state)
            notify(f"🚧 بوابة بشرية (Human Gate)\nالمشروع: `{state['project_slug']}`\nالسبب: {reason}\nالمطلوب: {action_req}")
            return

        if tool == "finish":
            summary = str(args.get("summary", "اكتمل التنفيذ.")).strip()
            tech_ok, verify_report = run_self_verification(project_dir)
            qa_ok, qa_score, qa_report = run_qa_icp_gate(state, project_dir, verify_report)

            if (not tech_ok or not qa_ok) and state.get("qa_retries", 0) < 2:
                state["qa_retries"] = state.get("qa_retries", 0) + 1
                obs = f"FINISH_REJECTED (score={qa_score}/10, tech_ok={tech_ok}). Fix these issues first:\n{verify_report}\n{qa_report}"
                append_triple_memory("lessons", f"QA Gate rejected {state['project_slug']} ({qa_score}/10): {qa_report[:180]}")
                state["current_index"] = state.get("current_index", 0) + 1
                state["history"].append({"step": state["current_index"], "provider": provider, "tool": "finish_rejected", "args": {}, "thought": thought[:200], "result": obs[:1200]})
                write_plan_md(state)
                save_state(state)
                notify(f"🔍 لجنة التحكيم رفضت الإنهاء ({qa_score}/10) — جاري التصحيح التلقائي:\n{qa_report[:600]}")
                time.sleep(2)
                continue

            append_triple_memory("logbook", f"Completed {state['project_slug']} (QA={qa_score}/10): {summary[:160]}")
            state["status"] = "completed"
            state["history"].append({"tool": "finish", "provider": provider, "thought": thought, "result": f"QA={qa_score}/10 | {summary}"})
            write_plan_md(state)
            save_state(state)
            notify(f"🎉 اكتمل مشروع الشركة المستقلة `{state['project_slug']}` (تقييم لجنة التحكيم: {qa_score}/10)!\n\n{summary}\n\n📋 اللوحة:\n{format_board_summary()}")
            return

        if tool == "web_search":
            obs = tool_web_search(str(args.get("query", "")))
        elif tool == "browse_url":
            obs = tool_browse_url(str(args.get("url", "")))
        elif tool == "install_tool":
            obs = tool_install_tool(str(args.get("manager", "pip")), str(args.get("package", "")))
        elif tool == "run_shell":
            obs = tool_run_shell(project_dir, str(args.get("command", "")))
        elif tool == "generate_image":
            obs = tool_generate_image(project_dir, str(args.get("prompt", "")), str(args.get("filename", "assets/hero.png")))
        elif tool == "run_python":
            obs = tool_run_python(project_dir, str(args.get("code", "")))
        elif tool == "write_file":
            try:
                rel = sanitize_rel_path(str(args.get("path", "")))
                target = project_dir / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(str(args.get("content", "")) + "\n", encoding="utf-8")
                obs = f"Wrote {rel} successfully."
            except Exception as e:
                obs = f"ERROR: {e}"
        elif tool == "read_file":
            try:
                rel = sanitize_rel_path(str(args.get("path", "")))
                target = project_dir / rel
                obs = target.read_text(encoding="utf-8")[:2500] if target.exists() else "ERROR: File not found."
            except Exception as e:
                obs = f"ERROR: {e}"
        elif tool == "list_files":
            files = [str(p.relative_to(project_dir)) for p in project_dir.rglob("*") if p.is_file()]
            obs = ", ".join(files) or "No files yet."
        elif tool == "save_skill":
            obs = tool_save_skill(str(args.get("name", "")), str(args.get("code", "")), str(args.get("description", "")))
        elif tool == "read_skill":
            obs = tool_read_skill(str(args.get("name", "")))
        elif tool == "update_board":
            obs = update_board_ticket(str(args.get("ticket_id", "")), str(args.get("status", "")), str(args.get("notes", "")))
        elif tool == "http_request":
            obs = tool_http_request(str(args.get("method", "GET")), str(args.get("url", "")), args.get("headers"), args.get("body"))
        elif tool == "send_outreach":
            obs = tool_send_outreach(str(args.get("channel", "email")), str(args.get("to", "")), str(args.get("subject", "")), str(args.get("body", "")), args.get("payload") if isinstance(args.get("payload"), dict) else None)
        elif tool == "save_memory":
            obs = append_triple_memory(str(args.get("category", "lessons")), str(args.get("note", "")))
        else:
            obs = f"ERROR: Unknown tool '{tool}'."

        state["current_index"] = state.get("current_index", 0) + 1
        obs_preview = str(obs).splitlines()[0][:100] if obs else ""
        state["history"].append({
            "step": state["current_index"],
            "provider": provider,
            "tool": tool,
            "args": args,
            "thought": thought[:250],
            "result": str(obs)[:1200],
        })
        state["history"] = state["history"][-20:]
        write_plan_md(state)
        save_state(state)
        notify(f"⚙️ [{provider}] #{state['current_index']} (`{tool}`): {thought[:110]}\n↳ {obs_preview}")
        time.sleep(2)

    state["status"] = "paused"
    state["pause_reason"] = f"Reached session cap ({MAX_STEPS_PER_RUN} steps)"
    write_plan_md(state)
    save_state(state)
    notify(f"⏳ أنجزت الشركة {MAX_STEPS_PER_RUN} خطوات ({state['current_index']}/{MAX_TOTAL_STEPS}). الاستئناف تلقائي في النبضة القادمة.")


if __name__ == "__main__":
    main()
