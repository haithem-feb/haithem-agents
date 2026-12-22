import os
import re
import json
import math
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
from PIL import Image, ImageDraw

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls

# ================= إعدادات البيئة =================
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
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

DESIGN_PLAYBOOK = """GRAPHIC DESIGN PLAYBOOK (STRICT):
1. Visual Hierarchy: Every slide must have ONE clear focal point (a big KPI, a clean chart, a bold quote, or a framed visual). Never compete for attention.
2. 40% Whitespace Rule: Keep text ultra-concise (max 10 words per card/bullet, max 6 words per heading). Let the slide breathe.
3. Action Titles: Chart and data slides must use insight-driven titles (state the takeaway, e.g., 'Usage grew 64% in 2 years', not a generic label).
4. Text-to-Visual Conversion: Never output paragraphs. Convert concepts into bento_grid, kpi_cards, timelines, comparison_table, or big_quote.
5. Strict Anti-Repetition: Never use the same layout twice in a row. Keep visual pacing dynamic across the deck."""

THEMES = [
    {
        "name": "Obsidian Cyan",
        "palette_prompt": "deep midnight navy #0B1120 and electric cyan #38BDF8 accents, sleek minimalist studio lighting",
        "bg": (11, 17, 32), "card": (22, 33, 56), "accent": (56, 189, 248), "accent2": (129, 140, 248),
        "text": (248, 250, 252), "muted": (148, 163, 184),
    },
    {
        "name": "Clean Swiss Editorial",
        "palette_prompt": "crisp off-white #F8FAFC background, bold cobalt blue #2563EB and slate accents, ultra-clean editorial design",
        "bg": (248, 250, 252), "card": (255, 255, 255), "accent": (37, 99, 235), "accent2": (15, 23, 42),
        "text": (15, 23, 42), "muted": (100, 116, 139),
    },
    {
        "name": "Carbon Amber",
        "palette_prompt": "matte charcoal #141418 and warm gold amber #F59E0B highlights, luxury modern corporate aesthetic",
        "bg": (20, 20, 24), "card": (34, 34, 42), "accent": (245, 158, 11), "accent2": (251, 191, 36),
        "text": (250, 250, 250), "muted": (161, 161, 170),
    },
    {
        "name": "Forest Mint",
        "palette_prompt": "deep dark pine green #071F1A and crisp mint emerald #10B981 accents, modern clean tech aesthetic",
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
XFADE_LIST = ["slideleft", "smoothleft", "wipeleft", "fade"]

ANIM_PRESETS = [
    {"preset_id": "10", "filter": "fade", "subtype": "0", "dur": "450"},
    {"preset_id": "2",  "filter": "",     "subtype": "4", "dur": "500"},
    {"preset_id": "1",  "filter": "",     "subtype": "8", "dur": "480"},
    {"preset_id": "23", "filter": "",     "subtype": "1", "dur": "520"},
]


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


# ================= البحث الحقيقي (Tavily) =================
def tavily_search(query: str, max_results: int = 4) -> tuple[str, list[str]]:
    if not TAVILY_API_KEY or not query:
        return "No live web search available.", []
    payload = {"api_key": TAVILY_API_KEY, "query": query, "search_depth": "basic", "max_results": max_results, "include_answer": True}
    req = urllib.request.Request(
        "https://api.tavily.com/search",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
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
        return "\n".join(facts)[:2200], refs
    except Exception as e:
        print(f"[TAVILY_WARN] {e}")
        return "Web search unavailable.", []


# ================= استدعاء النماذج والصور =================
def ask_llm_json(prompt: str) -> dict:
    ua = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    errors = []

    if GEMINI_API_KEY:
        model_name = "models/gemini-2.5-flash"
        try:
            list_req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}",
                headers={"User-Agent": ua["User-Agent"]},
            )
            with urllib.request.urlopen(list_req, timeout=25) as r:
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

        for attempt in range(2):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={GEMINI_API_KEY}"
                payload = {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
                }
                req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=ua)
                with urllib.request.urlopen(req, timeout=90) as res:
                    data = json.loads(res.read().decode())
                return parse_json_safe(data["candidates"][0]["content"]["parts"][0]["text"])
            except Exception as e:
                errors.append(f"GEMINI#{attempt+1}: {e}")
                print(f"[GEMINI_FALLBACK] {e}")

    if GROQ_API_KEY:
        groq_model = "llama-3.3-70b-versatile"
        try:
            g_req = urllib.request.Request(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}", "User-Agent": ua["User-Agent"]},
            )
            with urllib.request.urlopen(g_req, timeout=20) as r:
                g_ids = [m.get("id", "") for m in json.loads(r.read().decode()).get("data", []) if m.get("id")]
            picked = next((m for m in g_ids if re.search(r"llama-3\.3|llama-4|qwen", m, re.I) and not re.search(r"guard|whisper|tts", m, re.I)), None)
            if picked:
                groq_model = picked
        except Exception:
            pass
        try:
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=json.dumps({"model": groq_model, "messages": [{"role": "user", "content": prompt + "\nReturn ONLY valid JSON."}], "temperature": 0.7}).encode(),
                headers=dict(ua, Authorization=f"Bearer {GROQ_API_KEY}"),
            )
            with urllib.request.urlopen(req, timeout=75) as res:
                return parse_json_safe(json.loads(res.read().decode())["choices"][0]["message"]["content"])
        except Exception as e:
            errors.append(f"GROQ: {e}")
            print(f"[GROQ_FALLBACK] {e}")

    if CF_API_TOKEN and CF_ACCOUNT_ID:
        try:
            req = urllib.request.Request(
                f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/v1/chat/completions",
                data=json.dumps({"model": "@cf/meta/llama-3.3-70b-instruct-fp8-fast", "messages": [{"role": "user", "content": prompt + "\nReturn ONLY valid JSON."}], "temperature": 0.7}).encode(),
                headers=dict(ua, Authorization=f"Bearer {CF_API_TOKEN}"),
            )
            with urllib.request.urlopen(req, timeout=75) as res:
                return parse_json_safe(json.loads(res.read().decode())["choices"][0]["message"]["content"])
        except Exception as e:
            errors.append(f"CF_AI: {e}")

    raise RuntimeError("All LLM providers failed: " + " | ".join(errors))


def generate_cf_image(prompt: str, theme: dict, out_path: Path) -> Path | None:
    if not (CF_API_TOKEN and CF_ACCOUNT_ID and prompt):
        return None
    full_prompt = f"{prompt[:260]}, color palette matching {theme['palette_prompt']}, no text, no letters, no watermark, clean modern editorial 3D/vector art"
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

        fig, ax = plt.subplots(figsize=(6.6, 4.2), dpi=180)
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
    trend_facts, _ = tavily_search("TikTok viral PowerPoint presentation design trends students 2026 aesthetic hooks", max_results=3)
    comp_facts, _ = tavily_search("مواضيع بحوث جامعية مطلوبة 2026 تصميم عروض بوربوينت تيك توك الجزائر", max_results=3)
    avoid = ", ".join(used_topics[-12:]) or "None"

    if custom_topic:
        return {
            "chosen_topic": custom_topic,
            "language": lang,
            "angle": "High-end academic slide showcase",
            "music_query": "lofi chill beat",
        }

    prompt = f"""You are a TikTok Growth & Competitor Analyst for a PowerPoint design studio in Algeria.
Analyze these live trend & competitor findings:
{trend_facts}
{comp_facts}

Target presentation language: {lang}
Avoid repeating these topics: {avoid}

Choose a SPECIFIC, high-interest university/business topic students actually present (e.g., AI in Healthcare, FinTech in North Africa, Renewable Energy Transition, E-commerce Consumer Psychology, Cybersecurity Threats 2026, Digital Banking Transformation) — avoid generic boring titles.
Return strictly valid JSON:
{{
  "chosen_topic": "Specific compelling topic in {lang}",
  "language": "{lang}",
  "angle": "Why this visual showcase stops viewers from scrolling",
  "music_query": "2-to-4 word English music mood label (e.g. 'lofi chill beat' or 'ambient corporate tech')"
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
    research_facts, refs = tavily_search(f"{topic} statistics 2025 2026 report", max_results=4)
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
- NEVER use clichés like "تطور ملحوظ", "نموذج ريادي", "في ظل التطور المتسارع", "الابتكار المستدام", "In today's fast-paced world".
- Every card/bullet must state a concrete fact, mechanism, or specific takeaway (MAX 10 words per item).
- Every slide heading: MAX 6 words.

Return strictly valid JSON:
{{
  "title": "Sharp modern title in {lang} (max 7 words)",
  "subtitle": "Concrete value subtitle in {lang} (max 11 words)",
  "language": "{lang}",
  "cover_image_prompt": "Minimalist modern visual representing {topic}",
  "tiktok_caption": "Short, clean Arabic/Darja TikTok caption (1 to 2 lines max) showcasing the presentation style WITHOUT mentioning any prices. Invite viewers to DM for details or to order ('تواصلوا معنا في الخاص للتفاصيل أو الطلب 📩'), plus 4 relevant hashtags",
  "slides": [
    {{
      "layout": "bento_grid | cards_grid | image_split | kpi_cards | chart | timeline | two_column | big_quote | comparison_table",
      "heading": "Max 6 words (use action/insight title for data slides)",
      "cards": [{{"title": "3 words", "body": "max 10 words"}}, {{"title": "3 words", "body": "max 10 words"}}, {{"title": "3 words", "body": "max 10 words"}}],
      "bullets": ["max 10 words", "max 10 words", "max 10 words"],
      "image_prompt": "Clean visual prompt in English (for image_split)",
      "kpis": [{{"value": "74%", "label": "short label"}}, {{"value": "3.2x", "label": "short label"}}, {{"value": "2026", "label": "short label"}}],
      "chart": {{"title": "Insight-driven short chart title", "labels": ["A", "B", "C", "D"], "values": [22, 48, 67, 89]}},
      "left_col": {{"title": "Column 1 title", "items": ["item 1", "item 2", "item 3"]}},
      "right_col": {{"title": "Column 2 title", "items": ["item 1", "item 2", "item 3"]}},
      "quote": {{"text": "Powerful 1-sentence key insight (max 16 words)", "author": "Short source or role"}},
      "table": {{"headers": ["Criteria", "Option A", "Option B"], "rows": [["Speed", "High", "Low"], ["Cost", "Optimal", "High"], ["Impact", "92%", "48%"]]}}
    }}
  ]
}}
Generate exactly {content_slides_count} content slides. NEVER repeat the same layout twice in a row. Mix modern layouts including bento_grid, kpi_cards, chart, image_split, big_quote, comparison_table, and timeline."""
    plan = ask_llm_json(prompt)
    plan["theme"] = theme
    plan["references"] = refs
    plan["trend_brief"] = trend_brief
    return plan


# ================= الوكيل 2: Modern PPTX Designer + Morph & Animations =================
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
        delay = 0 if i == 0 else 160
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
        return max(13, base - 5)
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


def add_framed_picture(slide, img_path: Path, x, y, w, h, card_rgb, acc_rgb, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE):
    frame = slide.shapes.add_shape(shape_type, x - Inches(0.12), y - Inches(0.12), w + Inches(0.24), h + Inches(0.24))
    if shape_type == MSO_SHAPE.ROUNDED_RECTANGLE:
        frame.adjustments[0] = 0.1
    frame.fill.solid()
    frame.fill.fore_color.rgb = card_rgb
    frame.line.color.rgb = acc_rgb
    frame.line.width = Pt(1.5)
    pic = slide.shapes.add_picture(str(img_path), x, y, width=w, height=h)
    return [frame.shape_id, pic.shape_id]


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
    shadow_rgb = RGBColor(max(0, theme["bg"][0] - 8), max(0, theme["bg"][1] - 8), max(0, theme["bg"][2] - 8))
    is_rtl = plan.get("language", "").lower().startswith("ar")
    font_name = "Tajawal" if is_rtl else "DejaVu Sans"
    trans = random.choice(TRANSITIONS)

    # 1) الغلاف
    s0 = prs.slides.add_slide(blank)
    s0.background.fill.solid()
    s0.background.fill.fore_color.rgb = bg_rgb
    add_slide_transition(s0, trans, use_morph=False)
    anim_ids = []

    bar_x = Inches(13.05) if is_rtl else Inches(0)
    bar = s0.shapes.add_shape(MSO_SHAPE.RECTANGLE, bar_x, Inches(0), Inches(0.28), Inches(7.5))
    bar.fill.solid()
    bar.fill.fore_color.rgb = acc_rgb
    bar.line.fill.background()

    cover_img = generate_cf_image(plan.get("cover_image_prompt", ""), theme, work_dir / "cover.png")
    if cover_img and cover_img.exists():
        img_x = Inches(0.7) if is_rtl else Inches(7.2)
        anim_ids.extend(add_framed_picture(s0, cover_img, img_x, Inches(1.1), Inches(5.3), Inches(5.3), card_rgb, acc_rgb))
        txt_x, txt_w = (Inches(6.5), Inches(6.1)) if is_rtl else (Inches(0.8), Inches(6.0))
    else:
        txt_x, txt_w = Inches(1.0), Inches(11.3)

    badge = add_rounded_card(s0, txt_x + (txt_w - Inches(2.5) if is_rtl else Inches(0)), Inches(1.6), Inches(2.5), Inches(0.48), card_rgb, acc_rgb)
    bp = badge.text_frame.paragraphs[0]
    bp.text = "2026 EDITION"
    bp.font.name = "DejaVu Sans"
    bp.font.size = Pt(12)
    bp.font.bold = True
    bp.font.color.rgb = acc_rgb
    bp.alignment = PP_ALIGN.CENTER
    anim_ids.append(badge.shape_id)

    tb = s0.shapes.add_textbox(txt_x, Inches(2.3), txt_w, Inches(3.4))
    tf = tb.text_frame
    tf.word_wrap = True
    t_txt = str(plan.get("title", "Presentation"))[:85]
    p = tf.paragraphs[0]
    p.text = t_txt
    p.font.name = font_name
    p.font.size = Pt(fit_pt(t_txt, 40, 36))
    p.font.bold = True
    p.font.color.rgb = txt_rgb
    set_rtl(p, is_rtl)

    p2 = tf.add_paragraph()
    p2.text = str(plan.get("subtitle", ""))[:110]
    p2.font.name = font_name
    p2.font.size = Pt(19)
    p2.font.color.rgb = mut_rgb
    p2.space_before = Pt(16)
    set_rtl(p2, is_rtl)
    anim_ids.append(tb.shape_id)
    add_entrance_animations(s0, anim_ids, preset_idx=2)

    # 2) شرائح المحتوى
    img_budget = 2
    prev_layout = ""
    for idx, sl in enumerate(plan.get("slides", []), start=2):
        slide = prs.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = bg_rgb
        add_slide_transition(slide, trans, use_morph=(idx == 2))
        s_anim = []

        num_x = Inches(11.8) if is_rtl else Inches(0.8)
        nb = add_rounded_card(slide, num_x, Inches(0.5), Inches(0.75), Inches(0.58), acc_rgb)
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
        h_txt = str(sl.get("heading", ""))[:60]
        hp.text = h_txt
        hp.font.name = font_name
        hp.font.size = Pt(fit_pt(h_txt, 26, 42))
        hp.font.bold = True
        hp.font.color.rgb = txt_rgb
        set_rtl(hp, is_rtl)
        s_anim.append(htb.shape_id)

        layout = sl.get("layout", "cards_grid")
        if layout == prev_layout:
            layout = "bento_grid" if layout != "bento_grid" else "cards_grid"
        prev_layout = layout

        cards = sl.get("cards") or [{"title": f"0{i+1}", "body": b} for i, b in enumerate((sl.get("bullets") or [])[:3])]
        bullets = [str(b)[:105] for b in (sl.get("bullets") or [])[:3]]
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
            n_rows = len(rows) + 1
            n_cols = len(headers)
            table_shape = slide.shapes.add_table(n_rows, n_cols, Inches(0.8), Inches(1.75), Inches(11.73), Inches(4.8))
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
                for c_i in range(n_cols):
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

                ktb = slide.shapes.add_textbox(cx + Inches(0.25), Inches(2.65), Inches(3.15), Inches(3.0))
                ktf = ktb.text_frame
                ktf.word_wrap = True
                vp = ktf.paragraphs[0]
                vp.text = str(kpi.get("value", ""))[:12]
                vp.font.name = "DejaVu Sans"
                vp.font.size = Pt(44)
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
                dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, cx + Inches(1.45), Inches(2.2), Inches(0.75), Inches(0.75))
                dot.fill.solid()
                dot.fill.fore_color.rgb = acc_rgb
                dot.line.fill.background()
                dp = dot.text_frame.paragraphs[0]
                step_num = (len(ordered) - i) if is_rtl else (i + 1)
                dp.text = f"0{step_num}"
                dp.font.name = "DejaVu Sans"
                dp.font.size = Pt(16)
                dp.font.bold = True
                dp.font.color.rgb = bg_rgb
                dp.alignment = PP_ALIGN.CENTER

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

        elif layout == "two_column" and sl.get("left_col") and sl.get("right_col"):
            cols = [sl["right_col"], sl["left_col"]] if is_rtl else [sl["left_col"], sl["right_col"]]
            for c_i, col in enumerate(cols):
                cx = Inches(0.8 + c_i * 6.05)
                c = add_rounded_card(slide, cx, Inches(1.65), Inches(5.65), Inches(5.0), card_rgb, acc_rgb if c_i == 0 else None, shadow_rgb)
                ctb = slide.shapes.add_textbox(cx + Inches(0.35), Inches(1.95), Inches(4.95), Inches(4.4))
                ctf = ctb.text_frame
                ctf.word_wrap = True
                p1 = ctf.paragraphs[0]
                p1.text = str(col.get("title", ""))[:40]
                p1.font.name = font_name
                p1.font.size = Pt(22)
                p1.font.bold = True
                p1.font.color.rgb = acc_rgb
                set_rtl(p1, is_rtl)
                for it in (col.get("items") or [])[:3]:
                    pi = ctf.add_paragraph()
                    pi.text = f"—  {str(it)[:85]}"
                    pi.font.name = font_name
                    pi.font.size = Pt(17)
                    pi.font.color.rgb = txt_rgb
                    pi.space_before = Pt(16)
                    set_rtl(pi, is_rtl)
                s_anim.extend([c.shape_id, ctb.shape_id])
            rendered = True

        elif layout == "chart" and sl.get("chart"):
            chart_img = generate_chart_image(sl["chart"], theme, work_dir / f"chart_{idx}.png")
            if chart_img and chart_img.exists():
                pic = slide.shapes.add_picture(str(chart_img), Inches(0.8), Inches(1.65), width=Inches(7.0), height=Inches(4.8))
                s_anim.append(pic.shape_id)
                c = add_rounded_card(slide, Inches(8.05), Inches(1.65), Inches(4.48), Inches(4.8), card_rgb, shadow_rgb=shadow_rgb)
                btb = slide.shapes.add_textbox(Inches(8.3), Inches(2.0), Inches(4.0), Inches(4.2))
                s_anim.append(c.shape_id)
            else:
                btb = slide.shapes.add_textbox(Inches(0.9), Inches(1.8), Inches(11.5), Inches(4.6))
            btf = btb.text_frame
            btf.word_wrap = True
            for b_i, b in enumerate(bullets):
                bp = btf.paragraphs[0] if b_i == 0 else btf.add_paragraph
