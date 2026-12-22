import os
import re
import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timezone

# ================= إعدادات البيئة =================
GOAL = os.getenv("TEAM_GOAL", "").strip()
ACTION = os.getenv("TEAM_ACTION", "resume").strip().lower()  # start | resume | status | approve
USER_REPLY = os.getenv("TEAM_USER_REPLY", "").strip()
PROJECT_SLUG = os.getenv("TEAM_PROJECT_SLUG", "").strip().lower()
MAX_STEPS_PER_RUN = int(os.getenv("TEAM_MAX_STEPS", "4"))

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
STATE_FILE = Path("team_state.json")
PLAN_FILE = Path("PLAN.md")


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


# ================= استدعاء النماذج مع سلسلة احتياطية =================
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
        "temperature": 0.25,
        "max_tokens": 6000,
    }
    res = http_post_json(url, headers, payload)
    return res["choices"][0]["message"]["content"]


def call_gemini(system_prompt: str, user_prompt: str) -> str:
    model_name = "models/gemini-2.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={KEYS['gemini']}"
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.25, "maxOutputTokens": 6144},
    }
    res = http_post_json(url, HEADERS_BASE, payload)
    return res["candidates"][0]["content"]["parts"][0]["text"]


def get_providers():
    providers = []
    if KEYS["gemini"]:
        providers.append(("Gemini", call_gemini))
    if KEYS["groq"]:
        providers.append((
            "Groq",
            lambda s, u: call_openai_compat(
                "https://api.groq.com/openai/v1/chat/completions",
                KEYS["groq"],
                "llama-3.3-70b-versatile",
                s,
                u,
            ),
        ))
    if KEYS["cf_token"] and KEYS["cf_account"]:
        providers.append((
            "Cloudflare AI",
            lambda s, u: call_openai_compat(
                f"https://api.cloudflare.com/client/v4/accounts/{KEYS['cf_account']}/ai/v1/chat/completions",
                KEYS["cf_token"],
                "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
                s,
                u,
            ),
        ))
    if KEYS["openrouter"]:
        providers.append((
            "OpenRouter",
            lambda s, u: call_openai_compat(
                "https://openrouter.ai/api/v1/chat/completions",
                KEYS["openrouter"],
                "openrouter/free",
                s,
                u,
                {"HTTP-Referer": "https://github.com/haithem-feb/haithem-agents", "X-Title": "Haithem Autonomous Team"},
            ),
        ))
    if KEYS["nvidia"]:
        providers.append((
            "NVIDIA",
            lambda s, u: call_openai_compat(
                "https://integrate.api.nvidia.com/v1/chat/completions",
                KEYS["nvidia"],
                "meta/llama-3.3-70b-instruct",
                s,
                u,
            ),
        ))
    if KEYS["sambanova"]:
        providers.append((
            "SambaNova",
            lambda s, u: call_openai_compat(
                "https://api.sambanova.ai/v1/chat/completions",
                KEYS["sambanova"],
                "Meta-Llama-3.3-70B-Instruct",
                s,
                u,
            ),
        ))
    return providers


def ask_llm(system_prompt: str, user_prompt: str) -> tuple[str, str]:
    providers = get_providers()
    if not providers:
        raise RuntimeError("No LLM API keys configured")

    quota_hits = 0
    last_err = None
    for name, fn in providers:
        try:
            out = fn(system_prompt, user_prompt)
            if out and out.strip():
                return name, out.strip()
        except QuotaPausedError:
            quota_hits += 1
            last_err = f"{name}: HTTP 429"
            continue
        except Exception as e:
            last_err = f"{name}: {e}"
            continue

    if quota_hits == len(providers):
        raise QuotaPausedError("All configured providers returned HTTP 429")
    raise RuntimeError(last_err or "All LLM providers failed")


# ================= إدارة الحالة والخطة =================
def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "status": "idle",  # idle | running | paused | waiting_for_user | completed | failed
        "project_slug": "",
        "goal": "",
        "tasks": [],
        "current_index": 0,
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
        "# Autonomous Team Plan",
        f"- **Project**: `{state.get('project_slug') or 'none'}`",
        f"- **Status**: `{state.get('status')}`",
        f"- **Updated**: `{state.get('updated_at')}`",
        f"- **Goal**: {state.get('goal') or '-'}",
        "",
        "## Tasks",
    ]
    for i, t in enumerate(state.get("tasks", []), 1):
        marker = {"done": "x", "in_progress": "/", "waiting_for_user": "!", "pending": " "}.get(t.get("status"), " ")
        lines.append(f"- [{marker}] **{i}. {t.get('file')}** — {t.get('description')} (`{t.get('status')}`)")
    if state.get("approval_request"):
        req = state["approval_request"]
        lines += [
            "",
            "## Pending User Approval",
            f"- **Reason**: {req.get('reason')}",
            f"- **Action Required**: {req.get('action_required')}",
        ]
    PLAN_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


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


# ================= التخطيط وتنفيذ الملفات =================
def create_tasks_for_goal(goal: str) -> list[dict]:
    sys_p = (
        "You are a technical planner. Break the user goal into 4 to 8 concrete file tasks for a web/app project. "
        "Respond ONLY with JSON: {\"tasks\": [{\"file\": \"index.html\", \"description\": \"...\", \"needs_approval\": false}]}. "
        "Never use .github/, .git/, node_modules/, or .vercel/."
    )
    _, raw = ask_llm(sys_p, f"Goal: {goal}")
    data = extract_json_block(raw)
    tasks = []
    for item in data.get("tasks", []):
        rel = sanitize_rel_path(str(item.get("file", "")))
        tasks.append({
            "file": rel,
            "description": str(item.get("description", "Implement module")).strip(),
            "needs_approval": bool(item.get("needs_approval", False)),
            "status": "pending",
            "attempts": 0,
        })
    if not tasks:
        tasks = [
            {"file": "index.html", "description": "Main UI entry", "needs_approval": False, "status": "pending", "attempts": 0},
            {"file": "css/style.css", "description": "Stylesheet", "needs_approval": False, "status": "pending", "attempts": 0},
            {"file": "js/app.js", "description": "Application logic", "needs_approval": False, "status": "pending", "attempts": 0},
        ]
    return tasks


def needs_human_approval(goal: str, task: dict, user_replies: list[str]) -> tuple[bool, str, str]:
    task_file = task.get("file", "")
    approved_tag = f"approved:{task_file}".lower()
    if any(approved_tag in r.lower() or "موافق" in r or "approve" in r.lower() for r in user_replies):
        return False, "", ""

    text = f"{goal} {task_file} {task.get('description', '')}".lower()

    # 1) منع تام لأي معالجة مباشرة للبطاقات البنكية أو بيانات حساسة
    forbidden_financial = (
        "credit card", "card number", "cvv", "iban", "bank password",
        "بطاقة بنكية", "رقم البطاقة",
    )
    if any(k in text for k in forbidden_financial):
        return (
            True,
            f"تنبيه أمان مالي في `{task_file}`: يُمنع التعامل مع بيانات البطاقات البنكية مباشرة. يجب الاعتماد على بوابات دفع وفواتير (مثل Chargily Pay).",
            "عدّل التوجيه أو أرسل `/team approve موافق` مع تأكيد استخدام بوابة دفع/فواتير فقط.",
        )

    # 2) اشتراط موافقة مسبقة قبل المراسلات التجارية أو الحملات أو بوابات الدفع
    commercial_keywords = (
        "send email", "cold outreach", "contact clients", "whatsapp", "campaign",
        "publish ad", "social post", "pricing", "invoice", "payment gateway",
        "chargily", "stripe", "create account", "login",
        "إرسال عرض", "مراسلة العملاء", "حملة", "إعلان", "فاتورة", "دفع", "فتح حساب",
    )
    if task.get("needs_approval") or any(k in text for k in commercial_keywords):
        return (
            True,
            f"إجراء تجاري/خارجي يتطلب موافقتك المسبقة قبل التنفيذ: `{task_file}`.",
            "راجع الخطة في PLAN.md ثم أرسل `/team approve موافق` في تيليغرام للمتابعة.",
        )

    return False, "", ""


def generate_file_content(state: dict, task: dict) -> tuple[str, str]:
    project_dir = Path("projects") / state["project_slug"]
    existing_files = []
    if project_dir.exists():
        existing_files = [str(p.relative_to(project_dir)) for p in project_dir.rglob("*") if p.is_file()]

    sys_p = (
        "You are a senior software engineer executing one file task at a time. "
        "Return ONLY the raw file content for the requested file without markdown fences or commentary."
    )
    user_p = (
        f"Goal: {state['goal']}\n"
        f"Target file: {task['file']}\n"
        f"Task description: {task['description']}\n"
        f"Existing files in project: {', '.join(existing_files) or 'none'}\n"
        f"User replies/context: {' | '.join(state.get('user_replies', [])[-3:]) or 'none'}"
    )
    provider, content = ask_llm(sys_p, user_p)
    fence = re.match(r"^```[a-zA-Z0-9_-]*\n(.*?)```$", content, flags=re.DOTALL)
    if fence:
        content = fence.group(1).strip()
    return provider, content.strip()


# ================= الحلقة الرئيسية =================
def main():
    state = load_state()

    if ACTION == "status":
        notify(
            f"📊 حالة الفريق المستقل:\n"
            f"- المشروع: `{state.get('project_slug') or '-'}`\n"
            f"- الحالة: `{state.get('status')}`\n"
            f"- التقدّم: {state.get('current_index', 0)}/{len(state.get('tasks', []))}"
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
        tasks = create_tasks_for_goal(GOAL)
        state = {
            "status": "running",
            "project_slug": slug,
            "goal": GOAL,
            "tasks": tasks,
            "current_index": 0,
            "approval_request": None,
            "user_replies": [],
            "pause_reason": "",
            "updated_at": now_iso(),
        }
        write_plan_md(state)
        save_state(state)
        notify(f"🧭 بدأ الفريق المستقل للمشروع `{slug}` ({len(tasks)} ملفات).")

    elif ACTION in ("resume", "approve"):
        if state.get("status") in ("idle", "completed"):
            notify(f"ℹ️ لا توجد مهمة نشطة للاستئناف (الحالة الحالية: `{state.get('status')}`).")
            return
        if state.get("status") == "waiting_for_user" and ACTION != "approve" and not USER_REPLY:
            req = state.get("approval_request") or {}
            notify(f"⏸️ الفريق بانتظار موافقتك: {req.get('reason', 'موافقة مطلوبة')}.")
            return
        state["status"] = "running"
        state["pause_reason"] = ""
        state["approval_request"] = None

    project_dir = Path("projects") / (state.get("project_slug") or "default-project")
    project_dir.mkdir(parents=True, exist_ok=True)

    steps_done = 0
    tasks = state.get("tasks", [])
    idx = state.get("current_index", 0)

    while idx < len(tasks) and steps_done < MAX_STEPS_PER_RUN:
        task = tasks[idx]
        if task.get("status") == "done":
            idx += 1
            continue

        needs_appr, reason, action_req = needs_human_approval(state.get("goal", ""), task, state.get("user_replies", []))
        if needs_appr:
            task["status"] = "waiting_for_user"
            state["status"] = "waiting_for_user"
            state["current_index"] = idx
            state["approval_request"] = {"file": task["file"], "reason": reason, "action_required": action_req}
            write_plan_md(state)
            save_state(state)
            notify(
                f"🛑 waiting_for_user\n"
                f"المشروع: `{state['project_slug']}`\n"
                f"الملف: `{task['file']}`\n"
                f"السبب: {reason}\n"
                f"الإجراء: {action_req}"
            )
            return

        task["status"] = "in_progress"
        task["attempts"] = task.get("attempts", 0) + 1
        state["current_index"] = idx
        write_plan_md(state)
        save_state(state)

        try:
            provider, content = generate_file_content(state, task)
            target = project_dir / sanitize_rel_path(task["file"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content + "\n", encoding="utf-8")

            task["status"] = "done"
            idx += 1
            steps_done += 1
            state["current_index"] = idx
            write_plan_md(state)
            save_state(state)
            notify(f"✅ [{provider}] أنجز `{task['file']}` ({idx}/{len(tasks)}).")
        except QuotaPausedError as e:
            task["status"] = "pending"
            state["status"] = "paused"
            state["current_index"] = idx
            state["pause_reason"] = str(e)
            write_plan_md(state)
            save_state(state)
            notify(f"⏸️ paused بسبب حدود الحصص ({e}). سيُستأنف تلقائياً عبر Cron.")
            return
        except Exception as e:
            task["status"] = "pending"
            state["status"] = "paused"
            state["current_index"] = idx
            state["pause_reason"] = str(e)
            write_plan_md(state)
            save_state(state)
            notify(f"⚠️ توقف مؤقت (paused) عند `{task['file']}`: {e}")
            return

    if idx >= len(tasks):
        state["status"] = "completed"
        state["current_index"] = len(tasks)
        write_plan_md(state)
        save_state(state)
        notify(f"🎉 اكتمل الفريق المستقل للمشروع `{state['project_slug']}` ({len(tasks)} ملفات).")
    else:
        state["status"] = "paused"
        state["current_index"] = idx
        state["pause_reason"] = f"Reached session step cap ({MAX_STEPS_PER_RUN})"
        write_plan_md(state)
        save_state(state)
        notify(f"⏳ تم إنجاز {steps_done} خطوات في هذه الجلسة ({idx}/{len(tasks)}). الاستئناف تلقائي عبر Cron.")


if __name__ == "__main__":
    main()
