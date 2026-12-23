import os
import re
import io
import json
import math
import time
import base64
import random
import argparse
import subprocess
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageOps

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls

# ================= إعدادات البيئة =================
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
SAMBANOVA_API_KEY = os.getenv("SAMBANOVA_API_KEY", "").strip()
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "").strip()
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
CF_API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
CF_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
WHATSAPP_LINK = os.getenv("WHATSAPP_LINK", "").strip() or "الرابط في البايو"

ZERNIO_BASE_URL = "https://zernio.com/api/v1"
ZERNIO_API_KEY = os.getenv("ZERNIO_API_KEY", "").strip()
ZERNIO_ACCOUNT_ID = os.getenv("ZERNIO_ACCOUNT_ID", "").strip()
TIKTOK_PUBLISH_MODE = os.getenv("TIKTOK_PUBLISH_MODE", "direct").strip() or "direct"

BARIDIMOB_RIP = "00799999002910315844"
OUTPUT_ROOT = Path("pptx_studio")
LOG_FILE = OUTPUT_ROOT / "studio_log.json"
MUSIC_DIR = Path("assets/music")

UA_HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

DESIGN_PLAYBOOK = """CINEMATIC EDITORIAL DESIGN PLAYBOOK (STRICT):
1. Visual Hierarchy: Every slide must have ONE bold focal point (a full-bleed cinematic photo, a floating cutout hero object, a giant KPI, or a clean chart).
2. 45% Whitespace Rule: Keep text ultra-concise (max 9 words per card/bullet, max 5 words per heading).
3. Action Titles: Chart and data slides must state the insight directly (e.g., 'Usage grew 64% in 2 years').
4. Never output paragraphs. Use cinematic layouts: full_bleed_hero, morph_spotlight, bento_grid, kpi_cards, chart, timeline, comparison_table, big_quote.
5. Strict Anti-Repetition: Never use the same layout twice in a row."""

THEMES = [
    {
        "name": "Obsidian Cyan",
        "palette_prompt": "deep midnight navy #0B1120 and electric cyan #38BDF8 accents, cinematic studio lighting",
        "bg": (11, 17, 32), "card": (22, 33, 56), "accent": (56, 189, 248), "accent2": (129, 140, 248),
        "text": (248, 250, 252), "muted": (148, 163, 184),
    },
    {
        "name": "Clean Swiss Editorial",
        "palette_prompt": "crisp off-white #F8FAFC background, bold cobalt blue #2563EB and slate accents, ultra-clean editorial photography",
        "bg": (248, 250, 252), "card": (255, 255, 255), "accent": (37, 99, 235), "accent2": (15, 23, 42),
        "text": (15, 23, 42), "muted": (100, 116, 139),
    },
    {
        "name": "Carbon Amber",
        "palette_prompt": "matte charcoal #141418 and warm gold amber #F59E0B highlights, luxury cinematic dark aesthetic",
        "bg": (20, 20, 24), "card": (34, 34, 42), "accent": (245, 158, 11), "accent2": (251, 191, 36),
        "text": (250, 250, 250), "muted": (161, 161, 170),
    },
    {
        "name": "Forest Mint",
        "palette_prompt": "deep dark pine green #071F1A and crisp mint emerald #10B981 accents, modern editorial tech lighting",
        "bg": (7, 31, 26), "card": (14, 52, 44), "accent": (16, 185, 129), "accent2": (52, 211, 153),
        "text": (240, 253, 250), "muted": (153, 246, 228),
    },
    {
        "name": "Royal Slate Violet",
        "palette_prompt": "deep obsidian indigo #111026 and luminous soft violet #A78BFA accents, futuristic minimalist editorial style",
        "bg": (17, 16, 38), "card": (30, 27, 64), "accent": (167, 139, 250), "accent2": (196, 181, 253),
        "text": (248, 250, 252), "muted": (165, 180, 252),
    },
    {
        "name": "Warm Sand Terracotta",
        "palette_prompt": "warm minimalist sand #FBF8F3 background, rich terracotta #D95D39 and deep charcoal accents, magazine editorial aesthetic",
        "bg": (251, 248, 243), "card": (255, 255, 255), "accent": (217, 93, 57), "accent2": (41, 37, 36),
        "text": (28, 25, 23), "muted": (120, 113, 108),
    },
]

TRANSITIONS = ["push", "cover", "fade", "wipe"]
XFADE_LIST = ["smoothleft", "fade", "slideleft", "wipeleft"]

ANIM_PRESETS = [
    {"preset_id": "10", "filter": "fade", "subtype": "0", "dur": "450"},
    {"preset_id": "2",  "filter": "",     "subtype": "4", "dur": "500"},
    {"preset_id": "1",  "filter": "",     "subtype": "8", "dur": "480"},
    {"preset_id": "23", "filter": "",     "subtype": "1", "dur": "520"},
]

_REMBG_SESSION = None


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def calculate_price_da(pages: int) -> int:
    if pages <= 10:
        return 1000
    return 1000 + math.ceil((pages - 10) / 5) * 200


def has_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF]", str(text)))


def shape_for_matplotlib(text: str) -> str:
    s = str(text)
    if has_arabic(s):
        return get_display(arabic_reshaper.reshape(s))
    return s


def find_font(bold: bool = True) -> str:
    preferred = (
        ["Tajawal-Bold.ttf", "Cairo-Bold.ttf", "NotoSansArabic-Bold.ttf", "Amiri-Bold.ttf", "DejaVuSans-Bold.ttf"]
        if bold else
        ["Tajawal-Regular.ttf", "Cairo-Regular.ttf", "NotoSansArabic-Regular.ttf", "Amiri-Regular.ttf", "DejaVuSans.ttf"]
    )
    for pat in preferred:
        for base in (Path("/usr/share/fonts"), Path.home() / ".local/share/fonts"):
            if base.exists():
                found = list(base.rglob(pat))
                if found:
                    return str(found[0])
    return ""


def load_log() -> dict:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    if LOG_FILE.exists():
        try:
            return json.loads(LOG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"projects": [], "orders": []}


def save_log(data: dict):
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    LOG_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def parse_json_safe(raw: str) -> dict:
    txt = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", txt, flags=re.DOTALL)
    if fence:
        txt = fence.group(1).strip()
    start, end = txt.find("{"), txt.rfind("}")
    if start != -1 and end != -1 and end > start:
        txt = txt[start:end + 1]
    return json.loads(txt)


# ================= البحث الحقيقي + جلب الصور (Tavily) =================
def tavily_search(query: str, max_results: int = 4, include_images: bool = False) -> tuple[str, list[str], list[str]]:
    if not TAVILY_API_KEY or not query:
        return "No live web search available.", [], []
    payload = {
        "api_key": TAVILY_API_KEY,
        "query": query,
        "search_depth": "basic",
        "max_results": max_results,
        "include_answer": True,
        "include_images": include_images,
    }
    req = urllib.request.Request(
        "https://api.tavily.com/search",
        data=json.dumps(payload).encode(),
        headers=UA_HEADERS,
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as res:
            data = json.loads(res.read().decode("utf-8", errors="ignore"))
        facts = [f"Summary: {data['answer']}"] if data.get("answer") else []
        refs = []
        for r in data.get("results", [])[:max_results]:
            facts.append(f"- {r.get('title')}: {str(r.get('content', ''))[:240]}")
            if r.get("url"):
                refs.append(f"{str(r.get('title', 'Source'))[:55]} | {r['url']}")
        imgs = [u for u in (data.get("images") or []) if isinstance(u, str) and u.startswith("http")]
        return "\n".join(facts)[:2200], refs, imgs
    except Exception as e:
        print(f"[TAVILY_WARN] {e}")
        return "Web search unavailable.", [], []


def download_valid_image(url: str, out_path: Path, min_w: int = 640) -> Path | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA_HEADERS["User-Agent"]})
        with urllib.request.urlopen(req, timeout=18) as res:
            raw = res.read()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        if im.width < min_w or im.height < 360:
            return None
        im.save(out_path, format="JPEG", quality=92)
        return out_path
    except Exception:
        return None


def make_fullbleed_bg(src_img: Path, out_path: Path, dark_rgb: tuple, direction: str = "bottom") -> Path:
    im = Image.open(src_img).convert("RGB")
    im = ImageOps.fit(im, (1920, 1080), method=Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    r, g, b = dark_rgb
    if direction == "bottom":
        for y in range(1080):
            alpha = int(60 + 180 * ((y / 1080) ** 1.4))
            draw.line([(0, y), (1920, y)], fill=(r, g, b, min(235, alpha)))
    elif direction == "left":
        for x in range(1920):
            alpha = int(225 * (1 - (x / 1920)) ** 1.2) + 35
            draw.line([(x, 0), (x, 1080)], fill=(r, g, b, min(235, alpha)))
    else:
        for x in range(1920):
            alpha = int(225 * ((x / 1920) ** 1.2)) + 35
            draw.line([(x, 0), (x, 1080)], fill=(r, g, b, min(235, alpha)))
    merged = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
    merged.save(out_path, format="JPEG", quality=92)
    return out_path


def make_cutout_png(src_img: Path, out_path: Path) -> Path | None:
    global _REMBG_SESSION
    try:
        from rembg import remove, new_session
        if _REMBG_SESSION is None:
            _REMBG_SESSION = new_session("u2netp")
        raw = src_img.read_bytes()
        cut = remove(raw, session=_REMBG_SESSION)
        im = Image.open(io.BytesIO(cut)).convert("RGBA")
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        im.save(out_path, format="PNG")
        return out_path
    except Exception as e:
        print(f"[REMBG_WARN] {e}")
        return None


def fetch_or_generate_photo(query: str, theme: dict, out_path: Path, prefer_real: bool = True) -> Path | None:
    if prefer_real and TAVILY_API_KEY and query:
        _, _, imgs = tavily_search(f"{query} high resolution photography", max_results=3, include_images=True)
        for u in imgs[:5]:
            got = download_valid_image(u, out_path)
            if got:
                return got
    return generate_cf_image(query, theme, out_path)


# ================= محرك مجلس النماذج (6 مزوّدين) =================
def pick_openai_model(models_url: str, api_key: str, fallback: str, preferred_patterns: tuple) -> str:
    try:
        req = urllib.request.Request(
            models_url,
            headers={"Authorization": f"Bearer {api_key}", "User-Agent": UA_HEADERS["User-Agent"]},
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


def call_openai_json(url: str, api_key: str, model: str, prompt: str, extra_headers=None, timeout: int = 75) -> dict:
    headers = dict(UA_HEADERS)
    headers["Authorization"] = f"Bearer {api_key}"
    if extra_headers:
        headers.update(extra_headers)
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt + "\nReturn ONLY valid JSON."}],
        "temperature": 0.65,
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as res:
        content = json.loads(res.read().decode("utf-8", errors="ignore"))["choices"][0]["message"]["content"]
    return parse_json_safe(content)


def call_gemini_json(prompt: str) -> dict:
    model_name = "models/gemini-2.5-flash"
    try:
        list_req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}",
            headers={"User-Agent": UA_HEADERS["User-Agent"]},
        )
        with urllib.request.urlopen(list_req, timeout=20) as r:
            models = json.loads(r.read().decode()).get("models", [])
        model_name = next(
            (
                m["name"] for m in models
                if "generateContent" in (m.get("supportedGenerationMethods") or [])
                and re.search(r"flash", m.get("name", ""), re.I)
                and not re.search(r"tts|image|audio|embedding|live", m.get("name", ""), re.I)
            ),
            model_name,
        )
    except Exception:
        pass

    url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={GEMINI_API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=UA_HEADERS)
    with urllib.request.urlopen(req, timeout=90) as res:
        data = json.loads(res.read().decode("utf-8", errors="ignore"))
    return parse_json_safe(data["candidates"][0]["content"]["parts"][0]["text"])


def ask_llm_json(prompt: str, order: tuple = ("gemini", "sambanova", "groq", "nvidia", "openrouter", "cloudflare")) -> dict:
    errors = []
    for provider in order:
        try:
            if provider == "gemini" and GEMINI_API_KEY:
                return call_gemini_json(prompt)
            if provider == "sambanova" and SAMBANOVA_API_KEY:
                m = pick_openai_model("https://api.sambanova.ai/v1/models", SAMBANOVA_API_KEY, "Meta-Llama-3.3-70B-Instruct", (r"llama-4", r"qwen", r"deepseek", r"llama-3\.3"))
                return call_openai_json("https://api.sambanova.ai/v1/chat/completions", SAMBANOVA_API_KEY, m, prompt)
            if provider == "groq" and GROQ_API_KEY:
                m = pick_openai_model("https://api.groq.com/openai/v1/models", GROQ_API_KEY, "llama-3.3-70b-versatile", (r"llama-4", r"qwen", r"llama-3\.3", r"deepseek"))
                return call_openai_json("https://api.groq.com/openai/v1/chat/completions", GROQ_API_KEY, m, prompt)
            if provider == "nvidia" and NVIDIA_API_KEY:
                m = pick_openai_model("https://integrate.api.nvidia.com/v1/models", NVIDIA_API_KEY, "meta/llama-3.3-70b-instruct", (r"llama-4", r"qwen", r"deepseek", r"llama-3\.3"))
                return call_openai_json("https://integrate.api.nvidia.com/v1/chat/completions", NVIDIA_API_KEY, m, prompt)
            if provider == "openrouter" and OPENROUTER_API_KEY:
                return call_openai_json(
                    "https://openrouter.ai/api/v1/chat/completions",
                    OPENROUTER_API_KEY,
                    "openrouter/free",
                    prompt,
                    {"HTTP-Referer": "https://github.com/haithem-feb/haithem-agents", "X-Title": "Haithem PPTX Factory"},
                )
            if provider == "cloudflare" and CF_API_TOKEN and CF_ACCOUNT_ID:
                return call_openai_json(
                    f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/v1/chat/completions",
                    CF_API_TOKEN,
                    "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
                    prompt,
                )
        except Exception as e:
            errors.append(f"{provider}: {e}")
            print(f"[LLM_FALLBACK] {provider} failed: {e}")
            time.sleep(1)
    raise RuntimeError("All LLM providers failed: " + " | ".join(errors))


def generate_cf_image(prompt: str, theme: dict, out_path: Path, isolated_object: bool = False) -> Path | None:
    if not (CF_API_TOKEN and CF_ACCOUNT_ID and prompt):
        return None
    if isolated_object:
        full_prompt = f"single centered 3D editorial render of {prompt[:180]}, isolated on a pure solid white background, studio lighting, crisp edges, no text, no watermark"
    else:
        full_prompt = f"cinematic wide editorial photograph of {prompt[:220]}, {theme['palette_prompt']}, dramatic lighting, ultra sharp, no text, no letters, no watermark"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    for model in ("@cf/black-forest-labs/flux-1-schnell", "@cf/stabilityai/stable-diffusion-xl-base-1.0"):
        url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/{model}"
        req = urllib.request.Request(url, data=json.dumps({"prompt": full_prompt[:420]}).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                raw = res.read()
                ctype = (res.headers.get("Content-Type") or "").lower()
            if "application/json" in ctype or raw.lstrip().startswith(b"{"):
                b64 = json.loads(raw.decode("utf-8", errors="ignore")).get("result", {}).get("image")
                if not b64:
                    continue
                img_bytes = base64.b64decode(b64)
            else:
                img_bytes = raw
            out_path.write_bytes(img_bytes)
            return out_path
        except Exception as e:
            print(f"[CF_IMG_ERR] {model}: {e}")
    return None


def generate_chart_image(chart_data: dict, theme: dict, out_path: Path) -> Path | None:
    labels = chart_data.get("labels") or []
    values = chart_data.get("values") or []
    if not labels or not values or len(labels) != len(values):
        return None
    try:
        bg_hex = "#%02x%02x%02x" % theme["bg"]
        acc_hex = "#%02x%02x%02x" % theme["accent"]
        txt_hex = "#%02x%02x%02x" % theme["text"]
        font_path = find_font(bold=True)
        fp = font_manager.FontProperties(fname=font_path) if font_path else None

        fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=180)
        fig.patch.set_facecolor(bg_hex)
        ax.set_facecolor(bg_hex)
        shaped_labels = [shape_for_matplotlib(str(lb)[:16]) for lb in labels[:5]]
        num_vals = [float(v) for v in values[:5]]

        bars = ax.bar(shaped_labels, num_vals, color=acc_hex, width=0.52, edgecolor="none")
        ax.grid(axis="y", linestyle="--", alpha=0.18, color=txt_hex)
        ax.set_axisbelow(True)
        ax.tick_params(colors=txt_hex, labelsize=10)
        if fp:
            for tick in ax.get_xticklabels():
                tick.set_fontproperties(fp)
                tick.set_fontsize(11)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("bottom", "left"):
            ax.spines[spine].set_color(txt_hex)
            ax.spines[spine].set_alpha(0.4)

        title_str = shape_for_matplotlib(str(chart_data.get("title", ""))[:46])
        if fp:
            ax.set_title(title_str, color=txt_hex, fontproperties=fp, fontsize=14, pad=14)
        else:
            ax.set_title(title_str, color=txt_hex, fontsize=13, pad=14)

        for bar, val in zip(bars, num_vals):
            ax.text(bar.get_x() + bar.get_width() / 2, val, f"{val:g}", ha="center", va="bottom", color=txt_hex, fontsize=11, fontweight="bold")
        plt.tight_layout()
        plt.savefig(out_path, facecolor=bg_hex)
        plt.close(fig)
        return out_path
    except Exception as e:
        print(f"[CHART_ERR] {e}")
        return None


# ================= الوكيل 0: Trend & Competitor Scout =================
def agent_trend_scout(custom_topic: str, custom_lang: str, used_topics: list[str]) -> dict:
    lang = custom_lang or random.choice(["Arabic", "French", "English"])
    trend_facts, _, _ = tavily_search("TikTok viral PowerPoint presentation design trends students 2026 aesthetic hooks", max_results=3)
    comp_facts, _, _ = tavily_search("مواضيع بحوث جامعية مطلوبة 2026 تصميم عروض بوربوينت تيك توك الجزائر", max_results=3)
    avoid = ", ".join(used_topics[-12:]) or "None"

    if custom_topic:
        return {
            "chosen_topic": custom_topic,
            "language": lang,
            "angle": "Cinematic editorial slide showcase",
            "music_query": "lofi chill beat",
        }

    prompt = f"""You are a TikTok Growth & Competitor Analyst for a PowerPoint design studio in Algeria.
Analyze these live trend & competitor findings:
{trend_facts}
{comp_facts}

Target presentation language: {lang}
Avoid repeating these topics: {avoid}

Choose a SPECIFIC, visually rich university/business topic (e.g., SpaceX & Reusable Rockets, AI in Cardiology, Maritime Logistics, Renewable Energy Transition, FinTech in North Africa, Cybersecurity 2026).
Return strictly valid JSON:
{{
  "chosen_topic": "Specific compelling topic in {lang}",
  "language": "{lang}",
  "angle": "Why this visual showcase stops viewers from scrolling",
  "music_query": "2-to-4 word English music mood label"
}}"""
    return ask_llm_json(prompt)


# ================= الوكيل 1: Creative Director =================
def pick_non_repeating_theme(last_theme_name: str) -> dict:
    pool = [t for t in THEMES if t["name"] != last_theme_name] or THEMES
    return random.choice(pool)


def agent_creative_director(trend_brief: dict, pages: int, last_theme_name: str = "") -> dict:
    lang = trend_brief["language"]
    topic = trend_brief["chosen_topic"]
    theme = pick_non_repeating_theme(last_theme_name)
    research_facts, refs, _ = tavily_search(f"{topic} statistics 2025 2026 report", max_results=4)
    content_slides_count = max(4, pages - 2)

    prompt = f"""You are the Lead Presentation Designer & Copywriter at a top agency.
Topic: {topic}
Language: {lang}
Visual Art Direction: {theme['name']}
Verified Facts & Real Numbers (use these, never invent fake stats):
{research_facts}

{DESIGN_PLAYBOOK}

ANTI-AI WRITING RULES (STRICT):
- Write like a sharp human strategist, NOT a chatbot.
- NEVER use clichés like "تطور ملحوظ", "نموذج ريادي", "في ظل التطور المتسارع", "In today's fast-paced world".
- Every card/bullet must be concrete and punchy (MAX 9 words per item).
- Every slide heading: MAX 5 words.

Return strictly valid JSON:
{{
  "title": "Sharp modern title in {lang} (max 6 words)",
  "subtitle": "Concrete value subtitle in {lang} (max 10 words)",
  "language": "{lang}",
  "cover_photo_query": "2-to-5 word English real photo search query for full-bleed cover (e.g. 'cargo ship ocean aerial' or 'modern hospital doctor')",
  "hero_object_prompt": "Single iconic 3D object representing {topic} (e.g. 'anatomical glowing heart', 'space rocket', 'futuristic microchip')",
  "tiktok_caption": "Short, clean Arabic/Darja TikTok caption (1-2 lines) WITHOUT prices. Invite DM ('تواصلوا معنا في الخاص للتفاصيل أو الطلب 📩'), plus 4 hashtags",
  "slides": [
    {{
      "layout": "morph_spotlight | full_bleed_hero | bento_grid | kpi_cards | chart | timeline | comparison_table | big_quote",
      "heading": "Max 5 words",
      "photo_query": "Short English real photo query (for full_bleed_hero)",
      "cards": [{{"title": "3 words", "body": "max 9 words"}}, {{"title": "3 words", "body": "max 9 words"}}, {{"title": "3 words", "body": "max 9 words"}}],
      "bullets": ["max 9 words", "max 9 words", "max 9 words"],
      "kpis": [{{"value": "74%", "label": "short label"}}, {{"value": "3.2x", "label": "short label"}}, {{"value": "2026", "label": "short label"}}],
      "chart": {{"title": "Insight-driven short chart title", "labels": ["A", "B", "C", "D"], "values": [22, 48, 67, 89]}},
      "quote": {{"text": "Powerful 1-sentence key insight (max 15 words)", "author": "Short source or role"}},
      "table": {{"headers": ["Criteria", "Option A", "Option B"], "rows": [["Speed", "High", "Low"], ["Cost", "Optimal", "High"], ["Impact", "92%", "48%"]]}}
    }}
  ]
}}
Generate exactly {content_slides_count} content slides. Include at least 2 `morph_spotlight` slides (so the cutout hero object morphs across slides) and at least 2 `full_bleed_hero` cinematic photo slides. NEVER repeat the same layout twice in a row."""
    plan = ask_llm_json(prompt, order=("gemini", "sambanova", "groq", "nvidia", "openrouter", "cloudflare"))
    plan["theme"] = theme
    plan["references"] = refs
    plan["trend_brief"] = trend_brief
    return plan


# ================= الوكيل 1.5: Council Critic =================
def agent_council_critic(plan: dict) -> dict:
    if not (GROQ_API_KEY or NVIDIA_API_KEY or SAMBANOVA_API_KEY):
        return plan
    editable = {k: plan.get(k) for k in ("title", "subtitle", "language", "cover_photo_query", "hero_object_prompt", "tiktok_caption", "slides")}
    prompt = f"""You are a ruthless Presentation Editor & TikTok Growth Critic.
Review and polish this JSON slide deck plan:
{json.dumps(editable, ensure_ascii=False)}

STRICT RULES:
1. Keep the EXACT JSON schema, keys, slide count, and language ({editable['language']}).
2. Shorten any heading (>5 words) or bullet/card (>9 words) so slides look ultra-clean.
3. For any `chart` slide, make sure `bullets` has 3 sharp short takeaways (never leave empty).
4. Make `tiktok_caption` natural Arabic/Darja (1-2 lines + 4 hashtags), NO prices, invite DM ('تواصلوا معنا في الخاص للتفاصيل أو الطلب 📩').
5. Ensure no two consecutive slides share the same `layout`.
Return ONLY the improved valid JSON object."""
    try:
        polished = ask_llm_json(prompt, order=("groq", "nvidia", "sambanova", "openrouter"))
        if isinstance(polished, dict) and isinstance(polished.get("slides"), list) and len(polished["slides"]) >= 4:
            polished["theme"] = plan["theme"]
            polished["references"] = plan["references"]
            polished["trend_brief"] = plan["trend_brief"]
            print("[COUNCIL_CRITIC] Plan polished successfully.")
            return polished
    except Exception as e:
        print(f"[COUNCIL_CRITIC_SKIP] {e}")
    return plan


# ================= الوكيل 2: Cinematic PPTX Designer (Full-Bleed + Cutout + Morph) =================
def add_slide_transition(slide, transition_name: str, use_morph: bool = False):
    if use_morph:
        p14_ns = "http://schemas.microsoft.com/office/powerpoint/2010/main"
        xml = (
            f'<p:transition {nsdecls("p")} xmlns:p14="{p14_ns}" spd="med">'
            f'<p14:morph option="byObject"/>'
            f'</p:transition>'
        )
        slide._element.append(parse_xml(xml))
        return
    xml = f'<p:transition {nsdecls("p")} spd="med"><p:{transition_name}/></p:transition>'
    slide._element.append(parse_xml(xml))


def add_entrance_animations(slide, shape_ids: list[int], preset_idx: int = 0):
    if not shape_ids:
        return
    preset = ANIM_PRESETS[preset_idx % len(ANIM_PRESETS)]
    par_blocks = []
    cid = 3
    for i, spid in enumerate(shape_ids[:10]):
        node_type = "withEffect" if i == 0 else "afterEffect"
        delay = 0 if i == 0 else 150
        anim_tag = (
            f'<p:animEffect transition="in" filter="{preset["filter"]}"><p:cBhvr><p:cTn id="{cid+4}" dur="{preset["dur"]}"/>'
            f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:animEffect>'
            if preset["filter"] else ""
        )
        par_blocks.append(
            f'<p:par><p:cTn id="{cid}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
            f'<p:childTnLst><p:par><p:cTn id="{cid+1}" fill="hold"><p:stCondLst><p:cond delay="{delay}"/></p:stCondLst>'
            f'<p:childTnLst><p:par><p:cTn id="{cid+2}" presetID="{preset["preset_id"]}" presetClass="entr" presetSubtype="{preset["subtype"]}" fill="hold" nodeType="{node_type}">'
            f'<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
            f'<p:set><p:cBhvr><p:cTn id="{cid+3}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
            f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:to><p:strVal val="visible"/></p:to></p:set>'
            f'{anim_tag}'
            f'</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>'
        )
        cid += 5

    timing_xml = (
        f'<p:timing {nsdecls("p")}><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot">'
        f'<p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq">'
        f'<p:childTnLst>{"".join(par_blocks)}</p:childTnLst></p:cTn>'
        f'<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
        f'<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>'
        f'</p:seq></p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>'
    )
    slide._element.append(parse_xml(timing_xml))


def set_rtl(paragraph, is_rtl: bool, center: bool = False):
    if is_rtl:
        pPr = paragraph._p.get_or_add_pPr()
        pPr.set("rtl", "1")
    paragraph.alignment = PP_ALIGN.CENTER if center else (PP_ALIGN.RIGHT if is_rtl else PP_ALIGN.LEFT)


def fit_pt(text: str, base: int, max_c: int) -> int:
    if len(text) > max_c * 1.4:
        return max(13, base - 6)
    if len(text) > max_c:
        return max(14, base - 3)
    return base


def add_rounded_card(slide, x, y, w, h, fill_rgb, border_rgb=None, shadow_rgb=None):
    if shadow_rgb:
        sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x + Inches(0.08), y + Inches(0.1), w, h)
        sh.adjustments[0] = 0.08
        sh.fill.solid()
        sh.fill.fore_color.rgb = shadow_rgb
        sh.line.fill.background()
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    shp.adjustments[0] = 0.08
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_rgb
    if border_rgb:
        shp.line.color.rgb = border_rgb
        shp.line.width = Pt(1.2)
    else:
        shp.line.fill.background()
    return shp


def add_badge_circle(slide, x, y, size, text, fill_rgb, text_rgb):
    dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, x, y, size, size)
    dot.fill.solid()
    dot.fill.fore_color.rgb = fill_rgb
    dot.line.fill.background()
    tf = dot.text_frame
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    dp = tf.paragraphs[0]
    dp.text = text
    dp.font.name = "DejaVu Sans"
    dp.font.size = Pt(15)
    dp.font.bold = True
    dp.font.color.rgb = text_rgb
    dp.alignment = PP_ALIGN.CENTER
    return dot


def add_hero_picture(slide, img_path: Path, x, y, max_w, max_h):
    im = Image.open(img_path)
    ratio = im.width / max(1, im.height)
    w, h = max_w, max_w / ratio
    if h > max_h:
        h = max_h
        w = max_h * ratio
    pic = slide.shapes.add_picture(str(img_path), x + (max_w - w) / 2, y + (max_h - h) / 2, width=w, height=h)
    pic.name = "!!hero"  # يفعّل حركة الـ Morph التلقائية في PowerPoint
    return pic


def agent_pptx_designer(plan: dict, work_dir: Path, out_pptx: Path) -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    theme = plan["theme"]
    bg_rgb = RGBColor(*theme["bg"])
    card_rgb = RGBColor(*theme["card"])
    acc_rgb = RGBColor(*theme["accent"])
    txt_rgb = RGBColor(*theme["text"])
    mut_rgb = RGBColor(*theme["muted"])
    white_rgb = RGBColor(248, 250, 252)
    shadow_rgb = RGBColor(max(0, theme["bg"][0] - 8), max(0, theme["bg"][1] - 8), max(0, theme["bg"][2] - 8))
    is_rtl = plan.get("language", "").lower().startswith("ar")
    font_name = "Tajawal" if is_rtl else "DejaVu Sans"
    trans = random.choice(TRANSITIONS)

    # تجهيز العنصر البطل المقصوص (Cutout Hero Object) لاستخدامه في الـ Morph
    hero_raw = generate_cf_image(plan.get("hero_object_prompt", plan.get("title", "")), theme, work_dir / "hero_raw.png", isolated_object=True)
    hero_cutout = make_cutout_png(hero_raw, work_dir / "hero_cutout.png") if hero_raw and hero_raw.exists() else None
    hero_asset = hero_cutout if (hero_cutout and hero_cutout.exists()) else hero_raw

    # 1) الغلاف السينمائي Full-Bleed
    s0 = prs.slides.add_slide(blank)
    s0.background.fill.solid()
    s0.background.fill.fore_color.rgb = bg_rgb
    add_slide_transition(s0, trans, use_morph=False)
    anim_ids = []

    cover_raw = fetch_or_generate_photo(plan.get("cover_photo_query", plan.get("title", "")), theme, work_dir / "cover_raw.jpg", prefer_real=True)
    is_fullbleed_cover = False
    if cover_raw and cover_raw.exists():
        fb_cover = make_fullbleed_bg(cover_raw, work_dir / "cover_fb.jpg", (10, 14, 24), direction="bottom")
        s0.shapes.add_picture(str(fb_cover), Inches(0), Inches(0), width=Inches(13.333), height=Inches(7.5))
        is_fullbleed_cover = True

    cover_txt_rgb = white_rgb if is_fullbleed_cover else txt_rgb
    cover_mut_rgb = RGBColor(215, 224, 238) if is_fullbleed_cover else mut_rgb

    if hero_asset and hero_asset.exists():
        hx_pos = Inches(0.8) if is_rtl else Inches(8.1)
        hpic = add_hero_picture(s0, hero_asset, hx_pos, Inches(1.4), Inches(4.4), Inches(4.4))
        anim_ids.append(hpic.shape_id)
        txt_x, txt_w = (Inches(5.5), Inches(7.0)) if is_rtl else (Inches(0.9), Inches(7.0))
    else:
        txt_x, txt_w = Inches(0.9), Inches(11.5)

    tb = s0.shapes.add_textbox(txt_x, Inches(2.5), txt_w, Inches(3.8))
    tf = tb.text_frame
    tf.word_wrap = True
    t_txt = str(plan.get("title", "Presentation"))[:85]
    p = tf.paragraphs[0]
    p.text = t_txt
    p.font.name = font_name
    p.font.size = Pt(fit_pt(t_txt, 48, 28))
    p.font.bold = True
    p.font.color.rgb = cover_txt_rgb
    set_rtl(p, is_rtl)

    p2 = tf.add_paragraph()
    p2.text = str(plan.get("subtitle", ""))[:110]
    p2.font.name = font_name
    p2.font.size = Pt(21)
    p2.font.color.rgb = cover_mut_rgb
    p2.space_before = Pt(18)
    set_rtl(p2, is_rtl)
    anim_ids.append(tb.shape_id)
    add_entrance_animations(s0, anim_ids, preset_idx=0)

    # 2) شرائح المحتوى
    prev_layout = ""
    morph_step = 0
    for idx, sl in enumerate(plan.get("slides", []), start=2):
        slide = prs.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = bg_rgb
        layout = sl.get("layout", "bento_grid")
        if layout == prev_layout:
            layout = "bento_grid" if layout != "bento_grid" else "kpi_cards"
        prev_layout = layout

        use_morph = (layout == "morph_spotlight")
        add_slide_transition(slide, trans, use_morph=use_morph)
        s_anim = []

        cards = sl.get("cards") or [{"title": f"0{i+1}", "body": b} for i, b in enumerate((sl.get("bullets") or [])[:3])]
        bullets = [str(b)[:100] for b in (sl.get("bullets") or [])[:3] if str(b).strip()]
        h_txt = str(sl.get("heading", ""))[:60]

        # تخطيط سينمائي 1: Full-Bleed Photo Hero
        if layout == "full_bleed_hero":
            raw_p = fetch_or_generate_photo(sl.get("photo_query", h_txt), theme, work_dir / f"fb_raw_{idx}.jpg", prefer_real=True)
            if raw_p and raw_p.exists():
                fb_p = make_fullbleed_bg(raw_p, work_dir / f"fb_{idx}.jpg", (10, 14, 24), direction=("right" if is_rtl else "left"))
                slide.shapes.add_picture(str(fb_p), Inches(0), Inches(0), width=Inches(13.333), height=Inches(7.5))
                tx = Inches(5.3) if is_rtl else Inches(0.85)
                htb = slide.shapes.add_textbox(tx, Inches(1.3), Inches(7.2), Inches(1.5))
                htf = htb.text_frame
                htf.word_wrap = True
                hp = htf.paragraphs[0]
                hp.text = h_txt
                hp.font.name = font_name
                hp.font.size = Pt(fit_pt(h_txt, 40, 26))
                hp.font.bold = True
                hp.font.color.rgb = white_rgb
                set_rtl(hp, is_rtl)
                s_anim.append(htb.shape_id)

                btb = slide.shapes.add_textbox(tx, Inches(3.1), Inches(7.0), Inches(3.6))
                btf = btb.text_frame
                btf.word_wrap = True
                items = bullets or [f"{c.get('title','')}: {c.get('body','')}" for c in cards[:3]]
                for b_i, b in enumerate(items[:3]):
                    bp = btf.paragraphs[0] if b_i == 0 else btf.add_paragraph()
                    bp.text = f"▸  {str(b)[:95]}"
                    bp.font.name = font_name
                    bp.font.size = Pt(20)
                    bp.font.color.rgb = RGBColor(232, 238, 248)
                    bp.space_after = Pt(20)
                    set_rtl(bp, is_rtl)
                s_anim.append(btb.shape_id)
                add_entrance_animations(slide, s_anim, preset_idx=0)
                continue

        # تخطيط سينمائي 2: Morph Spotlight (عنصر مقصوص يتحرك بين الشرائح)
        if layout == "morph_spotlight" and hero_asset and hero_asset.exists():
            morph_step += 1
            on_left = (morph_step % 2 == 1)
            hero_x = Inches(0.8) if on_left else Inches(7.7)
            txt_x = Inches(5.9) if on_left else Inches(0.8)
            hpic = add_hero_picture(slide, hero_asset, hero_x, Inches(1.3), Inches(4.8), Inches(4.8))
            s_anim.append(hpic.shape_id)

            htb = slide.shapes.add_textbox(txt_x, Inches(1.1), Inches(6.6), Inches(1.2))
            htf = htb.text_frame
            htf.word_wrap = True
            hp = htf.paragraphs[0]
            hp.text = h_txt
            hp.font.name = font_name
            hp.font.size = Pt(fit_pt(h_txt, 34, 28))
            hp.font.bold = True
            hp.font.color.rgb = acc_rgb
            set_rtl(hp, is_rtl)
            s_anim.append(htb.shape_id)

            for c_i, item in enumerate(cards[:3]):
                cy = Inches(2.55 + c_i * 1.48)
                c = add_rounded_card(slide, txt_x, cy, Inches(6.55), Inches(1.25), card_rgb, acc_rgb if c_i == 0 else None, shadow_rgb)
                ctb = slide.shapes.add_textbox(txt_x + Inches(0.3), cy + Inches(0.18), Inches(5.95), Inches(0.95))
                ctf = ctb.text_frame
                ctf.word_wrap = True
                p1 = ctf.paragraphs[0]
                p1.text = f"{str(item.get('title',''))[:30]}  —  {str(item.get('body',''))[:75]}"
                p1.font.name = font_name
                p1.font.size = Pt(17)
                p1.font.color.rgb = txt_rgb
                set_rtl(p1, is_rtl)
                s_anim.extend([c.shape_id, ctb.shape_id])
            add_entrance_animations(slide, s_anim, preset_idx=1)
            continue

        # ترويسة الشرائح القياسية
        num_x = Inches(11.8) if is_rtl else Inches(0.8)
        nb = add_rounded_card(slide, num_x, Inches(0.5), Inches(0.75), Inches(0.58), acc_rgb)
        nb.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        np = nb.text_frame.paragraphs[0]
        np.text = f"{idx:02d}"
        np.font.name = "DejaVu Sans"
        np.font.size = Pt(16)
        np.font.bold = True
        np.font.color.rgb = bg_rgb
        np.alignment = PP_ALIGN.CENTER

        hx = Inches(0.8) if is_rtl else Inches(1.75)
        htb = slide.shapes.add_textbox(hx, Inches(0.45), Inches(10.8), Inches(0.75))
        hp = htb.text_frame.paragraphs[0]
        hp.text = h_txt
        hp.font.name = font_name
        hp.font.size = Pt(fit_pt(h_txt, 28, 38))
        hp.font.bold = True
        hp.font.color.rgb = txt_rgb
        set_rtl(hp, is_rtl)
        s_anim.append(htb.shape_id)

        rendered = False

        if layout == "bento_grid" and len(cards) >= 3:
            hero_x = Inches(7.1) if is_rtl else Inches(0.8)
            side_x = Inches(0.8) if is_rtl else Inches(6.55)
            hc = add_rounded_card(slide, hero_x, Inches(1.65), Inches(5.45), Inches(5.05), card_rgb, acc_rgb, shadow_rgb)
            ht = slide.shapes.add_textbox(hero_x + Inches(0.4), Inches(2.15), Inches(4.65), Inches(4.1))
            htf = ht.text_frame
            htf.word_wrap = True
            hp1 = htf.paragraphs[0]
            hp1.text = "01"
            hp1.font.name = "DejaVu Sans"
            hp1.font.size = Pt(34)
            hp1.font.bold = True
            hp1.font.color.rgb = acc_rgb
            set_rtl(hp1, is_rtl)
            hp2 = htf.add_paragraph()
            hp2.text = str(cards[0].get("title", ""))[:40]
            hp2.font.name = font_name
            hp2.font.size = Pt(24)
            hp2.font.bold = True
            hp2.font.color.rgb = txt_rgb
            hp2.space_before = Pt(14)
            set_rtl(hp2, is_rtl)
            hp3 = htf.add_paragraph()
            hp3.text = str(cards[0].get("body", ""))[:110]
            hp3.font.name = font_name
            hp3.font.size = Pt(17)
            hp3.font.color.rgb = mut_rgb
            hp3.space_before = Pt(14)
            set_rtl(hp3, is_rtl)
            s_anim.extend([hc.shape_id, ht.shape_id])

            for j, item in enumerate(cards[1:3]):
                cy = Inches(1.65 + j * 2.68)
                sc = add_rounded_card(slide, side_x, cy, Inches(5.98), Inches(2.38), card_rgb, shadow_rgb=shadow_rgb)
                st = slide.shapes.add_textbox(side_x + Inches(0.35), cy + Inches(0.28), Inches(5.28), Inches(1.85))
                stf = st.text_frame
                stf.word_wrap = True
                sp1 = stf.paragraphs[0]
                sp1.text = str(item.get("title", ""))[:40]
                sp1.font.name = font_name
                sp1.font.size = Pt(20)
                sp1.font.bold = True
                sp1.font.color.rgb = acc_rgb
                set_rtl(sp1, is_rtl)
                sp2 = stf.add_paragraph()
                sp2.text = str(item.get("body", ""))[:100]
                sp2.font.name = font_name
                sp2.font.size = Pt(16)
                sp2.font.color.rgb = txt_rgb
                sp2.space_before = Pt(10)
                set_rtl(sp2, is_rtl)
                s_anim.extend([sc.shape_id, st.shape_id])
            rendered = True

        elif layout == "big_quote" and sl.get("quote") and sl["quote"].get("text"):
            qc = add_rounded_card(slide, Inches(1.2), Inches(1.85), Inches(10.93), Inches(4.5), card_rgb, acc_rgb, shadow_rgb)
            qtb = slide.shapes.add_textbox(Inches(1.7), Inches(2.15), Inches(9.93), Inches(3.9))
            qtf = qtb.text_frame
            qtf.word_wrap = True
            qm = qtf.paragraphs[0]
            qm.text = "“"
            qm.font.name = "DejaVu Sans"
            qm.font.size = Pt(58)
            qm.font.bold = True
            qm.font.color.rgb = acc_rgb
            qm.alignment = PP_ALIGN.CENTER

            qt = qtf.add_paragraph()
            q_str = str(sl["quote"].get("text", ""))[:125]
            qt.text = q_str
            qt.font.name = font_name
            qt.font.size = Pt(fit_pt(q_str, 28, 70))
            qt.font.bold = True
            qt.font.color.rgb = txt_rgb
            set_rtl(qt, is_rtl, center=True)

            qa = qtf.add_paragraph()
            qa.text = f"— {str(sl['quote'].get('author', '2026 Insight'))[:50]}"
            qa.font.name = font_name
            qa.font.size = Pt(16)
            qa.font.color.rgb = acc_rgb
            qa.space_before = Pt(18)
            set_rtl(qa, is_rtl, center=True)
            s_anim.extend([qc.shape_id, qtb.shape_id])
            rendered = True

        elif layout == "comparison_table" and sl.get("table") and sl["table"].get("rows"):
            tbl_data = sl["table"]
            headers = (tbl_data.get("headers") or ["Criteria", "Option A", "Option B"])[:3]
            rows = (tbl_data.get("rows") or [])[:4]
            if is_rtl:
                headers = list(reversed(headers))
                rows = [list(reversed(r[:3])) for r in rows]
            table_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(0.8), Inches(1.75), Inches(11.73), Inches(4.8))
            table = table_shape.table
            for c_i, h_val in enumerate(headers):
                cell = table.cell(0, c_i)
                cell.fill.solid()
                cell.fill.fore_color.rgb = acc_rgb
                cp = cell.text_frame.paragraphs[0]
                cp.text = str(h_val)[:28]
                cp.font.name = font_name
                cp.font.size = Pt(18)
                cp.font.bold = True
                cp.font.color.rgb = bg_rgb
                set_rtl(cp, is_rtl, center=True)
            for r_i, r_vals in enumerate(rows, start=1):
                for c_i in range(len(headers)):
                    cell = table.cell(r_i, c_i)
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = card_rgb if r_i % 2 == 1 else bg_rgb
                    cp = cell.text_frame.paragraphs[0]
                    cp.text = str(r_vals[c_i] if c_i < len(r_vals) else "")[:34]
                    cp.font.name = font_name
                    cp.font.size = Pt(16)
                    cp.font.color.rgb = txt_rgb
                    set_rtl(cp, is_rtl, center=True)
            s_anim.append(table_shape.shape_id)
            rendered = True

        elif layout == "kpi_cards" and sl.get("kpis"):
            for k_i, kpi in enumerate(sl["kpis"][:3]):
                cx = Inches(0.8 + k_i * 4.05)
                card = add_rounded_card(slide, cx, Inches(1.85), Inches(3.65), Inches(4.4), card_rgb, acc_rgb, shadow_rgb)
                top_strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, cx + Inches(0.4), Inches(2.15), Inches(2.85), Inches(0.08))
                top_strip.fill.solid()
                top_strip.fill.fore_color.rgb = acc_rgb
                top_strip.line.fill.background()

                ktb = slide.shapes.add_textbox(cx + Inches(0.2), Inches(2.65), Inches(3.25), Inches(3.0))
                ktf = ktb.text_frame
                ktf.word_wrap = True
                val_str = str(kpi.get("value", ""))[:12]
                val_pt = 42 if len(val_str) <= 5 else (34 if len(val_str) <= 8 else 28)
                vp = ktf.paragraphs[0]
                vp.text = val_str
                vp.font.name = "DejaVu Sans"
                vp.font.size = Pt(val_pt)
                vp.font.bold = True
                vp.font.color.rgb = acc_rgb
                vp.alignment = PP_ALIGN.CENTER

                lp = ktf.add_paragraph()
                lp.text = str(kpi.get("label", ""))[:45]
                lp.font.name = font_name
                lp.font.size = Pt(18)
                lp.font.color.rgb = txt_rgb
                lp.space_before = Pt(18)
                set_rtl(lp, is_rtl, center=True)
                s_anim.extend([card.shape_id, ktb.shape_id])
            rendered = True

        elif layout == "timeline" and cards:
            bar_line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1.5), Inches(2.55), Inches(10.3), Inches(0.06))
            bar_line.fill.solid()
            bar_line.fill.fore_color.rgb = acc_rgb
            bar_line.line.fill.background()
            ordered = list(reversed(cards[:3])) if is_rtl else cards[:3]
            for i, item in enumerate(ordered):
                cx = Inches(0.8 + i * 4.05)
                step_num = (len(ordered) - i) if is_rtl else (i + 1)
                dot = add_badge_circle(slide, cx + Inches(1.42), Inches(2.18), Inches(0.78), f"0{step_num}", acc_rgb, bg_rgb)

                c = add_rounded_card(slide, cx, Inches(3.25), Inches(3.65), Inches(3.2), card_rgb, shadow_rgb=shadow_rgb)
                ctb = slide.shapes.add_textbox(cx + Inches(0.25), Inches(3.5), Inches(3.15), Inches(2.7))
                ctf = ctb.text_frame
                ctf.word_wrap = True
                p1 = ctf.paragraphs[0]
                p1.text = str(item.get("title", ""))[:35]
                p1.font.name = font_name
                p1.font.size = Pt(20)
                p1.font.bold = True
                p1.font.color.rgb = acc_rgb
                set_rtl(p1, is_rtl, center=True)

                p2 = ctf.add_paragraph()
                p2.text = str(item.get("body", ""))[:95]
                p2.font.name = font_name
                p2.font.size = Pt(16)
                p2.font.color.rgb = txt_rgb
                p2.space_before = Pt(12)
                set_rtl(p2, is_rtl, center=True)
                s_anim.extend([dot.shape_id, c.shape_id])
            rendered = True

        elif layout == "chart" and sl.get("chart"):
            chart_img = generate_chart_image(sl["chart"], theme, work_dir / f"chart_{idx}.png")
            if chart_img and chart_img.exists():
                if bullets:
                    pic = slide.shapes.add_picture(str(chart_img), Inches(0.8), Inches(1.65), width=Inches(7.0), height=Inches(4.8))
                    s_anim.append(pic.shape_id)
                    c = add_rounded_card(slide, Inches(8.05), Inches(1.65), Inches(4.48), Inches(4.8), card_rgb, shadow_rgb=shadow_rgb)
                    btb = slide.shapes.add_textbox(Inches(8.3), Inches(2.0), Inches(4.0), Inches(4.2))
                    s_anim.append(c.shape_id)
                    btf = btb.text_frame
                    btf.word_wrap = True
                    for b_i, b in enumerate(bullets):
                        bp = btf.paragraphs[0] if b_i == 0 else btf.add_paragraph()
                        bp.text = f"▸  {b}"
                        bp.font.name = font_name
                        bp.font.size = Pt(fit_pt(b, 17, 55))
                        bp.font.color.rgb = txt_rgb
                        bp.space_after = Pt(16)
                        set_rtl(bp, is_rtl)
                    s_anim.append(btb.shape_id)
                else:
                    pic = slide.shapes.add_picture(str(chart_img), Inches(1.4), Inches(1.55), width=Inches(10.5), height=Inches(5.2))
                    s_anim.append(pic.shape_id)
                rendered = True

        if not rendered:
            for i, item in enumerate(cards[:3]):
                cx = Inches(0.8 + i * 4.05)
                c = add_rounded_card(slide, cx, Inches(1.75), Inches(3.65), Inches(4.75), card_rgb, shadow_rgb=shadow_rgb)
                badge_x = cx + Inches(2.6) if is_rtl else cx + Inches(0.3)
                dot = add_badge_circle(slide, badge_x, Inches(2.0), Inches(0.75), f"0{i+1}", acc_rgb, bg_rgb)

                ctb = slide.shapes.add_textbox(cx + Inches(0.25), Inches(2.95), Inches(3.15), Inches(3.25))
                ctf = ctb.text_frame
                ctf.word_wrap = True
                p1 = ctf.paragraphs[0]
                p1.text = str(item.get("title", ""))[:36]
                p1.font.name = font_name
                p1.font.size = Pt(20)
                p1.font.bold = True
                p1.font.color.rgb = acc_rgb
                set_rtl(p1, is_rtl)

                p2 = ctf.add_paragraph()
                p2.text = str(item.get("body", ""))[:100]
                p2.font.name = font_name
                p2.font.size = Pt(16)
                p2.font.color.rgb = txt_rgb
                p2.space_before = Pt(12)
                set_rtl(p2, is_rtl)
                s_anim.extend([dot.shape_id, c.shape_id, ctb.shape_id])

        add_entrance_animations(slide, s_anim, preset_idx=idx)

    # 3) شريحة المراجع
    ref_slide = prs.slides.add_slide(blank)
    ref_slide.background.fill.solid()
    ref_slide.background.fill.fore_color.rgb = bg_rgb
    add_slide_transition(ref_slide, trans, use_morph=False)

    rtb = ref_slide.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(11.7), Inches(0.8))
    rp = rtb.text_frame.paragraphs[0]
    rp.text = "المصادر والمراجع" if is_rtl else "References & Sources"
    rp.font.name = font_name
    rp.font.size = Pt(28)
    rp.font.bold = True
    rp.font.color.rgb = acc_rgb
    set_rtl(rp, is_rtl)

    rcard = add_rounded_card(ref_slide, Inches(0.8), Inches(1.6), Inches(11.7), Inches(5.1), card_rgb, shadow_rgb=shadow_rgb)
    rlist = ref_slide.shapes.add_textbox(Inches(1.1), Inches(1.9), Inches(11.1), Inches(4.5))
    rtf = rlist.text_frame
    rtf.word_wrap = True
    refs = plan.get("references") or ["Verified 2026 academic and market research reports."]
    for i, rf in enumerate(refs[:4]):
        parts = rf.split(" | ", 1)
        p = rtf.paragraphs[0] if i == 0 else rtf.add_paragraph()
        p.text = f"{i+1}. {parts[0]}"
        p.font.name = font_name
        p.font.size = Pt(15)
        p.font.bold = True
        p.font.color.rgb = txt_rgb
        p.space_before = Pt(10 if i > 0 else 0)
        if len(parts) > 1:
            pu = rtf.add_paragraph()
            pu.text = parts[1]
            pu.font.name = "DejaVu Sans"
            pu.font.size = Pt(12)
            pu.font.color.rgb = acc_rgb
            pu.space_after = Pt(6)

    add_entrance_animations(ref_slide, [rcard.shape_id, rlist.shape_id], preset_idx=0)
    prs.save(str(out_pptx))
    return out_pptx


# ================= الوكيل 3: Video Producer =================
def compose_tiktok_frame(slide_img_path: Path, slide_idx: int, total_slides: int, theme: dict, out_path: Path):
    canvas = Image.new("RGB", (1080, 1920), theme["bg"])
    draw = ImageDraw.Draw(canvas)

    sl_img = Image.open(slide_img_path).convert("RGB")
    target_w = 1020
    target_h = int(sl_img.height * (target_w / sl_img.width))
    sl_img = sl_img.resize((target_w, target_h), Image.Resampling.LANCZOS)

    y_slide = (1920 - target_h) // 2
    draw.rounded_rectangle([24, y_slide - 6, 1056, y_slide + target_h + 6], radius=20, fill=theme["accent"])
    canvas.paste(sl_img, (30, y_slide))

    bar_w = int(1020 * ((slide_idx + 1) / max(1, total_slides)))
    draw.rounded_rectangle([30, y_slide - 28, 1050, y_slide - 20], radius=4, fill=theme["card"])
    draw.rounded_rectangle([30, y_slide - 28, 30 + bar_w, y_slide - 20], radius=4, fill=theme["accent"])

    canvas.save(out_path, quality=94)


def fetch_auto_music(query: str, work_dir: Path) -> Path | None:
    local_tracks = sorted(MUSIC_DIR.glob("*.mp3")) if MUSIC_DIR.exists() else []
    if local_tracks:
        return random.choice(local_tracks)
    fallback_mp3 = work_dir / "fallback_bgm.mp3"
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i",
                "anoisesrc=d=30:c=pink:a=0.04,lowpass=f=450,highpass=f=80",
                "-c:a", "libmp3lame", "-b:a", "128k", str(fallback_mp3),
            ],
            check=True,
            timeout=25,
        )
        if fallback_mp3.exists() and fallback_mp3.stat().st_size > 1000:
            return fallback_mp3
    except Exception as e:
        print(f"[FALLBACK_MUSIC_WARN] {e}")
    return None


def agent_video_producer(pptx_path: Path, plan: dict, work_dir: Path) -> Path:
    pdf_path = work_dir / f"{pptx_path.stem}.pdf"
    subprocess.run(["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", str(work_dir), str(pptx_path)], check=True)
    subprocess.run(["pdftoppm", "-png", "-r", "160", str(pdf_path), str(work_dir / "slide")], check=True)
    imgs = sorted(work_dir.glob("slide-*.png"))
    if not imgs:
        raise RuntimeError("No slide images generated.")

    dur = 1.9
    trans = 0.35
    clips = []
    for i, img in enumerate(imgs):
        tk_frame = work_dir / f"tk_{i:02d}.jpg"
        compose_tiktok_frame(img, i, len(imgs), plan["theme"], tk_frame)
        clip = work_dir / f"clip_{i:02d}.mp4"
        zoom_expr = "min(zoom+0.0014,1.07)" if i % 2 == 0 else "if(eq(on,1),1.06,max(zoom-0.0012,1.0))"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", str(tk_frame),
                "-vf", f"zoompan=z='{zoom_expr}':d={int(dur*30)}:s=1080x1920:fps=30,format=yuv420p",
                "-t", str(dur), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip),
            ],
            check=True,
        )
        clips.append(clip)

    raw_mp4 = work_dir / "raw_tiktok.mp4"
    if len(clips) == 1:
        clips[0].replace(raw_mp4)
    else:
        cmd = ["ffmpeg", "-y"]
        for c in clips:
            cmd += ["-i", str(c)]
        filter_parts = []
        prev = "[0:v]"
        for i in range(1, len(clips)):
            offset = round(i * (dur - trans), 2)
            xf = XFADE_LIST[(i - 1) % len(XFADE_LIST)]
            out_lbl = f"[v{i}]"
            filter_parts.append(f"{prev}[{i}:v]xfade=transition={xf}:duration={trans}:offset={offset}{out_lbl}")
            prev = out_lbl
        cmd += ["-filter_complex", ";".join(filter_parts), "-map", prev, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(raw_mp4)]
        subprocess.run(cmd, check=True)

    final_mp4 = work_dir / f"{pptx_path.stem}_tiktok.mp4"
    music_query = plan.get("trend_brief", {}).get("music_query", "lofi chill beat")
    track = fetch_auto_music(music_query, work_dir)
    if track and track.exists():
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(raw_mp4), "-i", str(track),
                "-filter_complex", "[1:a]volume=0.45[a]",
                "-map", "0:v", "-map", "[a]",
                "-c:v", "copy", "-c:a", "aac", "-shortest", str(final_mp4),
            ],
            check=True,
        )
    else:
        raw_mp4.rename(final_mp4)
    return final_mp4


# ================= الوكيل 4: النشر التلقائي على TikTok عبر Zernio API =================
def get_zernio_tiktok_account_id() -> str:
    if ZERNIO_ACCOUNT_ID:
        return ZERNIO_ACCOUNT_ID
    try:
        req = urllib.request.Request(
            f"{ZERNIO_BASE_URL}/accounts",
            headers={"Authorization": f"Bearer {ZERNIO_API_KEY}", "User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=25) as res:
            raw = res.read().decode("utf-8", errors="ignore")
            print("[ZERNIO_ACCOUNTS_RAW]", raw[:600])
            data = json.loads(raw)
        accounts = data if isinstance(data, list) else (data.get("accounts") or data.get("data") or [])
        for acc in accounts:
            plat = str(acc.get("platform") or acc.get("provider") or acc.get("network") or "").lower()
            if "tiktok" in plat:
                acc_id = str(acc.get("_id") or acc.get("id") or acc.get("accountId") or "").strip()
                if acc_id:
                    return acc_id
    except Exception as e:
        print(f"[ZERNIO_ACC_ERR] {e}")
    return ""


def auto_post_tiktok_zernio(mp4_path: Path, caption: str) -> str:
    if not ZERNIO_API_KEY:
        return "لم يُفعّل بعد (أضف ZERNIO_API_KEY في Secrets)"
    account_id = get_zernio_tiktok_account_id()
    if not account_id:
        return "لم يتم العثور على حساب TikTok مرتبط في Zernio"
    try:
        media_url = ""
        last_upload_out = ""
        for ep in (f"{ZERNIO_BASE_URL}/media", f"{ZERNIO_BASE_URL}/media/upload", f"{ZERNIO_BASE_URL}/media/presign"):
            upload_out = subprocess.check_output(
                [
                    "curl", "-sSL", "-w", "\nHTTP:%{http_code}", "-X", "POST", ep,
                    "-H", f"Authorization: Bearer {ZERNIO_API_KEY}",
                    "-F", f"file=@{mp4_path}",
                ],
                text=True,
                timeout=60,
            )
            print(f"[ZERNIO_UPLOAD {ep}]", upload_out[:300])
            last_upload_out = upload_out
            body_only = upload_out.rsplit("\nHTTP:", 1)[0]
            try:
                u_json = json.loads(body_only)
                media_url = (
                    u_json.get("url")
                    or (u_json.get("media") or {}).get("url")
                    or (u_json.get("data") or {}).get("url")
                    or ""
                )
                if media_url:
                    break
            except Exception:
                continue

        if not media_url:
            return f"فشل رفع الفيديو: {last_upload_out[:180]}"

        payload = {
            "content": caption[:2000],
            "platforms": [{"platform": "tiktok", "accountId": account_id}],
            "mediaItems": [{"type": "video", "url": media_url}],
        }
        if TIKTOK_PUBLISH_MODE.lower() == "direct":
            payload["publishNow"] = True

        req = urllib.request.Request(
            f"{ZERNIO_BASE_URL}/posts",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {ZERNIO_API_KEY}",
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45) as res:
            res_body = json.loads(res.read().decode("utf-8", errors="ignore"))
            post_status = (res_body.get("post") or {}).get("status", res.status)
            return f"تم الإرسال إلى TikTok ({TIKTOK_PUBLISH_MODE}) — الحالة: {post_status} ✅"
    except urllib.error.HTTPError as e:
        err_txt = e.read().decode("utf-8", errors="ignore")[:200]
        return f"خطأ Zernio ({e.code}): {err_txt}"
    except Exception as e:
        return f"خطأ Zernio: {e}"


# ================= تيليغرام والطلبات والتقرير =================
def tg_send_text(text: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print(text)
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    req = urllib.request.Request(url, data=json.dumps({"chat_id": TELEGRAM_CHAT_ID, "text": text[:3900]}).encode(), headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=20).read()


def tg_send_file(endpoint: str, field: str, filepath: Path, caption: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return
    subprocess.run(
        ["curl", "-s", "-X", "POST", f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{endpoint}", "-F", f"chat_id={TELEGRAM_CHAT_ID}", "-F", f"{field}=@{filepath}", "-F", f"caption={caption[:950]}"],
        check=False,
    )


def handle_add_order(client: str, topic: str, pages: int, paid: bool):
    log = load_log()
    price = calculate_price_da(pages)
    order = {
        "id": f"ORD-{len(log['orders']) + 1:03d}",
        "date": today_str(),
        "client": client or "Customer",
        "topic": topic or "Custom PPTX",
        "pages": pages,
        "price_da": price,
        "status": "paid" if paid else "waiting_payment_confirmation",
    }
    log["orders"].append(order)
    save_log(log)
    status_ar = "مؤكد الدفع ✅" if paid else "بانتظار تأكيد استلام BaridiMob ⏳"
    tg_send_text(f"🧾 طلب جديد ({order['id']})\n• العميل: {order['client']}\n• الموضوع: {order['topic']}\n• الصفحات: {pages} | السعر: {price} دج\n• الحالة: {status_ar}\n💳 RIP: `{BARIDIMOB_RIP}`")


def run_daily_report():
    log = load_log()
    today = today_str()
    today_projects = [p for p in log.get("projects", []) if p.get("date") == today]
    today_orders = [o for o in log.get("orders", []) if o.get("date") == today]
    paid_rev = sum(int(o.get("price_da", 0)) for o in today_orders if o.get("status") == "paid")
    pending_cnt = sum(1 for o in today_orders if o.get("status") != "paid")

    tg_send_text(
        f"📊 التقرير اليومي لمصنع PowerPoint & TikTok ({today})\n"
        f"• العروض والفيديوهات المنتجة اليوم: {len(today_projects)}\n"
        f"• الطلبات المسجلة: {len(today_orders)} (بانتظار التأكيد: {pending_cnt})\n"
        f"• المداخيل المؤكدة (BaridiMob): {paid_rev} دج\n\n"
        f"💳 RIP: `{BARIDIMOB_RIP}`"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", default="produce", choices=["produce", "report", "add_order"])
    parser.add_argument("--topic", default="")
    parser.add_argument("--lang", default="")
    parser.add_argument("--pages", type=int, default=10)
    parser.add_argument("--client", default="")
    parser.add_argument("--paid", default="false")
    args = parser.parse_args()

    if args.mode == "report":
        run_daily_report()
        return
    if args.mode == "add_order":
        handle_add_order(args.client, args.topic, args.pages, args.paid.lower() == "true")
        return

    log = load_log()
    projects = log.get("projects", [])
    used_topics = [p.get("title", "") for p in projects]
    last_theme = projects[-1].get("theme", "") if projects else ""

    trend_brief = agent_trend_scout(args.topic.strip(), args.lang.strip(), used_topics)
    plan = agent_creative_director(trend_brief, args.pages, last_theme_name=last_theme)
    plan = agent_council_critic(plan)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    work_dir = OUTPUT_ROOT / f"run_{stamp}"
    work_dir.mkdir(parents=True, exist_ok=True)

    pptx_path = agent_pptx_designer(plan, work_dir, work_dir / f"presentation_{stamp}.pptx")
    mp4_path = agent_video_producer(pptx_path, plan, work_dir)
    post_status = auto_post_tiktok_zernio(mp4_path, plan.get("tiktok_caption", ""))

    caption = (
        f"🎬 فيديو TikTok سينمائي V2 ({plan['language']} | {plan['theme']['name']})\n"
        f"📌 العنوان: {plan['title']}\n"
        f"📡 حالة النشر على TikTok: {post_status}\n\n"
        f"📝 وصف النشر:\n{plan.get('tiktok_caption', '')}\n"
        f"📲 رابط واتساب للرد على الزبائن: {WHATSAPP_LINK}\n"
        f"💳 BaridiMob RIP: {BARIDIMOB_RIP}"
    )
    tg_send_file("sendVideo", "video", mp4_path, caption)
    tg_send_file("sendDocument", "document", pptx_path, f"📎 ملف البوربوينت السينمائي + Morph ({args.pages} شرائح) — السعر للعميل: {calculate_price_da(args.pages)} دج")

    log["projects"].append({
        "date": today_str(),
        "created_at": now_iso(),
        "title": plan["title"],
        "language": plan["language"],
        "theme": plan["theme"]["name"],
        "tiktok_status": post_status,
        "pptx": str(pptx_path),
        "video": str(mp4_path),
    })
    save_log(log)


if __name__ == "__main__":
    main()
