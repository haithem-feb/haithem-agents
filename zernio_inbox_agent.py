import os
import re
import json
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timezone

# ================= إعدادات البيئة =================
ZERNIO_BASE_URL = "https://zernio.com/api/v1"
ZERNIO_API_KEY = os.getenv("ZERNIO_API_KEY", "").strip()
ZERNIO_ACCOUNT_ID = os.getenv("ZERNIO_ACCOUNT_ID", "").strip()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
CF_API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
CF_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
WHATSAPP_LINK = os.getenv("WHATSAPP_LINK", "").strip() or "https://wa.me/213563494866"
BARIDIMOB_RIP = "00799999002910315844"

STATE_FILE = Path("pptx_studio/inbox_state.json")


def load_state() -> dict:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {
                    "replied_comments": list(data.get("replied_comments") or []),
                    "replied_messages": list(data.get("replied_messages") or []),
                }
        except Exception:
            pass
    return {"replied_comments": [], "replied_messages": []}


def save_state(state: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["replied_comments"] = list(dict.fromkeys(state.get("replied_comments", [])))[-500:]
    state["replied_messages"] = list(dict.fromkeys(state.get("replied_messages", [])))[-500:]
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def tg_notify(text: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print(text, flush=True)
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    req = urllib.request.Request(
        url,
        data=json.dumps({"chat_id": TELEGRAM_CHAT_ID, "text": text[:3900]}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as e:
        print(f"[TG_ERR] {e}", flush=True)


def is_api_ok(res: dict | list | None) -> bool:
    if res is None:
        return False
    if isinstance(res, dict):
        if res.get("ok") is False or res.get("success") is False:
            return False
        if res.get("error"):
            return False
    return True


def zernio_request(method: str, path: str, payload: dict | None = None) -> dict | list | None:
    if not ZERNIO_API_KEY:
        return None
    url = f"{ZERNIO_BASE_URL}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {
        "Authorization": f"Bearer {ZERNIO_API_KEY}",
        "User-Agent": "Mozilla/5.0",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            raw = res.read().decode("utf-8", errors="ignore")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")[:220]
        print(f"[ZERNIO_HTTP {e.code}] {method} {path}: {err_body}", flush=True)
        return None
    except Exception as e:
        print(f"[ZERNIO_ERR] {method} {path}: {e}", flush=True)
        return None


def get_tiktok_account_id() -> str:
    if ZERNIO_ACCOUNT_ID:
        return ZERNIO_ACCOUNT_ID
    data = zernio_request("GET", "/accounts")
    if not data:
        return ""
    accounts = data if isinstance(data, list) else (data.get("accounts") or data.get("data") or [])
    for acc in accounts:
        plat = str(acc.get("platform") or acc.get("provider") or acc.get("network") or "").lower()
        if "tiktok" in plat:
            return str(acc.get("_id") or acc.get("id") or acc.get("accountId") or "").strip()
    return ""


def ask_llm_text(system_prompt: str, user_text: str) -> str:
    ua = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}

    if GEMINI_API_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
            payload = {
                "contents": [{"parts": [{"text": f"{system_prompt}\n\nClient message:\n{user_text}"}]}],
                "generationConfig": {"temperature": 0.5, "maxOutputTokens": 280},
            }
            req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=ua)
            with urllib.request.urlopen(req, timeout=45) as res:
                data = json.loads(res.read().decode("utf-8", errors="ignore"))
            parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
            txt = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict)).strip()
            if txt:
                return txt
        except Exception as e:
            print(f"[GEMINI_WARN] {e}", flush=True)

    if GROQ_API_KEY:
        try:
            headers = dict(ua)
            headers["Authorization"] = f"Bearer {GROQ_API_KEY}"
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=json.dumps({
                    "model": "llama-3.3-70b-versatile",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_text},
                    ],
                    "temperature": 0.5,
                    "max_tokens": 280,
                }).encode(),
                headers=headers,
            )
            with urllib.request.urlopen(req, timeout=45) as res:
                data = json.loads(res.read().decode("utf-8", errors="ignore"))
            txt = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
            if txt:
                return txt
        except Exception as e:
            print(f"[GROQ_WARN] {e}", flush=True)

    if CF_API_TOKEN and CF_ACCOUNT_ID:
        try:
            headers = dict(ua)
            headers["Authorization"] = f"Bearer {CF_API_TOKEN}"
            req = urllib.request.Request(
                f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/v1/chat/completions",
                data=json.dumps({
                    "model": "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_text},
                    ],
                    "temperature": 0.5,
                }).encode(),
                headers=headers,
            )
            with urllib.request.urlopen(req, timeout=45) as res:
                data = json.loads(res.read().decode("utf-8", errors="ignore"))
            txt = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
            if txt:
                return txt
        except Exception as e:
            print(f"[CF_WARN] {e}", flush=True)

    return "أهلاً بك 👋 تواصل معنا في الخاص أو عبر واتساب للتفاصيل والطلب."


# ================= 1. معالجة التعليقات (Public Comments) =================
COMMENT_SYSTEM_PROMPT = """أنت مساعد خدمة زبائن لاستوديو تصميم عروض PowerPoint احترافية في الجزائر.
رد على تعليق المشاهد في TikTok برد قصير جداً (سطر واحد فقط، أقل من 15 كلمة) بلهجة جزائرية راقية أو عربية بسيطة.
القواعد:
- لا تذكر أي أسعار في التعليقات العلنية أبداً.
- ادعُ الشخص للتواصل في الخاص (DM) لمعرفة التفاصيل والأسعار والطلب.
- كن ودوداً وطبيعياً بدون إطالة."""


def process_comments(account_id: str, state: dict) -> int:
    replied = set(state.get("replied_comments", []))
    posts_res = zernio_request("GET", f"/inbox/comments?accountId={account_id}")
    if not is_api_ok(posts_res):
        return 0

    posts = posts_res if isinstance(posts_res, list) else (posts_res.get("posts") or posts_res.get("data") or [])
    count = 0
    for post in posts[:10]:
        post_id = str(post.get("_id") or post.get("id") or post.get("postId") or "").strip()
        if not post_id:
            continue
        c_res = zernio_request("GET", f"/inbox/comments/{post_id}?accountId={account_id}")
        if not is_api_ok(c_res):
            continue
        comments = c_res if isinstance(c_res, list) else (c_res.get("comments") or c_res.get("data") or [])
        for c in comments[:15]:
            cid = str(c.get("_id") or c.get("id") or c.get("commentId") or "").strip()
            text = str(c.get("text") or c.get("content") or c.get("message") or "").strip()
            is_owner = bool(c.get("isOwner") or c.get("fromMe") or c.get("direction") == "outbound")
            key = f"{post_id}:{cid}"
            if not cid or not text or is_owner or key in replied or cid in replied:
                continue

            reply_text = ask_llm_text(COMMENT_SYSTEM_PROMPT, text)
            res = zernio_request(
                "POST",
                f"/inbox/comments/{post_id}",
                {"accountId": account_id, "commentId": cid, "message": reply_text, "text": reply_text},
            )
            if is_api_ok(res):
                replied.add(key)
                count += 1
                tg_notify(f"💬 رد تلقائي على تعليق TikTok:\n• التعليق: {text[:120]}\n• الرد: {reply_text}")

    state["replied_comments"] = list(replied)
    return count


# ================= 2. معالجة الرسائل الخاصة (Direct Messages) =================
DM_SYSTEM_PROMPT = f"""أنت مسؤول المبيعات وخدمة الزبائن لاستوديو تصميم عروض PowerPoint احترافية في الجزائر.
معلومات الخدمة الثابتة:
- الأسعار: 1000 دج لأول 10 شرائح، و+200 دج لكل 5 شرائح إضافية.
- اللغات المتوفرة: العربية، الفرنسية، الإنجليزية.
- الدفع: عبر BaridiMob (RIP: {BARIDIMOB_RIP}) — أرسل الـ RIP فقط عندما يؤكد الزبون أنه يريد الطلب أو يسأل عن طريقة الدفع.
- رابط واتساب البديل لإرسال الملفات الكبيرة: {WHATSAPP_LINK}

قواعد الرد:
- رد بنفس لغة الزبون (عربية / دارجة جزائرية مهذبة / فرنسية / إنجليزية).
- كن مختصراً وواضحاً (3 إلى 5 أسطر كحد أقصى).
- إذا سأل عن السعر أو التفاصيل: اشرح التسعيرة واطلب منه (1. الموضوع، 2. اللغة، 3. عدد الشرائح، 4. موعد التسليم).
- لا تخترع أي خدمات غير موجودة."""


def process_dms(account_id: str, state: dict) -> int:
    replied = set(state.get("replied_messages", []))
    conv_res = zernio_request("GET", f"/inbox/conversations?accountId={account_id}")
    if not is_api_ok(conv_res):
        return 0

    convs = conv_res if isinstance(conv_res, list) else (conv_res.get("conversations") or conv_res.get("data") or [])
    count = 0
    for conv in convs[:15]:
        conv_id = str(conv.get("_id") or conv.get("id") or conv.get("conversationId") or "").strip()
        if not conv_id:
            continue
        msg_res = zernio_request("GET", f"/inbox/conversations/{conv_id}/messages?accountId={account_id}")
        if not is_api_ok(msg_res):
            continue
        msgs = msg_res if isinstance(msg_res, list) else (msg_res.get("messages") or msg_res.get("data") or [])
        if not msgs:
            continue

        last_msg = msgs[-1]
        mid = str(last_msg.get("_id") or last_msg.get("id") or last_msg.get("messageId") or "").strip()
        text = str(last_msg.get("text") or last_msg.get("content") or last_msg.get("message") or "").strip()
        direction = str(last_msg.get("direction") or "").lower()
        is_outbound = bool(last_msg.get("fromMe") or last_msg.get("isOwner") or direction in ("outbound", "sent"))
        key = f"{conv_id}:{mid}"

        if not mid or not text or is_outbound or key in replied or mid in replied:
            continue

        history_lines = []
        for m in msgs[-4:]:
            role = "الاستوديو" if (m.get("fromMe") or str(m.get("direction", "")).lower() in ("outbound", "sent")) else "الزبون"
            m_txt = str(m.get("text") or m.get("content") or m.get("message") or "").strip()
            if m_txt:
                history_lines.append(f"{role}: {m_txt}")
        context = "\n".join(history_lines)

        reply_text = ask_llm_text(DM_SYSTEM_PROMPT, context)
        send_res = zernio_request(
            "POST",
            f"/inbox/conversations/{conv_id}/messages",
            {"accountId": account_id, "message": reply_text, "text": reply_text},
        )
        if is_api_ok(send_res):
            replied.add(key)
            count += 1
            zernio_request("POST", f"/inbox/conversations/{conv_id}/read", {"accountId": account_id})
            sender = conv.get("participantName") or conv.get("username") or conv_id[:10]
            tg_notify(f"📩 رسالة زبون جديدة على TikTok ({sender}):\n• الزبون: {text[:250]}\n\n🤖 رد البوت:\n{reply_text}")

    state["replied_messages"] = list(replied)
    return count


def main():
    if not ZERNIO_API_KEY:
        print("ZERNIO_API_KEY is missing.", flush=True)
        return
    account_id = get_tiktok_account_id()
    if not account_id:
        print("No connected TikTok account found in Zernio.", flush=True)
        return

    state = load_state()
    c_cnt = process_comments(account_id, state)
    d_cnt = process_dms(account_id, state)
    save_state(state)
    print(f"[{datetime.now(timezone.utc).isoformat()}] Done — Comments replied: {c_cnt}, DMs replied: {d_cnt}", flush=True)


if __name__ == "__main__":
    main()
