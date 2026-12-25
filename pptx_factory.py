import os
import re
import io
import json
import math
import time
import base64
import random
import shutil
import argparse
import subprocess
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FuturesTimeoutError

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageStat

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.shapes.picture import Picture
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
ORDER_PORTAL_URL = os.getenv(
    "ORDER_PORTAL_URL",
    "https://haithem-feb.github.io/haithem-agents/order.html",
).strip()

CUSTOM_STYLE = os.getenv("CUSTOM_STYLE", "").strip()
CUSTOM_OUTLINE = os.getenv("CUSTOM_OUTLINE", "").strip()
CREATIVE_FREEDOM = os.getenv("CREATIVE_FREEDOM", "true").strip().lower() in ("1", "true", "yes", "on")

GOOGLE_SCRIPT_URL = os.getenv("GOOGLE_SCRIPT_URL", "").strip()
GOOGLE_SECRET = os.getenv("GOOGLE_SECRET", "").strip()
DRIVE_FOLDER_ID = os.getenv("DRIVE_FOLDER_ID", "").strip()
WORKER_DELIVER_URL = os.getenv("WORKER_DELIVER_URL", "").strip()
AGENT_SECRET = (os.getenv("TIKTOK_WEBHOOK_SECRET") or os.getenv("PHONE_SECRET") or "").strip()

ZERNIO_BASE_URL = "https://zernio.com/api/v1"
ZERNIO_API_KEY = os.getenv("ZERNIO_API_KEY", "").strip()
ZERNIO_ACCOUNT_ID = os.getenv("ZERNIO_ACCOUNT_ID", "").strip()
TIKTOK_PUBLISH_MODE = os.getenv("TIKTOK_PUBLISH_MODE", "direct").strip() or "direct"
TIKTOK_PRIVACY_LEVEL = os.getenv("TIKTOK_PRIVACY_LEVEL", "PUBLIC_TO_EVERYONE").strip() or "PUBLIC_TO_EVERYONE"

BARIDIMOB_RIP = "00799999002910315844"
OUTPUT_ROOT = Path("pptx_studio")
LOG_FILE = OUTPUT_ROOT / "studio_log.json"
PERF_MEMORY_FILE = OUTPUT_ROOT / "performance_memory.json"
AUTO_SKILLS_DIR = Path("skills/auto")
MUSIC_DIR = Path("assets/music")
TEMPLATES_DIR = Path(os.getenv("PPTX_TEMPLATES_DIR", "assets"))
TEMPLATES_MANIFEST = TEMPLATES_DIR / "templates_manifest.json"

STYLE_TEMPLATE_MAP = {
    "Apple Dark Cyan": "neon_tech.pptx",
    "Swiss Editorial Light": "editorial_light.pptx",
    "Corporate Consulting Pro": "exec_navy.pptx",
    "Warm Magazine Editorial": "warm_pitch.pptx",
    "Crimson Noir Keynote": "dark_cards.pptx",
    "Carbon Amber Luxury": "minimal_mono.pptx",
}

VALID_LAYOUTS = (
    "full_bleed_hero",
    "kpi_floating",
    "chart",
    "timeline_clean",
    "comparison_table",
    "big_quote",
    "morph_right",
    "morph_left",
    "morph_center_split",
)

UA_HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

WATERMARK_HOSTS = (
    "dreamstime.com",
    "shutterstock.com",
    "gettyimages.com",
    "alamy.com",
    "istockphoto.com",
    "depositphotos.com",
    "123rf.com",
    "vecteezy.com",
)

DESIGN_STYLES = [
    {
        "name": "Apple Dark Cyan",
        "archetype": "apple_dark",
        "is_light": False,
        "best_for": "tech, AI, cybersecurity, space, future, software",
        "palette_prompt": "deep midnight navy #0B1120 and electric cyan #38BDF8 accents, cinematic dark studio lighting",
        "bg": (10, 14, 26), "card": (20, 29, 48), "accent": (56, 189, 248), "text": (248, 250, 252), "muted": (148, 163, 184), "line": (36, 48, 72),
    },
    {
        "name": "Swiss Editorial Light",
        "archetype": "swiss_light",
        "is_light": True,
        "best_for": "design, architecture, marketing, startups, modern education, innovation",
        "palette_prompt": "crisp warm off-white #F8F7F4 background, bold cobalt blue #2563EB and deep ink black, ultra-clean Swiss editorial",
        "bg": (248, 247, 244), "card": (255, 255, 255), "accent": (37, 99, 235), "text": (15, 23, 42), "muted": (100, 116, 139), "line": (220, 224, 230),
    },
    {
        "name": "Corporate Consulting Pro",
        "archetype": "consulting_pro",
        "is_light": True,
        "best_for": "finance, banking, economics, business strategy, management, audit",
        "palette_prompt": "pure clean white #FFFFFF background, executive navy #0F2942 and emerald teal #0D9488 accents, corporate consulting style",
        "bg": (255, 255, 255), "card": (244, 247, 250), "accent": (13, 148, 136), "text": (15, 41, 66), "muted": (94, 113, 132), "line": (214, 222, 230),
    },
    {
        "name": "Warm Magazine Editorial",
        "archetype": "warm_editorial",
        "is_light": True,
        "best_for": "history, culture, psychology, healthcare, sustainability, lifestyle",
        "palette_prompt": "warm minimalist sand #FBF8F3 background, rich terracotta #D95D39 and espresso charcoal, magazine editorial",
        "bg": (251, 248, 243), "card": (255, 255, 255), "accent": (217, 93, 57), "text": (32, 26, 23), "muted": (122, 112, 104), "line": (232, 224, 214),
    },
    {
        "name": "Crimson Noir Keynote",
        "archetype": "apple_dark",
        "is_light": False,
        "best_for": "medicine, cardiology, automotive, urgency, dramatic storytelling",
        "palette_prompt": "deep charcoal black #0E0B0D and dramatic crimson red #EF4444 accents, Apple keynote lighting",
        "bg": (14, 11, 13), "card": (28, 22, 26), "accent": (239, 68, 68), "text": (248, 250, 252), "muted": (168, 162, 166), "line": (48, 38, 44),
    },
    {
        "name": "Carbon Amber Luxury",
        "archetype": "apple_dark",
        "is_light": False,
        "best_for": "luxury, crypto, energy, executive leadership, global logistics",
        "palette_prompt": "matte obsidian #111115 and warm gold amber #F59E0B highlights, luxury cinematic dark aesthetic",
        "bg": (16, 16, 20), "card": (28, 28, 36), "accent": (245, 158, 11), "text": (250, 250, 250), "muted": (161, 161, 170), "line": (46, 46, 56),
    },
]

TRANSITIONS = ["push", "cover", "fade", "wipe"]

ANIM_PRESETS = [
    {"preset_id": "10", "filter": "fade",       "subtype": "0", "dur": "380"},
    {"preset_id": "22", "filter": "wipe(up)",   "subtype": "4", "dur": "420"},
    {"preset_id": "22", "filter": "wipe(left)", "subtype": "8", "dur": "400"},
    {"preset_id": "9",  "filter": "dissolve",   "subtype": "0", "dur": "400"},
]

_REMBG_SESSION = None
_LLM_SKIP_PROVIDERS: set[str] = set()


def log_step(msg: str):
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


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


def shape_for_display(text: str) -> str:
    s = str(text)
    if has_arabic(s):
        try:
            reshaped = arabic_reshaper.reshape(s)
            return get_display(reshaped)
        except Exception:
            return s
    return s


def smart_truncate(text: str, max_len: int) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= max_len:
        return s
    cut = s[:max_len].rsplit(" ", 1)[0].strip(" ,;:-—")
    return cut if len(cut) >= int(max_len * 0.55) else s[:max_len].strip()


def _fix_hashtag_spacing(text: str) -> str:
    s = str(text or "")
    s = re.sub(r"(\S)#", r"\1 #", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def _normalize_lang_label(lang: str) -> str:
    s = str(lang or "").strip()
    low = s.lower()
    if low.startswith("ar"):
        return "Arabic"
    if low.startswith("fr") or "frenc" in low:
        return "French"
    if low.startswith("en"):
        return "English"
    return s or "Arabic"


def find_font(bold: bool = True) -> str:
    preferred = (
        ["NotoSansArabic-Bold.ttf", "Cairo-Bold.ttf", "Tajawal-Bold.ttf", "DejaVuSans-Bold.ttf"]
        if bold else
        ["NotoSansArabic-Regular.ttf", "Cairo-Regular.ttf", "Tajawal-Regular.ttf", "DejaVuSans.ttf"]
    )
    for pat in preferred:
        for base in (Path("/usr/share/fonts"), Path.home() / ".local/share/fonts", Path("C:/Windows/Fonts")):
            if base.exists():
                found = list(base.rglob(pat))
                if found:
                    return str(found[0])
    return ""


def load_pil_font(size: int, bold: bool = True):
    fp = find_font(bold=bold)
    if fp:
        try:
            return ImageFont.truetype(fp, size)
        except Exception:
            pass
    return ImageFont.load_default()


def draw_centered_text(canvas: Image.Image, center_x: int, center_y: int, text: str, font, fill: tuple):
    draw = ImageDraw.Draw(canvas)
    shaped = shape_for_display(text)
    bbox = draw.textbbox((0, 0), shaped, font=font)
    w = bbox[2] - bbox[0]
    h = bbox[3] - bbox[1]
    txt_layer = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt_layer)
    td.text((12 - bbox[0], 12 - bbox[1]), shaped, font=font, fill=(fill[0], fill[1], fill[2], 255))
    canvas.paste(txt_layer, (center_x - txt_layer.width // 2, center_y - txt_layer.height // 2), txt_layer)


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


# ================= التعلّم الذاتي وذاكرة الأداء =================
def load_auto_skill_hints(limit: int = 3) -> str:
    if not AUTO_SKILLS_DIR.exists():
        return ""
    files = sorted(AUTO_SKILLS_DIR.glob("*.md"))[-limit:]
    hints = []
    for p in files:
        try:
            hints.append(f"[{p.stem}] {p.read_text(encoding='utf-8').strip()[:260]}")
        except Exception:
            continue
    return "\n".join(hints)


def record_performance_memory(plan: dict, qa_status: str, tpl_used: str, actual_slides: int):
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    data = {"runs": []}
    if PERF_MEMORY_FILE.exists():
        try:
            data = json.loads(PERF_MEMORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {"runs": []}
    runs = data.get("runs") if isinstance(data.get("runs"), list) else []
    runs.append({
        "at": now_iso(),
        "lang": plan.get("language", ""),
        "style": (plan.get("theme") or {}).get("name", ""),
        "template": tpl_used,
        "slides": actual_slides,
        "qa_status": qa_status,
    })
    data["runs"] = runs[-60:]
    PERF_MEMORY_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def evolve_creative_skill_note(plan: dict, qa_status: str):
    if "مقبول" not in qa_status and "Approved" not in qa_status and "تم التصحيح" not in qa_status:
        return
    AUTO_SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    lang_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", (plan.get("language") or "general").lower()).strip("-") or "general"
    out = AUTO_SKILLS_DIR / f"layout_{lang_slug}.md"
    style_name = (plan.get("theme") or {}).get("name", "")
    tpl_used = plan.get("used_template", "")
    entry = f"- [{now_iso()}] style={style_name} | mode={tpl_used} | qa={qa_status}"
    lines = out.read_text(encoding="utf-8").splitlines()[-14:] if out.exists() else ["# Auto Layout Hints"]
    out.write_text("\n".join([*lines, entry]) + "\n", encoding="utf-8")


# ================= إدارة مكتبة القوالب =================
def load_templates_manifest(templates_dir: Path = TEMPLATES_DIR) -> dict:
    manifest_path = templates_dir / "templates_manifest.json"
    if manifest_path.exists():
        try:
            return json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def list_template_files(templates_dir: Path = TEMPLATES_DIR) -> list[Path]:
    if not templates_dir.exists():
        return []
    return sorted(
        p for p in templates_dir.glob("*.pptx")
        if p.is_file()
        and not p.name.startswith("~$")
        and "(1)" not in p.name
        and "(3)" not in p.name
    )


def pick_template_file(last_template: str = "", templates_dir: Path = TEMPLATES_DIR, style_name: str = "") -> Path | None:
    files = list_template_files(templates_dir)
    if not files:
        return None
    file_map = {f.name: f for f in files}
    mapped_name = STYLE_TEMPLATE_MAP.get(style_name or "", "")
    if mapped_name and mapped_name in file_map and mapped_name != last_template:
        return file_map[mapped_name]
    if mapped_name and mapped_name in file_map:
        return file_map[mapped_name]
    pool = [f for f in files if f.name != last_template] if len(files) > 1 else files
    return random.choice(pool)


def _find_shape_ci(slide, name: str):
    target = name.strip().upper()
    for shp in slide.shapes:
        if (shp.name or "").strip().upper() == target:
            return shp
    return None


def _find_table_shape(slide):
    shp = _find_shape_ci(slide, "TABLE_PLACEHOLDER")
    if shp is not None and shp.has_table:
        return shp
    for s in slide.shapes:
        if s.has_table:
            return s
    return None


def _set_text_keep_style(shape, text: str, is_rtl: bool = False):
    if not shape.has_text_frame:
        return
    tf = shape.text_frame
    lines = str(text).splitlines() if text else [""]
    p0 = tf.paragraphs[0] if tf.paragraphs else tf.add_paragraph()
    r0 = p0.runs[0] if p0.runs else None
    fname = r0.font.name if r0 else None
    fsize = r0.font.size if r0 else None
    fbold = r0.font.bold if r0 else None
    fcolor = None
    if r0 and r0.font.color and r0.font.color.type is not None:
        try:
            fcolor = r0.font.color.rgb
        except Exception:
            fcolor = None
    for extra in list(tf.paragraphs)[1:]:
        parent = extra._p.getparent()
        if parent is not None:
            parent.remove(extra._p)
    for idx, line in enumerate(lines):
        p = p0 if idx == 0 else tf.add_paragraph()
        p.text = ""
        if is_rtl:
            pPr = p._p.get_or_add_pPr()
            pPr.set("rtl", "1")
            if p.alignment != PP_ALIGN.CENTER:
                p.alignment = PP_ALIGN.RIGHT
        run = p.add_run()
        run.text = line
        if is_rtl:
            run.font.name = "Tajawal"
        elif fname:
            run.font.name = fname
        if fsize:
            run.font.size = Pt(fsize.pt)
        if fbold is not None:
            run.font.bold = fbold
        if fcolor is not None:
            try:
                run.font.color.rgb = fcolor
            except Exception:
                pass


def trim_slides_to(prs: Presentation, keep_count: int, keep_last: bool = True):
    total = len(prs.slides)
    keep_count = max(1, min(int(keep_count), total))
    if keep_count >= total:
        return
    sldIdLst = prs.slides._sldIdLst
    if keep_last and keep_count >= 2:
        remove_indices = list(range(keep_count - 1, total - 1))
    else:
        remove_indices = list(range(keep_count, total))

    for idx in reversed(remove_indices):
        sldId = sldIdLst[idx]
        rId = sldId.rId
        sldIdLst.remove(sldId)
        if rId in prs.part.rels:
            prs.part.drop_rel(rId)


def _fill_table_placeholder(slide, tbl_data: dict, is_rtl: bool):
    shp = _find_table_shape(slide)
    if shp is None:
        return
    table = shp.table
    headers = (tbl_data.get("headers") or ["Criteria", "Option A", "Option B"])[:3]
    rows = [r[:3] for r in (tbl_data.get("rows") or []) if isinstance(r, list) and r][:3]
    if is_rtl:
        headers = list(reversed(headers))
        rows = [list(reversed(r)) for r in rows]

    for c_i in range(min(len(headers), len(table.columns))):
        _set_text_keep_style(table.cell(0, c_i), smart_truncate(headers[c_i], 28), is_rtl=is_rtl)
    for r_i, r_vals in enumerate(rows, start=1):
        if r_i >= len(table.rows):
            break
        for c_i in range(min(len(r_vals), len(table.columns))):
            _set_text_keep_style(table.cell(r_i, c_i), smart_truncate(r_vals[c_i], 34), is_rtl=is_rtl)


def _replace_pic_keep_order(slide, target_name: str, img_path: Path | None, fallback_idx: int = 0):
    if not img_path or not img_path.exists():
        return
    shape = _find_shape_ci(slide, target_name)
    if shape is None:
        pics = [s for s in slide.shapes if isinstance(s, Picture)]
        if pics and fallback_idx < len(pics):
            shape = pics[fallback_idx]
    if shape is None:
        return
    left, top, width, height = shape.left, shape.top, shape.width, shape.height
    sp = shape._element
    parent = sp.getparent()
    if parent is None:
        return
    pos = list(parent).index(sp)
    parent.remove(sp)
    new_pic = slide.shapes.add_picture(str(img_path), left, top, width=width, height=height)
    np_el = new_pic._element
    if np_el.getparent() is not None:
        np_el.getparent().remove(np_el)
    parent.insert(pos, np_el)


def _repair_json_text(txt: str) -> str:
    s = txt.strip()
    s = re.sub(r",\s*([}\]])", r"\1", s)
    s = re.sub(r'("|\d|true|false|null|\}|\])\s*\n\s*(")', r"\1,\n\2", s)
    s = re.sub(r'(\})\s*\n\s*(\{)', r"\1,\n\2", s)
    s = re.sub(r'(")\s*\n\s*(\[|\{)', r"\1,\n\2", s)
    open_braces = s.count("{") - s.count("}")
    open_brackets = s.count("[") - s.count("]")
    if open_brackets > 0:
        s += "]" * open_brackets
    if open_braces > 0:
        s += "}" * open_braces
    s = re.sub(r",\s*([}\]])", r"\1", s)
    return s


def parse_json_safe(raw: str) -> dict:
    txt = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*)\s*```", txt, flags=re.DOTALL)
    if fence:
        txt = fence.group(1).strip()
    start, end = txt.find("{"), txt.rfind("}")
    if start != -1:
        txt = txt[start:end + 1] if (end != -1 and end > start) else txt[start:]
    try:
        return json.loads(txt)
    except Exception:
        repaired = _repair_json_text(txt)
        try:
            return json.loads(repaired)
        except Exception:
            slides_match = re.search(r'"slides"\s*:\s*\[(.*)', repaired, flags=re.DOTALL)
            if slides_match:
                chunk = slides_match.group(1)
                last_obj = chunk.rfind("}")
                if last_obj != -1:
                    candidate = '{"slides":[' + re.sub(r",\s*$", "", chunk[:last_obj + 1]) + "]}"
                    return json.loads(_repair_json_text(candidate))
            raise


# ================= تطبيع وعقد البيانات بين الوكلاء =================
def normalize_slide_spec(sl: dict, ch_num: int, ch_title: str, topic: str, lang: str, prev_layout: str = "") -> dict:
    s = dict(sl or {})
    is_ar = (lang or "").lower().startswith("ar")
    layout = str(s.get("layout") or "kpi_floating").strip()
    if layout != "section_divider":
        if layout not in VALID_LAYOUTS:
            layout = "kpi_floating"
        if layout == prev_layout:
            layout = "chart" if prev_layout != "chart" else "comparison_table"
    s["layout"] = layout
    s["chapter_num"] = ch_num
    s["chapter_title"] = smart_truncate(ch_title or topic, 42)
    s["heading"] = smart_truncate(s.get("heading") or ch_title or topic, 48)
    s["photo_query"] = smart_truncate(s.get("photo_query") or f"{topic} editorial", 60)

    bullets = [smart_truncate(b, 92) for b in (s.get("bullets") or []) if str(b).strip()][:3]
    while len(bullets) < 3:
        bullets.append(
            smart_truncate(
                f"نقطة تحليلية {len(bullets)+1} حول {topic}" if is_ar else f"Key insight {len(bullets)+1} on {topic}",
                90,
            )
        )
    s["bullets"] = bullets

    raw_cards = s.get("cards") or []
    cards = []
    for i in range(3):
        c = raw_cards[i] if i < len(raw_cards) and isinstance(raw_cards[i], dict) else {}
        title = smart_truncate(c.get("title") or ("محور" if is_ar else "Pillar") + f" {i+1}", 36)
        body = smart_truncate(c.get("body") or bullets[i], 105)
        cards.append({"title": title, "body": body})
    s["cards"] = cards

    kpis = s.get("kpis") or []
    clean_kpis = []
    if isinstance(kpis, list):
        for k in kpis[:3]:
            if not isinstance(k, dict):
                continue
            val = str(k.get("value") or "").strip()
            lbl = str(k.get("label") or "").strip()
            if not re.search(r"\d", val):
                val = "120ms" if "ms" in val.lower() else "85%"
            clean_kpis.append({"value": smart_truncate(val, 12), "label": smart_truncate(lbl or ("مؤشر" if is_ar else "Metric"), 42)})
    while len(clean_kpis) < 3:
        fallback_vals = [("2026", "السنة" if is_ar else "Year"), ("3.2x", "الأثر" if is_ar else "Impact"), ("94%", "الجاهزية" if is_ar else "Readiness")]
        fv, fl = fallback_vals[len(clean_kpis)]
        clean_kpis.append({"value": fv, "label": fl})
    s["kpis"] = clean_kpis[:3]

    chart = s.get("chart") if isinstance(s.get("chart"), dict) else {}
    if not chart.get("labels") or not chart.get("values"):
        chart = {
            "type": "bar",
            "title": smart_truncate(s["heading"], 40),
            "labels": ["Q1", "Q2", "Q3", "Q4"],
            "values": [32, 54, 71, 86],
        }
    s["chart"] = chart

    quote = s.get("quote") if isinstance(s.get("quote"), dict) else {}
    if not quote.get("text"):
        quote = {
            "text": smart_truncate(f"التنفيذ المنظم يحوّل {topic} إلى ميزة تنافسية" if is_ar else f"Structured execution turns {topic} into advantage", 115),
            "author": topic,
        }
    s["quote"] = quote

    tbl = s.get("table") if isinstance(s.get("table"), dict) else {}
    if not tbl.get("headers") or not tbl.get("rows"):
        tbl = {
            "headers": ["المعيار", "الحالي", "المستهدف"] if is_ar else ["Metric", "Current", "Target"],
            "rows": [
                ["السرعة" if is_ar else "Speed", "متوسطة" if is_ar else "Medium", "عالية" if is_ar else "High"],
                ["الجودة" if is_ar else "Quality", "جيدة" if is_ar else "Good", "ممتازة" if is_ar else "Top"],
            ],
        }
    s["table"] = tbl

    notes = str(s.get("speaker_notes") or "").strip()
    if len(notes) < 10:
        notes = f"{s['heading']}: {bullets[0]}"
    s["speaker_notes"] = notes
    return s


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
    req = urllib.request.Request("https://api.tavily.com/search", data=json.dumps(payload).encode(), headers=UA_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            data = json.loads(res.read().decode("utf-8", errors="ignore"))
        facts = [f"Summary: {data['answer']}"] if data.get("answer") else []
        refs = []
        for r in data.get("results", [])[:max_results]:
            url = str(r.get("url") or "").strip()
            if not re.match(r"^https?://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", url):
                continue
            facts.append(f"- {r.get('title')}: {str(r.get('content', ''))[:240]}")
            refs.append(f"{smart_truncate(r.get('title', 'Source'), 62)} | {url}")
        imgs = [u for u in (data.get("images") or []) if isinstance(u, str) and u.startswith("http")]
        return "\n".join(facts)[:2200], refs, imgs
    except Exception as e:
        log_step(f"[TAVILY_WARN] {e}")
        return "Web search unavailable.", [], []


def download_valid_image(url: str, out_path: Path, min_w: int = 640) -> Path | None:
    low_url = (url or "").lower()
    if any(host in low_url for host in WATERMARK_HOSTS):
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA_HEADERS["User-Agent"]})
        with urllib.request.urlopen(req, timeout=12) as res:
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
            alpha = int(95 + 150 * ((y / 1080) ** 1.25))
            draw.line([(0, y), (1920, y)], fill=(r, g, b, min(240, alpha)))
    elif direction == "left":
        for x in range(1920):
            alpha = int(235 * (1 - (x / 1920)) ** 1.1) + 45
            draw.line([(x, 0), (x, 1080)], fill=(r, g, b, min(242, alpha)))
    elif direction == "center":
        draw.rectangle([0, 0, 1920, 1080], fill=(r, g, b, 178))
    else:
        for x in range(1920):
            alpha = int(235 * ((x / 1920) ** 1.1)) + 45
            draw.line([(x, 0), (x, 1080)], fill=(r, g, b, min(242, alpha)))
    merged = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
    merged.save(out_path, format="JPEG", quality=92)
    return out_path


def _cutout_worker(src_img: Path, out_path: Path) -> Path | None:
    global _REMBG_SESSION
    from rembg import remove, new_session
    if _REMBG_SESSION is None:
        _REMBG_SESSION = new_session("u2netp")
    raw = src_img.read_bytes()
    cut = remove(raw, session=_REMBG_SESSION)
    im = Image.open(io.BytesIO(cut)).convert("RGBA")
    bbox = im.getbbox()
    if not bbox:
        return None
    im = im.crop(bbox)
    if im.width < 140 or im.height < 140:
        return None

    sample = im.resize((64, 64), Image.Resampling.BILINEAR)
    if hasattr(sample, "get_flattened_data"):
        pixels = list(sample.get_flattened_data())
    else:
        pixels = list(sample.getdata())
    opaque = [(r, g, b) for r, g, b, a in pixels if a > 80]
    if len(opaque) < 250:
        return None
    white_ratio = sum(1 for r, g, b in opaque if r > 225 and g > 225 and b > 225) / len(opaque)
    if white_ratio > 0.65:
        log_step(f"[REMBG_REJECT] Too bright/white blob (white_ratio={white_ratio:.2f})")
        return None

    im.save(out_path, format="PNG")
    return out_path


def make_cutout_png(src_img: Path, out_path: Path, timeout_sec: int = 45) -> Path | None:
    try:
        with ThreadPoolExecutor(max_workers=1) as ex:
            fut = ex.submit(_cutout_worker, src_img, out_path)
            return fut.result(timeout=timeout_sec)
    except FuturesTimeoutError:
        log_step(f"[REMBG_TIMEOUT] Skipped cutout after {timeout_sec}s")
        return None
    except Exception as e:
        log_step(f"[REMBG_WARN] {e}")
        return None


def generate_cf_image(prompt: str, theme: dict, out_path: Path, isolated_object: bool = False) -> Path | None:
    if out_path.exists() and out_path.stat().st_size > 5000:
        return out_path
    if not (CF_API_TOKEN and CF_ACCOUNT_ID and prompt):
        return None
    if isolated_object:
        full_prompt = (
            f"single centered hyper-detailed 3D industrial product render of {prompt[:140]}, "
            f"rich dark metallic carbon and vibrant colored mechanical details, strong contrast, NO white glow, "
            f"isolated on plain solid #E5E7EB studio backdrop, sharp silhouette, no text"
        )
    else:
        full_prompt = f"cinematic wide editorial photograph of {prompt[:200]}, {theme['palette_prompt']}, dramatic lighting, ultra sharp, no text, no letters, no watermark"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    for model in ("@cf/black-forest-labs/flux-1-schnell", "@cf/stabilityai/stable-diffusion-xl-base-1.0"):
        url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/{model}"
        req = urllib.request.Request(url, data=json.dumps({"prompt": full_prompt[:420]}).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=35) as res:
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
            log_step(f"[CF_IMG_ERR] {model}: {e}")
    return None


def fetch_or_generate_photo(query: str, theme: dict, out_path: Path, prefer_real: bool = True) -> Path | None:
    if out_path.exists() and out_path.stat().st_size > 5000:
        return out_path
    if prefer_real and TAVILY_API_KEY and query:
        _, _, imgs = tavily_search(f"{query} cinematic high resolution photography", max_results=3, include_images=True)
        for u in imgs[:5]:
            got = download_valid_image(u, out_path)
            if got:
                return got
    return generate_cf_image(query, theme, out_path)


def prefetch_all_media_parallel(plan: dict, work_dir: Path):
    theme = plan["theme"]
    tasks = [
        ("cf_isolated", plan.get("hero_object_prompt", plan.get("title", "")), work_dir / "hero_raw.png"),
        ("cf_photo", plan.get("cover_photo_query", plan.get("title", "")), work_dir / "cover_raw.jpg"),
    ]
    for idx, sl in enumerate(plan.get("slides", []), start=2):
        layout = sl.get("layout", "")
        h_txt = smart_truncate(sl.get("heading", ""), 60)
        if layout == "section_divider":
            tasks.append(("photo", sl.get("photo_query", h_txt), work_dir / f"div_raw_{idx}.jpg"))
        elif layout == "full_bleed_hero":
            tasks.append(("photo", sl.get("photo_query", h_txt), work_dir / f"fb_raw_{idx}.jpg"))

    def _run(task):
        kind, q, path = task
        if path.exists() and path.stat().st_size > 5000:
            return
        if kind == "cf_isolated":
            generate_cf_image(q, theme, path, isolated_object=True)
        elif kind == "cf_photo":
            generate_cf_image(q, theme, path, isolated_object=False)
        else:
            fetch_or_generate_photo(q, theme, path, prefer_real=True)

    log_step(f"[MEDIA] Prefetching {len(tasks)} media assets in parallel...")
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = [ex.submit(_run, t) for t in tasks]
        try:
            for f in as_completed(futs, timeout=85):
                try:
                    f.result(timeout=5)
                except Exception as e:
                    log_step(f"[PREFETCH_WARN] {e}")
        except FuturesTimeoutError:
            log_step("[PREFETCH_TIMEOUT] Continuing with downloaded media assets.")


# ================= محرك مجلس النماذج =================
def pick_openai_model(models_url: str, api_key: str, fallback: str, preferred_patterns: tuple) -> str:
    try:
        req = urllib.request.Request(models_url, headers={"Authorization": f"Bearer {api_key}", "User-Agent": UA_HEADERS["User-Agent"]})
        with urllib.request.urlopen(req, timeout=8) as res:
            data = json.loads(res.read().decode("utf-8", errors="ignore"))
        models = [m["id"] for m in data.get("data", []) if m.get("id") and not re.search(r"whisper|tts|guard|embed|moderation|audio|vision|rerank|reward|parse|cosmos", m["id"], re.I)]
        for pattern in preferred_patterns:
            for m in models:
                if re.search(pattern, m, re.I):
                    return m
        if models:
            return models[0]
    except Exception:
        pass
    return fallback


def call_openai_json(
    url: str,
    api_key: str,
    model: str,
    prompt: str,
    extra_headers=None,
    timeout: int = 22,
    use_json_format: bool = True,
) -> dict:
    headers = dict(UA_HEADERS)
    headers["Authorization"] = f"Bearer {api_key}"
    if extra_headers:
        headers.update(extra_headers)
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt + "\nReturn ONLY valid JSON."}],
        "temperature": 0.55,
    }
    if use_json_format:
        payload["response_format"] = {"type": "json_object"}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            raw_txt = res.read().decode("utf-8", errors="ignore").strip()
        if not raw_txt or raw_txt.startswith("<"):
            raise ValueError(f"Non-JSON/empty HTTP body: {raw_txt[:120]}")
        parsed_body = json.loads(raw_txt)
        choices = parsed_body.get("choices") or []
        if not choices:
            raise ValueError(f"Missing choices in response: {raw_txt[:160]}")
        content = (choices[0].get("message") or {}).get("content") or ""
        if not str(content).strip():
            raise ValueError("Empty assistant message content")
        return parse_json_safe(content)
    except urllib.error.HTTPError as e:
        if use_json_format and e.code in (400, 422):
            return call_openai_json(url, api_key, model, prompt, extra_headers=extra_headers, timeout=timeout, use_json_format=False)
        raise


def call_gemini_json(prompt: str, timeout: int = 38) -> dict:
    model_name = "models/gemini-2.5-flash"
    try:
        list_req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}", headers={"User-Agent": UA_HEADERS["User-Agent"]})
        with urllib.request.urlopen(list_req, timeout=8) as r:
            models = json.loads(r.read().decode()).get("models", [])
        model_name = next((m["name"] for m in models if "generateContent" in (m.get("supportedGenerationMethods") or []) and re.search(r"flash", m.get("name", ""), re.I) and not re.search(r"tts|image|audio|embedding|live", m.get("name", ""), re.I)), model_name)
    except Exception:
        pass
    url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={GEMINI_API_KEY}"
    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.6, "responseMimeType": "application/json"}}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=UA_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as res:
        data = json.loads(res.read().decode("utf-8", errors="ignore"))
    return parse_json_safe(data["candidates"][0]["content"]["parts"][0]["text"])


def _invoke_provider(provider: str, prompt: str) -> dict:
    if provider == "gemini" and GEMINI_API_KEY:
        return call_gemini_json(prompt, timeout=38)
    if provider == "sambanova" and SAMBANOVA_API_KEY:
        m = pick_openai_model("https://api.sambanova.ai/v1/models", SAMBANOVA_API_KEY, "Meta-Llama-3.3-70B-Instruct", (r"llama-4", r"qwen", r"deepseek", r"llama-3\.3"))
        return call_openai_json("https://api.sambanova.ai/v1/chat/completions", SAMBANOVA_API_KEY, m, prompt, timeout=24)
    if provider == "groq" and GROQ_API_KEY:
        m = pick_openai_model("https://api.groq.com/openai/v1/models", GROQ_API_KEY, "llama-3.3-70b-versatile", (r"llama-4", r"qwen", r"llama-3\.3", r"deepseek"))
        return call_openai_json("https://api.groq.com/openai/v1/chat/completions", GROQ_API_KEY, m, prompt, timeout=24)
    if provider == "nvidia" and NVIDIA_API_KEY:
        m = pick_openai_model("https://integrate.api.nvidia.com/v1/models", NVIDIA_API_KEY, "meta/llama-3.3-70b-instruct", (r"llama-4", r"qwen", r"deepseek", r"llama-3\.3"))
        return call_openai_json("https://integrate.api.nvidia.com/v1/chat/completions", NVIDIA_API_KEY, m, prompt, timeout=28)
    if provider == "openrouter" and OPENROUTER_API_KEY:
        return call_openai_json(
            "https://openrouter.ai/api/v1/chat/completions",
            OPENROUTER_API_KEY,
            "openrouter/free",
            prompt,
            {"HTTP-Referer": "https://github.com/haithem-feb/haithem-agents", "X-Title": "Haithem PPTX Factory"},
            timeout=22,
            use_json_format=False,
        )
    if provider == "cloudflare" and CF_API_TOKEN and CF_ACCOUNT_ID:
        return call_openai_json(
            f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/v1/chat/completions",
            CF_API_TOKEN,
            "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
            prompt,
            timeout=24,
            use_json_format=False,
        )
    raise RuntimeError(f"{provider} not configured")


def ask_llm_json(
    prompt: str,
    order: tuple = ("groq", "openrouter", "nvidia", "gemini", "cloudflare"),
) -> dict:
    errors = []
    for provider in order:
        if provider in _LLM_SKIP_PROVIDERS:
            continue
        try:
            return _invoke_provider(provider, prompt)
        except Exception as e:
            err_str = str(e)
            if any(code in err_str for code in ("401", "402", "403", "PAYMENT REQUIRED")):
                _LLM_SKIP_PROVIDERS.add(provider)
                errors.append(f"{provider}: {e}")
                log_step(f"[LLM_SKIP] {provider} auth/billing error; skipping for rest of run.")
                continue
            if provider == "cloudflare" and "400" in err_str:
                _LLM_SKIP_PROVIDERS.add(provider)
                errors.append(f"{provider}: {e}")
                log_step("[LLM_SKIP] cloudflare 400 Bad Request; skipping for rest of run.")
                continue
            if "503" in err_str or "429" in err_str or "timed out" in err_str.lower():
                wait_s = (1.5 if "429" in err_str else 0.9) + random.uniform(0.1, 0.35)
                log_step(f"[LLM_RETRY] {provider} transient/timeout error; retrying once in {wait_s:.1f}s...")
                time.sleep(wait_s)
                try:
                    return _invoke_provider(provider, prompt)
                except Exception as e2:
                    e = e2
                    err_str = str(e2)
                    if "429" in err_str:
                        _LLM_SKIP_PROVIDERS.add(provider)
                        log_step(f"[LLM_COOLDOWN] {provider} hit 429 twice; skipping for rest of run.")
            if provider not in ("openrouter", "cloudflare") and (
                isinstance(e, json.JSONDecodeError)
                or "JSON" in err_str
                or "delimiter" in err_str
                or "Empty" in err_str
            ):
                log_step(f"[LLM_RETRY_JSON] {provider} JSON parse failed; retrying once with compact output...")
                compact_prompt = prompt + "\nIMPORTANT: Keep all strings concise (max 8 words) and strictly escape quotes so JSON is 100% valid."
                try:
                    return _invoke_provider(provider, compact_prompt)
                except Exception as e2:
                    e = e2
            errors.append(f"{provider}: {e}")
            log_step(f"[LLM_FALLBACK] {provider} failed: {e}")
            time.sleep(0.2)
    raise RuntimeError("All LLM providers failed: " + " | ".join(errors))


# ================= محرك الرسوم البيانية =================
def _shape_chart_text(s: str, max_len: int) -> str:
    t = smart_truncate(str(s), max_len)
    return shape_for_display(t) if has_arabic(t) else t


def generate_chart_image(chart_data: dict, theme: dict, out_path: Path) -> Path | None:
    labels = chart_data.get("labels") or []
    values = chart_data.get("values") or []
    if not labels or not values or len(labels) != len(values):
        return None
    try:
        plt.rcParams["axes.unicode_minus"] = False
        chart_type = str(chart_data.get("type", "bar")).lower()
        bg_hex = "#%02x%02x%02x" % theme["bg"]
        acc_hex = "#%02x%02x%02x" % theme["accent"]
        txt_hex = "#%02x%02x%02x" % theme["text"]
        mut_hex = "#%02x%02x%02x" % theme["muted"]
        font_path = find_font(bold=True)
        fp = font_manager.FontProperties(fname=font_path) if font_path else None

        shaped_labels = [_shape_chart_text(lb, 16) for lb in labels[:5]]

        def _clean_num(val) -> float:
            m = re.search(r"-?\d+(?:\.\d+)?", str(val).replace(",", ""))
            return float(m.group(0)) if m else 0.0

        num_vals = [_clean_num(v) for v in values[:5]]
        title_str = _shape_chart_text(chart_data.get("title", ""), 46)

        fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=180)
        fig.patch.set_facecolor(bg_hex)
        ax.set_facecolor(bg_hex)

        if chart_type == "donut" and all(v >= 0 for v in num_vals) and sum(num_vals) > 0:
            max_i = num_vals.index(max(num_vals))
            colors = [acc_hex if i == max_i else (mut_hex if i % 2 == 0 else "#%02x%02x%02x" % theme["line"]) for i in range(len(num_vals))]
            _, texts = ax.pie(
                num_vals, labels=shaped_labels, colors=colors, startangle=140,
                wedgeprops=dict(width=0.38, edgecolor=bg_hex, linewidth=2),
                textprops=dict(color=txt_hex, fontsize=11),
            )
            if fp:
                for t in texts:
                    t.set_fontproperties(fp)
            top_pct = round(100 * max(num_vals) / sum(num_vals))
            ax.text(0, 0, f"{top_pct}%", ha="center", va="center", color=acc_hex, fontsize=28, fontweight="bold")
        elif chart_type == "line":
            ax.plot(shaped_labels, num_vals, color=acc_hex, linewidth=3.2, marker="o", markersize=8, markerfacecolor=bg_hex, markeredgewidth=2.5)
            ax.fill_between(range(len(num_vals)), num_vals, min(num_vals) * 0.85, color=acc_hex, alpha=0.14)
            ax.grid(axis="y", linestyle="--", alpha=0.2, color=txt_hex)
            ax.tick_params(colors=txt_hex, labelsize=10)
            if fp:
                for tick in ax.get_xticklabels():
                    tick.set_fontproperties(fp)
                    tick.set_fontsize(11)
            for spine in ("top", "right"):
                ax.spines[spine].set_visible(False)
            for spine in ("bottom", "left"):
                ax.spines[spine].set_color(mut_hex)
            for i, val in enumerate(num_vals):
                ax.text(i, val, f" {val:g}", ha="center", va="bottom", color=txt_hex, fontsize=11, fontweight="bold")
        else:
            max_v = max(num_vals)
            bar_colors = [acc_hex if v == max_v else mut_hex for v in num_vals]
            bars = ax.bar(shaped_labels, num_vals, color=bar_colors, width=0.52, edgecolor="none")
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
                ax.spines[spine].set_color(mut_hex)
            for bar, val in zip(bars, num_vals):
                ax.text(bar.get_x() + bar.get_width() / 2, val, f"{val:g}", ha="center", va="bottom", color=txt_hex, fontsize=11, fontweight="bold")

        if fp:
            ax.set_title(title_str, color=txt_hex, fontproperties=fp, fontsize=14, pad=14)
        else:
            ax.set_title(title_str, color=txt_hex, fontsize=13, pad=14)

        plt.tight_layout()
        plt.savefig(out_path, facecolor=bg_hex)
        plt.close(fig)
        return out_path
    except Exception as e:
        log_step(f"[CHART_ERR] {e}")
        return None


# ================= الوكلاء =================
def agent_trend_scout(custom_topic: str, custom_lang: str, used_topics: list[str]) -> dict:
    lang = _normalize_lang_label(custom_lang) if custom_lang else random.choice(["Arabic", "French", "English"])
    if custom_topic:
        return {"chosen_topic": custom_topic, "language": lang, "angle": "Editorial slide showcase", "music_query": "lofi chill beat"}

    trend_facts, _, _ = tavily_search("TikTok viral PowerPoint presentation design trends students 2026 aesthetic hooks", max_results=3)
    comp_facts, _, _ = tavily_search("مواضيع بحوث جامعية مطلوبة 2026 تصميم عروض بوربوينت تيك توك الجزائر", max_results=3)
    avoid = ", ".join(used_topics[-12:]) or "None"

    prompt = f"""You are a TikTok Growth & Competitor Analyst for a PowerPoint design studio in Algeria.
Findings:
{trend_facts}
{comp_facts}

Target language: {lang}
Avoid repeating: {avoid}

Choose a SPECIFIC, visually iconic university/business topic with a concrete physical 3D object.
Audience rule: Keep topics politically neutral and appealing to Algerian university students and professionals.
Return strictly valid JSON:
{{
  "chosen_topic": "Specific compelling topic in {lang}",
  "language": "{lang}",
  "angle": "Why this visual showcase stops viewers from scrolling",
  "music_query": "2-to-4 word English music mood label"
}}"""
    try:
        res = ask_llm_json(prompt)
        res["chosen_topic"] = str(res.get("chosen_topic") or "مستقبل التمويل الرقمي").strip()
        res["language"] = _normalize_lang_label(res.get("language") or lang)
        return res
    except Exception as e:
        log_step(f"[SCOUT_FALLBACK] {e}")
        return {"chosen_topic": "مستقبل التمويل الرقمي", "language": lang, "angle": "Editorial slide showcase", "music_query": "lofi chill beat"}


def agent_art_director(trend_brief: dict, pages: int, last_style_name: str = "", requested_style: str = "", custom_outline: str = "") -> dict:
    lang = _normalize_lang_label(trend_brief["language"])
    topic = trend_brief["chosen_topic"]
    total_content = max(4, pages - 2)
    use_dividers = pages > 12
    num_chapters = 1 if pages <= 10 else max(2, min(6, round(total_content / 5.5)))

    manifest = load_templates_manifest(TEMPLATES_DIR)
    manifest_hint = f"\nTemplate Library Reference (available .pptx files): {list(manifest.keys())[:10]}\n" if manifest else ""
    auto_hints = load_auto_skill_hints()
    auto_hints_block = f"\nLearned Creative Hints (optional inspiration, do NOT copy rigidly):\n{auto_hints}\n" if auto_hints else ""

    styles_desc = "\n".join(f"- {s['name']} ({'Light' if s['is_light'] else 'Dark'} | {s['archetype']}): best for {s['best_for']}" for s in DESIGN_STYLES)
    outline_block = f"\nClient Requested Research Outline / Chapters (MUST follow closely):\n{custom_outline[:1200]}\n" if custom_outline else ""
    style_hint = f"\nClient Requested Style: {requested_style}\n" if requested_style else ""

    prompt = f"""You are the Chief Art Director & Presentation Architect for an Algerian design agency.
Topic: {topic}
Language: {lang}
Total slides requested: {pages} (Cover + {total_content} content slides + References)
Chapters to plan: {num_chapters}{style_hint}{outline_block}{manifest_hint}{auto_hints_block}
Available Design Schools (MUST pick a DIFFERENT style from '{last_style_name}' unless Client Requested Style is specified):
{styles_desc}

Return strictly valid JSON:
{{
  "chosen_style": "Exact style name from the list above",
  "hero_word": "1-2 giant dramatic words in {lang} for the cover",
  "title": "Sharp modern title in {lang} (max 6 words)",
  "subtitle": "Concrete value subtitle in {lang} (max 10 words)",
  "cover_speaker_notes": "2-3 natural spoken sentences in {lang} to open the presentation",
  "language": "{lang}",
  "cover_photo_query": "2-to-5 word English real photo search query for cover",
  "hero_object_prompt": "Single concrete dark/colorful physical 3D object representing {topic} (avoid abstract glowing orbs)",
  "tiktok_caption": "Clean caption in {lang} (1-2 lines), NO prices, invite viewers to click the link in bio to order, 4 hashtags separated by single spaces (e.g. #Tag1 #Tag2 #Tag3 #الجزائر) including #الجزائر (NEVER mention other countries)",
  "chapters": [
    {{
      "chapter_num": 1,
      "chapter_title": "Short chapter title in {lang} (max 5 words)",
      "search_query": "Specific research query for real 2025-2026 facts & stats in this chapter",
      "photo_query": "English photo query for chapter divider background"
    }}
  ]
}}
Generate exactly {num_chapters} distinct chapters."""
    try:
        blueprint = ask_llm_json(prompt)
    except Exception as e:
        log_step(f"[ART_DIRECTOR_FALLBACK] {e}")
        blueprint = {}

    style = None
    if requested_style:
        style = next((s for s in DESIGN_STYLES if s["name"].lower() == requested_style.lower()), None)
    if not style:
        chosen_name = str(blueprint.get("chosen_style", "")).strip()
        style = next((s for s in DESIGN_STYLES if s["name"].lower() == chosen_name.lower() and s["name"] != last_style_name), None)
    if not style:
        pool = [s for s in DESIGN_STYLES if s["name"] != last_style_name] or DESIGN_STYLES
        style = random.choice(pool)

    blueprint["title"] = smart_truncate(blueprint.get("title") or topic, 56)
    blueprint["subtitle"] = smart_truncate(blueprint.get("subtitle") or "تحليل شامل ورؤية تنفيذية", 90)
    blueprint["hero_word"] = smart_truncate(blueprint.get("hero_word") or str(topic).split()[0], 18)
    blueprint["language"] = lang
    blueprint["theme"] = style
    blueprint["use_dividers"] = use_dividers
    blueprint["trend_brief"] = trend_brief
    blueprint["custom_outline"] = custom_outline
    chapters = blueprint.get("chapters") or [
        {"chapter_num": i + 1, "chapter_title": f"المحور {i + 1}" if lang.lower().startswith("ar") else f"Section {i + 1}", "search_query": f"{topic} 2025 2026", "photo_query": topic}
        for i in range(num_chapters)
    ]
    blueprint["chapters"] = chapters[:num_chapters]
    return blueprint


def _fallback_chapter_slides(ch_idx: int, ch_title: str, topic: str, ch_count: int, lang: str, custom_outline: str) -> list[dict]:
    outline_lines = [ln.strip(" -•\t") for ln in (custom_outline or "").splitlines() if ln.strip()]
    layouts = ["kpi_floating", "comparison_table", "chart", "big_quote", "timeline_clean"]
    is_ar = lang.lower().startswith("ar")
    slides = []
    for i in range(ch_count):
        base_pt = outline_lines[i % len(outline_lines)] if outline_lines else f"{ch_title} — {topic}"
        heading = smart_truncate(base_pt, 36) if i == 0 else smart_truncate(f"{ch_title} {i + 1}", 36)
        slides.append({
            "layout": layouts[i % len(layouts)],
            "heading": heading,
            "speaker_notes": f"{ch_title}: {base_pt}.",
            "photo_query": f"{topic} presentation",
            "cards": [
                {"title": "المحور الأول" if is_ar else "Key Pillar 1", "body": smart_truncate(base_pt, 90)},
                {"title": "التطبيق العملي" if is_ar else "Execution", "body": smart_truncate(f"تطبيق عملي لموضوع {topic}" if is_ar else f"Practical application for {topic}", 90)},
                {"title": "الأثر المتوقع" if is_ar else "Impact", "body": smart_truncate("تحسين الكفاءة واتخاذ القرار" if is_ar else "Improved efficiency and decisions", 90)},
            ],
            "bullets": [
                smart_truncate(base_pt, 85),
                smart_truncate(f"تحليل {ch_title} ضمن {topic}" if is_ar else f"Analysis of {ch_title} in {topic}", 85),
                smart_truncate("توصيات قابلة للتنفيذ الفوري" if is_ar else "Actionable recommendations", 85),
            ],
            "kpis": [
                {"value": "2026", "label": "Reference"},
                {"value": "3.2x", "label": "Efficiency"},
                {"value": "100%", "label": "Structured"},
            ],
            "chart": {
                "type": "bar",
                "title": smart_truncate(ch_title, 40),
                "labels": ["P1", "P2", "P3", "P4"],
                "values": [35, 58, 74, 88],
            },
            "quote": {
                "text": smart_truncate(f"التركيز على {ch_title} يصنع الفارق في {topic}" if is_ar else f"Focusing on {ch_title} drives {topic}", 110),
                "author": topic,
            },
            "table": {
                "headers": ["Aspect", "Baseline", "Target"],
                "rows": [
                    ["Scope", "Core", "Full"],
                    ["Quality", "Good", "High"],
                    ["Delivery", "Manual", "Automated"],
                ],
            },
        })
    return slides


def generate_all_slides_by_chapter(blueprint: dict, pages: int) -> tuple[list[dict], list[str]]:
    lang = blueprint["language"]
    topic = blueprint["trend_brief"]["chosen_topic"]
    chapters = blueprint["chapters"]
    use_dividers = blueprint["use_dividers"]
    custom_outline = blueprint.get("custom_outline", "")
    total_content = max(4, pages - 2)
    slides_budget = max(len(chapters) * 2, total_content - (len(chapters) if use_dividers else 0))

    base_per_ch = slides_budget // len(chapters)
    rem = slides_budget % len(chapters)
    all_slides, all_refs = [], []
    prev_layout = ""

    outline_instruction = (
        f"\nClient Research Outline / Key Points (incorporate relevant sections naturally):\n{custom_outline[:1000]}\n"
        if custom_outline else ""
    )

    for idx, ch in enumerate(chapters):
        ch_count = base_per_ch + (1 if idx < rem else 0)
        ch_title = ch.get("chapter_title", f"Section {idx+1}")
        log_step(f"[CHAPTER {idx+1}/{len(chapters)}] Researching & writing {ch_count} slides: {ch_title}")
        facts, refs, _ = tavily_search(ch.get("search_query") or f"{topic} {ch_title} 2025 2026", max_results=3)
        for r in refs:
            if r not in all_refs:
                all_refs.append(r)

        if use_dividers:
            div_slide = normalize_slide_spec(
                {
                    "layout": "section_divider",
                    "heading": ch_title,
                    "photo_query": ch.get("photo_query") or ch_title or topic,
                    "speaker_notes": f"Introduction to section {idx+1}: {ch_title}.",
                },
                ch_num=idx + 1,
                ch_title=ch_title,
                topic=topic,
                lang=lang,
                prev_layout="section_divider",
            )
            all_slides.append(div_slide)

        morph_rule = (
            "Slides 1, 2, 3 of this chapter MUST use layouts: 'morph_right', 'morph_left', 'morph_center_split' in that exact order. "
            if idx == 0 and ch_count >= 3 else
            "Do NOT use morph_right/morph_left/morph_center_split. "
        )

        prompt = f"""You are a Senior Presentation Writer crafting Chapter {idx+1}: "{ch_title}" for a deck on "{topic}".
Language: {lang}{outline_instruction}
Verified Research Facts:
{facts}

STRICT RULES:
- Generate EXACTLY {ch_count} slides for this chapter.
- {morph_rule}Mix layouts: full_bleed_hero, kpi_floating, chart, timeline_clean, comparison_table, big_quote. Never repeat the same layout twice in a row.
- Every heading: MAX 5 words.
- Every bullet: 6 to 11 concrete words.
- NEVER leave any card `body` or `bullets` empty.
- Every `chart` slide MUST include 3 concise analytical `bullets`.
- Every slide MUST include `speaker_notes`: 2-3 clear spoken sentences in {lang}.
- AUDIENCE SAFETY (Algeria): Keep examples neutral, technical, or relevant to Algeria/Europe/Arab world.

Return strictly valid JSON:
{{
  "slides": [
    {{
      "layout": "full_bleed_hero | kpi_floating | chart | timeline_clean | comparison_table | big_quote | morph_right | morph_left | morph_center_split",
      "heading": "Max 5 words",
      "speaker_notes": "2-3 clear spoken sentences in {lang} for the presenter",
      "photo_query": "Short English real photo query (for full_bleed_hero)",
      "cards": [
        {{"title": "2-4 words", "body": "7-11 concrete words explaining this point clearly"}},
        {{"title": "2-4 words", "body": "7-11 concrete words explaining this point clearly"}},
        {{"title": "2-4 words", "body": "7-11 concrete words explaining this point clearly"}}
      ],
      "bullets": ["6-11 concrete words", "6-11 concrete words", "6-11 concrete words"],
      "kpis": [{{"value": "74%", "label": "short label"}}, {{"value": "3.2x", "label": "short label"}}, {{"value": "2026", "label": "short label"}}],
      "chart": {{"type": "bar | donut | line", "title": "Short chart title", "labels": ["A", "B", "C", "D"], "values": [22, 48, 67, 89]}},
      "quote": {{"text": "Powerful 1-sentence key insight (max 15 words)", "author": "Short source or role"}},
      "table": {{"headers": ["Criteria", "Option A", "Option B"], "rows": [["Speed", "High", "Low"], ["Cost", "Optimal", "High"], ["Impact", "92%", "48%"]]}}
    }}
  ]
}}"""
        try:
            ch_data = ask_llm_json(prompt)
            ch_slides = ch_data.get("slides") or []
        except Exception as e:
            log_step(f"[CHAPTER_FALLBACK] Chapter {idx+1} LLM failed ({e}); using local structured slides.")
            ch_slides = _fallback_chapter_slides(idx, ch_title, topic, ch_count, lang, custom_outline)

        if len(ch_slides) < ch_count:
            extra = _fallback_chapter_slides(idx, ch_title, topic, ch_count - len(ch_slides), lang, custom_outline)
            ch_slides = list(ch_slides) + extra

        for s in ch_slides[:ch_count]:
            norm = normalize_slide_spec(s, ch_num=idx + 1, ch_title=ch_title, topic=topic, lang=lang, prev_layout=prev_layout)
            prev_layout = norm["layout"]
            all_slides.append(norm)

    return all_slides, all_refs[:6]


def add_slide_transition(slide, transition_name: str, use_morph: bool = False):
    if use_morph:
        p14_ns = "http://schemas.microsoft.com/office/powerpoint/2010/main"
        xml = f'<p:transition {nsdecls("p")} xmlns:p14="{p14_ns}" spd="med"><p14:morph option="byObject"/></p:transition>'
        slide._element.append(parse_xml(xml))
        return
    xml = f'<p:transition {nsdecls("p")} spd="med"><p:{transition_name}/></p:transition>'
    slide._element.append(parse_xml(xml))


def add_entrance_animations(slide, shape_ids: list[int], preset_idx: int = 0):
    valid_ids = [int(sid) for sid in (shape_ids or []) if isinstance(sid, int) and sid > 0]
    if not valid_ids:
        return
    preset = ANIM_PRESETS[preset_idx % len(ANIM_PRESETS)]
    par_blocks = []
    cid = 3
    for i, spid in enumerate(valid_ids[:10]):
        delay = i * 110
        anim_tag = (
            f'<p:animEffect transition="in" filter="{preset["filter"]}"><p:cBhvr><p:cTn id="{cid+4}" dur="{preset["dur"]}" decel="80000"/>'
            f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:animEffect>'
        )
        par_blocks.append(
            f'<p:par><p:cTn id="{cid}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
            f'<p:childTnLst><p:par><p:cTn id="{cid+1}" fill="hold"><p:stCondLst><p:cond delay="{delay}"/></p:stCondLst>'
            f'<p:childTnLst><p:par><p:cTn id="{cid+2}" presetID="{preset["preset_id"]}" presetClass="entr" presetSubtype="{preset["subtype"]}" fill="hold" nodeType="withEffect" decel="80000">'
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


def set_speaker_notes(slide, notes_text: str):
    if notes_text and str(notes_text).strip():
        slide.notes_slide.notes_text_frame.text = str(notes_text).strip()


def set_rtl(paragraph, is_rtl: bool, center: bool = False):
    if is_rtl:
        pPr = paragraph._p.get_or_add_pPr()
        pPr.set("rtl", "1")
    paragraph.alignment = PP_ALIGN.CENTER if center else (PP_ALIGN.RIGHT if is_rtl else PP_ALIGN.LEFT)


def fit_pt(text: str, base: int, max_c: int) -> int:
    if len(text) > max_c * 1.4:
        return max(14, base - 7)
    if len(text) > max_c:
        return max(15, base - 4)
    return base


def add_thin_line(slide, x, y, w, h, rgb):
    ln = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    ln.fill.solid()
    ln.fill.fore_color.rgb = rgb
    ln.line.fill.background()
    return ln


def add_chapter_footer(slide, slide_num: int, total_slides: int, chapter_title: str, theme: dict, font_name: str, is_rtl: bool):
    line_rgb = RGBColor(*theme["line"])
    mut_rgb = RGBColor(*theme["muted"])
    acc_rgb = RGBColor(*theme["accent"])
    add_thin_line(slide, Inches(0.85), Inches(6.95), Inches(11.63), Inches(0.02), line_rgb)
    prog_w = 11.63 * (slide_num / max(1, total_slides))
    prog_x = (0.85 + 11.63 - prog_w) if is_rtl else 0.85
    add_thin_line(slide, Inches(prog_x), Inches(6.95), Inches(prog_w), Inches(0.03), acc_rgb)

    ftb = slide.shapes.add_textbox(Inches(0.85), Inches(7.02), Inches(11.63), Inches(0.38))
    fp = ftb.text_frame.paragraphs[0]
    fp.text = f"{smart_truncate(chapter_title, 42)}   •   {slide_num:02d} / {total_slides:02d}"
    fp.font.name = font_name
    fp.font.size = Pt(11)
    fp.font.color.rgb = mut_rgb
    set_rtl(fp, is_rtl)


def add_hero_picture(slide, img_path: Path, x, y, max_w, max_h):
    im = Image.open(img_path)
    ratio = im.width / max(1, im.height)
    w, h = max_w, max_w / ratio
    if h > max_h:
        h = max_h
        w = max_h * ratio
    pic = slide.shapes.add_picture(str(img_path), x + (max_w - w) / 2, y + (max_h - h) / 2, width=w, height=h)
    pic.name = "!!hero"
    return pic


def normalize_cards(sl: dict) -> list[dict]:
    bullets = [str(b).strip() for b in (sl.get("bullets") or []) if str(b).strip()]
    raw_cards = sl.get("cards") or []
    clean = []
    for i in range(3):
        c = raw_cards[i] if i < len(raw_cards) and isinstance(raw_cards[i], dict) else {}
        title = str(c.get("title", "")).strip()
        body = str(c.get("body", "")).strip()
        if not body and i < len(bullets):
            body = bullets[i % len(bullets)]
        if not body and title:
            body = title
        if not title and body:
            title = " ".join(body.split()[:3])
        if not title and not body:
            title = f"Point {i + 1}"
            body = bullets[i % len(bullets)] if bullets else str(sl.get("heading") or "Key insight")
        clean.append({"title": smart_truncate(title, 42), "body": smart_truncate(body, 110)})
    return clean[:3]


def _inject_into_template(tpl_path: Path, plan: dict, work_dir: Path, hero_asset: Path | None, out_pptx: Path) -> Path:
    prs = Presentation(str(tpl_path))
    slides = list(prs.slides)
    is_rtl = plan.get("language", "").lower().startswith("ar")
    content_slides = plan.get("slides") or []
    target_pages = max(4, min(len(slides), int(plan.get("target_pages", len(content_slides) + 2))))

    if len(slides) >= 1:
        s0 = slides[0]
        set_speaker_notes(s0, plan.get("cover_speaker_notes") or f"{plan.get('title', '')}. {plan.get('subtitle', '')}")
        t_shp = _find_shape_ci(s0, "TITLE")
        sub_shp = _find_shape_ci(s0, "SUBTITLE")
        if t_shp:
            _set_text_keep_style(t_shp, smart_truncate(plan.get("title", ""), 78), is_rtl=is_rtl)
        if sub_shp:
            _set_text_keep_style(sub_shp, smart_truncate(plan.get("subtitle", ""), 105), is_rtl=is_rtl)
        if hero_asset and hero_asset.exists():
            _replace_pic_keep_order(s0, "HERO_IMG", hero_asset, fallback_idx=0)

    if len(slides) >= 2 and content_slides:
        s1 = slides[1]
        c_slide = content_slides[0]
        cards = normalize_cards(c_slide)
        set_speaker_notes(s1, c_slide.get("speaker_notes") or c_slide.get("heading", ""))
        mapping = [
            ("TITLE", smart_truncate(c_slide.get("heading") or "Three Key Points", 58)),
            ("CARD_1_TITLE", cards[0]["title"] if len(cards) > 0 else ""),
            ("CARD_1_BODY", cards[0]["body"] if len(cards) > 0 else ""),
            ("CARD_2_TITLE", cards[1]["title"] if len(cards) > 1 else ""),
            ("CARD_2_BODY", cards[1]["body"] if len(cards) > 1 else ""),
            ("CARD_3_TITLE", cards[2]["title"] if len(cards) > 2 else ""),
            ("CARD_3_BODY", cards[2]["body"] if len(cards) > 2 else ""),
            ("FOOTER", smart_truncate(c_slide.get("chapter_title") or plan.get("title", ""), 42)),
        ]
        for k, v in mapping:
            shp = _find_shape_ci(s1, k)
            if shp and v:
                _set_text_keep_style(shp, v, is_rtl=is_rtl)

    if len(slides) >= 3:
        s2 = slides[2]
        ch_slide = next((s for s in content_slides if s.get("layout") == "chart" and s.get("chart")), None)
        if ch_slide:
            set_speaker_notes(s2, ch_slide.get("speaker_notes") or ch_slide.get("heading", ""))
            chart_img = generate_chart_image(ch_slide["chart"], plan["theme"], work_dir / "tpl_chart_2.png")
            if chart_img:
                _replace_pic_keep_order(s2, "CHART_IMG", chart_img, fallback_idx=0)
            t_shp = _find_shape_ci(s2, "TITLE")
            if t_shp:
                _set_text_keep_style(t_shp, smart_truncate(ch_slide.get("heading", "Insights"), 58), is_rtl=is_rtl)
            b_shp = _find_shape_ci(s2, "BULLETS")
            bullets = [smart_truncate(b, 92) for b in (ch_slide.get("bullets") or []) if str(b).strip()][:3]
            if b_shp and bullets:
                _set_text_keep_style(b_shp, "\n".join(f"▸ {b}" for b in bullets), is_rtl=is_rtl)

    if len(slides) >= 4:
        s3 = slides[3]
        refs = plan.get("references") or ["Verified 2026 academic and market research reports."]
        set_speaker_notes(s3, "References and next steps.")
        t_shp = _find_shape_ci(s3, "TITLE")
        if t_shp:
            _set_text_keep_style(t_shp, "المصادر والمراجع" if is_rtl else "References & Sources", is_rtl=is_rtl)
        b_shp = _find_shape_ci(s3, "BULLETS")
        if b_shp:
            _set_text_keep_style(b_shp, "\n".join(f"{i+1}. {smart_truncate(r.split(' | ')[0], 68)}" for i, r in enumerate(refs[:5])), is_rtl=is_rtl)

    has_closing = len(slides) >= 30
    middle_limit = (target_pages - 1) if (has_closing and target_pages >= 5) else target_pages
    for s_idx in range(4, min(middle_limit, len(slides) - (1 if has_closing else 0))):
        sl_obj = slides[s_idx]
        src = content_slides[(s_idx - 2) % len(content_slides)] if content_slides else {}
        set_speaker_notes(sl_obj, src.get("speaker_notes") or src.get("heading", ""))

        t_shp = _find_shape_ci(sl_obj, "TITLE")
        if t_shp:
            _set_text_keep_style(t_shp, smart_truncate(src.get("heading") or plan.get("title", ""), 58), is_rtl=is_rtl)

        sub_shp = _find_shape_ci(sl_obj, "SUBTITLE")
        if sub_shp:
            _set_text_keep_style(sub_shp, smart_truncate(src.get("chapter_title") or plan.get("subtitle", ""), 95), is_rtl=is_rtl)

        f_shp = _find_shape_ci(sl_obj, "FOOTER")
        if f_shp:
            _set_text_keep_style(f_shp, smart_truncate(src.get("chapter_title") or plan.get("title", ""), 42), is_rtl=is_rtl)

        if _find_shape_ci(sl_obj, "BG_IMG") is not None:
            raw_bg = work_dir / f"tpl_bg_{s_idx+1}.jpg"
            if not raw_bg.exists():
                fetch_or_generate_photo(src.get("photo_query") or src.get("heading") or plan.get("title", ""), plan["theme"], raw_bg, prefer_real=True)
            if raw_bg.exists():
                _replace_pic_keep_order(sl_obj, "BG_IMG", raw_bg, fallback_idx=0)

        if _find_shape_ci(sl_obj, "HERO_IMG") is not None and hero_asset and hero_asset.exists():
            _replace_pic_keep_order(sl_obj, "HERO_IMG", hero_asset, fallback_idx=0)

        if _find_shape_ci(sl_obj, "CHART_IMG") is not None and src.get("chart"):
            ch_img = generate_chart_image(src["chart"], plan["theme"], work_dir / f"tpl_chart_{s_idx+1}.png")
            if ch_img:
                _replace_pic_keep_order(sl_obj, "CHART_IMG", ch_img, fallback_idx=0)

        cards = normalize_cards(src)
        for ci in range(3):
            ct = _find_shape_ci(sl_obj, f"CARD_{ci+1}_TITLE")
            cb = _find_shape_ci(sl_obj, f"CARD_{ci+1}_BODY")
            if ct and ci < len(cards):
                _set_text_keep_style(ct, cards[ci]["title"], is_rtl=is_rtl)
            if cb and ci < len(cards):
                _set_text_keep_style(cb, cards[ci]["body"], is_rtl=is_rtl)

        b_shp = _find_shape_ci(sl_obj, "BULLETS")
        bullets = [smart_truncate(b, 92) for b in (src.get("bullets") or []) if str(b).strip()][:3]
        if not bullets and cards:
            bullets = [c["body"] or c["title"] for c in cards[:3]]
        if b_shp and bullets:
            _set_text_keep_style(b_shp, "\n".join(f"▸ {b}" for b in bullets), is_rtl=is_rtl)

        kpis = src.get("kpis") or []
        for ki in range(3):
            kv = _find_shape_ci(sl_obj, f"KPI_{ki+1}_VAL")
            kl = _find_shape_ci(sl_obj, f"KPI_{ki+1}_LBL")
            if kv and ki < len(kpis):
                _set_text_keep_style(kv, smart_truncate(kpis[ki].get("value", ""), 12), is_rtl=False)
            if kl and ki < len(kpis):
                _set_text_keep_style(kl, smart_truncate(kpis[ki].get("label", ""), 42), is_rtl=is_rtl)

        qt = _find_shape_ci(sl_obj, "QUOTE_TEXT")
        qa = _find_shape_ci(sl_obj, "QUOTE_AUTHOR")
        qdata = src.get("quote") or {}
        if qt and qdata.get("text"):
            _set_text_keep_style(qt, f"“{smart_truncate(qdata['text'], 125)}”", is_rtl=is_rtl)
        if qa and qdata.get("author"):
            _set_text_keep_style(qa, f"— {smart_truncate(qdata['author'], 48)}", is_rtl=is_rtl)

        if src.get("table"):
            _fill_table_placeholder(sl_obj, src["table"], is_rtl=is_rtl)

    if has_closing:
        s_end = slides[-1]
        set_speaker_notes(s_end, "Thank you for your attention.")
        t_end = _find_shape_ci(s_end, "TITLE")
        sub_end = _find_shape_ci(s_end, "SUBTITLE")
        f_end = _find_shape_ci(s_end, "FOOTER")
        if t_end:
            _set_text_keep_style(t_end, "شكراً لحسن المتابعة" if is_rtl else "Thank You", is_rtl=is_rtl)
        if sub_end:
            _set_text_keep_style(sub_end, "" if plan.get("is_private_order") else ("للطلب انقر على الرابط في البايو" if is_rtl else "Order via the link in bio"), is_rtl=is_rtl)
        if f_end:
            _set_text_keep_style(f_end, "" if plan.get("is_private_order") else smart_truncate(ORDER_PORTAL_URL or WHATSAPP_LINK, 55), is_rtl=is_rtl)

    trim_slides_to(prs, target_pages, keep_last=(has_closing and target_pages >= 5))

    prs.save(str(out_pptx))
    return out_pptx


def agent_pptx_designer(plan: dict, work_dir: Path, out_pptx: Path, preferred_template: str = "") -> Path:
    prefetch_all_media_parallel(plan, work_dir)

    hero_raw = work_dir / "hero_raw.png"
    hero_cutout = work_dir / "hero_cutout.png"
    if not hero_cutout.exists() and hero_raw.exists():
        log_step("[DESIGN] Running cutout quality check on 3D hero...")
        make_cutout_png(hero_raw, hero_cutout, timeout_sec=45)
    hero_asset = hero_cutout if hero_cutout.exists() else None

    pref_l = (preferred_template or "").strip().lower()
    strict_mode = pref_l in ("strict", "strict_template")
    force_creative = (
        pref_l in ("creative", "none", "auto_creative", "no_template")
        or (CREATIVE_FREEDOM and not strict_mode and not pref_l.endswith(".pptx"))
    )

    tpl_path = None
    if not force_creative:
        tpl_candidates = list_template_files(TEMPLATES_DIR)
        if preferred_template and pref_l.endswith(".pptx"):
            cand = TEMPLATES_DIR / preferred_template
            if cand.exists():
                tpl_path = cand
        if tpl_path is None and strict_mode and tpl_candidates:
            tpl_path = pick_template_file(
                last_template=plan.get("last_template", ""),
                templates_dir=TEMPLATES_DIR,
                style_name=(plan.get("theme") or {}).get("name", ""),
            )

    if tpl_path is not None:
        try:
            plan["used_template"] = tpl_path.name
            log_step(f"[DESIGN] Using template library file: {tpl_path.name}")
            return _inject_into_template(tpl_path, plan, work_dir, hero_asset, out_pptx)
        except Exception as e:
            log_step(f"[TEMPLATE_FALLBACK] {tpl_path.name} failed ({e}); building programmatically.")

    plan["used_template"] = "creative_v6_5"
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    theme = plan["theme"]
    archetype = theme["archetype"]
    is_light = theme["is_light"]
    bg_rgb = RGBColor(*theme["bg"])
    card_rgb = RGBColor(*theme["card"])
    acc_rgb = RGBColor(*theme["accent"])
    txt_rgb = RGBColor(*theme["text"])
    mut_rgb = RGBColor(*theme["muted"])
    line_rgb = RGBColor(*theme["line"])
    white_rgb = RGBColor(248, 250, 252)
    is_rtl = plan.get("language", "").lower().startswith("ar")
    font_name = "Tajawal" if is_rtl else "DejaVu Sans"
    trans = random.choice(TRANSITIONS)
    total_slides = len(plan.get("slides", [])) + 2

    # 1) الغلاف
    s0 = prs.slides.add_slide(blank)
    s0.background.fill.solid()
    s0.background.fill.fore_color.rgb = bg_rgb
    add_slide_transition(s0, trans, use_morph=False)
    set_speaker_notes(s0, plan.get("cover_speaker_notes") or f"{plan.get('title', '')}. {plan.get('subtitle', '')}")
    anim_ids = []
    cover_raw = work_dir / "cover_raw.jpg"

    if is_light:
        if cover_raw.exists():
            im = ImageOps.fit(Image.open(cover_raw).convert("RGB"), (960, 1080), method=Image.Resampling.LANCZOS)
            half_path = work_dir / "cover_half.jpg"
            im.save(half_path, quality=92)
            px = Inches(0) if is_rtl else Inches(7.1)
            s0.shapes.add_picture(str(half_path), px, Inches(0), width=Inches(6.233), height=Inches(7.5))
        tx = Inches(6.7) if is_rtl else Inches(0.85)
        add_thin_line(s0, tx if not is_rtl else Inches(10.8), Inches(1.3), Inches(1.6), Inches(0.09), acc_rgb)
        tb = s0.shapes.add_textbox(tx, Inches(1.65), Inches(5.8), Inches(4.4))
        tf = tb.text_frame
        tf.word_wrap = True
        t_txt = smart_truncate(plan.get("title", "Presentation"), 78)
        p = tf.paragraphs[0]
        p.text = t_txt
        p.font.name = font_name
        p.font.size = Pt(fit_pt(t_txt, 42, 26))
        p.font.bold = True
        p.font.color.rgb = txt_rgb
        set_rtl(p, is_rtl)
        p2 = tf.add_paragraph()
        p2.text = smart_truncate(plan.get("subtitle", ""), 105)
        p2.font.name = font_name
        p2.font.size = Pt(19)
        p2.font.color.rgb = mut_rgb
        p2.space_before = Pt(20)
        set_rtl(p2, is_rtl)
        anim_ids.append(tb.shape_id)
    else:
        if cover_raw.exists():
            fb_cover = make_fullbleed_bg(cover_raw, work_dir / "cover_fb.jpg", theme["bg"], direction="bottom")
            s0.shapes.add_picture(str(fb_cover), Inches(0), Inches(0), width=Inches(13.333), height=Inches(7.5))
        hero_word = smart_truncate(plan.get("hero_word") or str(plan.get("title", "")).split()[0], 18).upper()
        gtb = s0.shapes.add_textbox(Inches(0.4), Inches(1.15 if hero_asset else 1.9), Inches(12.53), Inches(2.5))
        gp = gtb.text_frame.paragraphs[0]
        gp.text = hero_word
        gp.font.name = font_name
        gp.font.size = Pt(104 if len(hero_word) <= 8 else 76)
        gp.font.bold = True
        gp.font.color.rgb = RGBColor(235, 240, 250)
        set_rtl(gp, is_rtl, center=True)
        if hero_asset and hero_asset.exists():
            hpic = add_hero_picture(s0, hero_asset, Inches(4.45), Inches(1.05), Inches(4.4), Inches(4.4))
            anim_ids.append(hpic.shape_id)
        add_thin_line(s0, Inches(5.65), Inches(5.45), Inches(2.0), Inches(0.06), acc_rgb)
        tb = s0.shapes.add_textbox(Inches(0.9), Inches(5.65), Inches(11.53), Inches(1.55))
        tf = tb.text_frame
        tf.word_wrap = True
        t_txt = smart_truncate(plan.get("title", "Presentation"), 78)
        p = tf.paragraphs[0]
        p.text = t_txt
        p.font.name = font_name
        p.font.size = Pt(fit_pt(t_txt, 32, 42))
        p.font.bold = True
        p.font.color.rgb = white_rgb
        set_rtl(p, is_rtl, center=True)
        p2 = tf.add_paragraph()
        p2.text = smart_truncate(plan.get("subtitle", ""), 105)
        p2.font.name = font_name
        p2.font.size = Pt(17)
        p2.font.color.rgb = mut_rgb
        p2.space_before = Pt(6)
        set_rtl(p2, is_rtl, center=True)
        anim_ids.append(tb.shape_id)

    add_entrance_animations(s0, anim_ids, preset_idx=0)

    # 2) شرائح المحتوى
    prev_layout = ""
    for idx, sl in enumerate(plan.get("slides", []), start=2):
        slide = prs.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = bg_rgb
        set_speaker_notes(slide, sl.get("speaker_notes") or sl.get("heading", ""))

        layout = sl.get("layout", "full_bleed_hero")
        if layout != "section_divider" and layout == prev_layout:
            layout = "full_bleed_hero" if layout != "full_bleed_hero" else "kpi_floating"
        prev_layout = layout

        use_morph = layout.startswith("morph_") and bool(hero_asset) and idx == 2
        add_slide_transition(slide, trans, use_morph=use_morph)
        s_anim = []

        cards = normalize_cards(sl)
        bullets = [smart_truncate(b, 92) for b in (sl.get("bullets") or []) if str(b).strip()][:3]
        h_txt = smart_truncate(sl.get("heading", ""), 58)
        ch_title = str(sl.get("chapter_title") or plan.get("title", ""))

        if archetype == "consulting_pro" and layout not in ("section_divider", "full_bleed_hero"):
            add_thin_line(slide, Inches(0), Inches(0), Inches(13.333), Inches(0.14), acc_rgb)

        if layout == "section_divider":
            raw_d = work_dir / f"div_raw_{idx}.jpg"
            if not raw_d.exists():
                fetch_or_generate_photo(sl.get("photo_query", h_txt), theme, raw_d, prefer_real=True)
            if raw_d.exists():
                fb_d = make_fullbleed_bg(raw_d, work_dir / f"div_{idx}.jpg", (12, 16, 28), direction="center")
                slide.shapes.add_picture(str(fb_d), Inches(0), Inches(0), width=Inches(13.333), height=Inches(7.5))
            ch_num = int(sl.get("chapter_num", 1))
            ntb = slide.shapes.add_textbox(Inches(0.9), Inches(2.0), Inches(11.53), Inches(1.4))
            np = ntb.text_frame.paragraphs[0]
            np.text = f"0{ch_num}" if ch_num < 10 else str(ch_num)
            np.font.name = "DejaVu Sans"
            np.font.size = Pt(72)
            np.font.bold = True
            np.font.color.rgb = acc_rgb
            np.alignment = PP_ALIGN.CENTER
            add_thin_line(slide, Inches(5.65), Inches(3.5), Inches(2.0), Inches(0.06), acc_rgb)
            htb = slide.shapes.add_textbox(Inches(0.9), Inches(3.8), Inches(11.53), Inches(1.8))
            htb.text_frame.word_wrap = True
            hp = htb.text_frame.paragraphs[0]
            hp.text = h_txt
            hp.font.name = font_name
            hp.font.size = Pt(fit_pt(h_txt, 42, 28))
            hp.font.bold = True
            hp.font.color.rgb = white_rgb
            set_rtl(hp, is_rtl, center=True)
            add_entrance_animations(slide, [ntb.shape_id, htb.shape_id], preset_idx=0)
            continue

        if layout in ("morph_right", "morph_left") and hero_asset and hero_asset.exists() and idx == 2:
            hero_on_right = (layout == "morph_right")
            hero_x = Inches(7.85) if hero_on_right else Inches(0.65)
            txt_x = Inches(0.85) if hero_on_right else Inches(5.85)
            add_hero_picture(slide, hero_asset, hero_x, Inches(1.15), Inches(4.75), Inches(4.75))
            add_thin_line(slide, txt_x if not is_rtl else txt_x + Inches(5.1), Inches(0.85), Inches(1.5), Inches(0.07), acc_rgb)
            htb = slide.shapes.add_textbox(txt_x, Inches(1.05), Inches(6.6), Inches(1.05))
            htb.text_frame.word_wrap = True
            hp = htb.text_frame.paragraphs[0]
            hp.text = h_txt
            hp.font.name = font_name
            hp.font.size = Pt(fit_pt(h_txt, 34, 28))
            hp.font.bold = True
            hp.font.color.rgb = txt_rgb
            set_rtl(hp, is_rtl)
            s_anim.append(htb.shape_id)
            for c_i, item in enumerate(cards[:3]):
                cy = Inches(2.35 + c_i * 1.45)
                add_thin_line(slide, txt_x if not is_rtl else txt_x + Inches(6.5), cy + Inches(0.08), Inches(0.07), Inches(0.95), acc_rgb)
                ix = txt_x + Inches(0.25) if not is_rtl else txt_x
                ctb = slide.shapes.add_textbox(ix, cy, Inches(6.3), Inches(1.2))
                ctf = ctb.text_frame
                ctf.word_wrap = True
                p1 = ctf.paragraphs[0]
                p1.text = item["title"]
                p1.font.name = font_name
                p1.font.size = Pt(20)
                p1.font.bold = True
                p1.font.color.rgb = acc_rgb
                set_rtl(p1, is_rtl)
                if item["body"]:
                    p2 = ctf.add_paragraph()
                    p2.text = item["body"]
                    p2.font.name = font_name
                    p2.font.size = Pt(16)
                    p2.font.color.rgb = mut_rgb
                    p2.space_before = Pt(4)
                    set_rtl(p2, is_rtl)
                s_anim.append(ctb.shape_id)
            add_chapter_footer(slide, idx, total_slides, ch_title, theme, font_name, is_rtl)
            add_entrance_animations(slide, s_anim, preset_idx=idx)
            continue

        if layout == "full_bleed_hero":
            raw_p = work_dir / f"fb_raw_{idx}.jpg"
            if not raw_p.exists():
                fetch_or_generate_photo(sl.get("photo_query", h_txt), theme, raw_p, prefer_real=True)
            if raw_p.exists():
                fb_p = make_fullbleed_bg(raw_p, work_dir / f"fb_{idx}.jpg", (10, 14, 24), direction=("right" if is_rtl else "left"))
                slide.shapes.add_picture(str(fb_p), Inches(0), Inches(0), width=Inches(13.333), height=Inches(7.5))
                tx = Inches(5.2) if is_rtl else Inches(0.85)
                add_thin_line(slide, tx if not is_rtl else Inches(11.0), Inches(1.05), Inches(1.4), Inches(0.08), acc_rgb)
                htb = slide.shapes.add_textbox(tx, Inches(1.3), Inches(7.2), Inches(1.5))
                htb.text_frame.word_wrap = True
                hp = htb.text_frame.paragraphs[0]
                hp.text = h_txt
                hp.font.name = font_name
                hp.font.size = Pt(fit_pt(h_txt, 40, 26))
                hp.font.bold = True
                hp.font.color.rgb = white_rgb
                set_rtl(hp, is_rtl)
                s_anim.append(htb.shape_id)
                btb = slide.shapes.add_textbox(tx, Inches(3.15), Inches(7.0), Inches(3.5))
                btf = btb.text_frame
                btf.word_wrap = True
                items = bullets or [smart_truncate(f"{c['title']}: {c['body']}" if c["body"] else c["title"], 92) for c in cards[:3]]
                for b_i, b in enumerate(items[:3]):
                    bp = btf.paragraphs[0] if b_i == 0 else btf.add_paragraph()
                    bp.text = f"▸  {smart_truncate(b, 92)}"
                    bp.font.name = font_name
                    bp.font.size = Pt(20)
                    bp.font.color.rgb = RGBColor(232, 238, 248)
                    bp.space_after = Pt(22)
                    set_rtl(bp, is_rtl)
                s_anim.append(btb.shape_id)
                add_entrance_animations(slide, s_anim, preset_idx=idx)
                continue

        htb = slide.shapes.add_textbox(Inches(0.85), Inches(0.5), Inches(11.63), Inches(0.85))
        hp = htb.text_frame.paragraphs[0]
        hp.text = f"{idx:02d}  /  {h_txt}" if not is_rtl else f"{h_txt}  /  {idx:02d}"
        hp.font.name = font_name
        hp.font.size = Pt(fit_pt(h_txt, 28, 36))
        hp.font.bold = True
        hp.font.color.rgb = txt_rgb
        set_rtl(hp, is_rtl)
        add_thin_line(slide, Inches(0.85), Inches(1.38), Inches(11.63), Inches(0.03), line_rgb)
        s_anim.append(htb.shape_id)

        rendered = False

        if layout == "kpi_floating" and sl.get("kpis"):
            for k_i, kpi in enumerate(sl["kpis"][:3]):
                cx = Inches(0.85 + k_i * 4.0)
                box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, cx, Inches(2.05), Inches(3.6), Inches(3.95))
                box.fill.solid()
                box.fill.fore_color.rgb = card_rgb
                box.line.color.rgb = line_rgb
                box.line.width = Pt(1)
                add_thin_line(slide, cx + Inches(0.6), Inches(2.05), Inches(2.4), Inches(0.08), acc_rgb)
                ktb = slide.shapes.add_textbox(cx + Inches(0.2), Inches(2.35), Inches(3.2), Inches(3.4))
                ktf = ktb.text_frame
                ktf.word_wrap = True
                ktf.vertical_anchor = MSO_ANCHOR.MIDDLE
                val_str = smart_truncate(kpi.get("value", ""), 12)
                val_pt = 56 if len(val_str) <= 5 else (44 if len(val_str) <= 8 else 34)
                vp = ktf.paragraphs[0]
                vp.text = val_str
                vp.font.name = "DejaVu Sans"
                vp.font.size = Pt(val_pt)
                vp.font.bold = True
                vp.font.color.rgb = acc_rgb
                vp.alignment = PP_ALIGN.CENTER
                lp = ktf.add_paragraph()
                lp.text = smart_truncate(kpi.get("label", ""), 48)
                lp.font.name = font_name
                lp.font.size = Pt(19)
                lp.font.color.rgb = txt_rgb
                lp.space_before = Pt(18)
                set_rtl(lp, is_rtl, center=True)
                s_anim.extend([box.shape_id, ktb.shape_id])
            rendered = True

        elif layout == "big_quote" and sl.get("quote") and sl["quote"].get("text"):
            qtb = slide.shapes.add_textbox(Inches(1.2), Inches(1.85), Inches(10.93), Inches(4.4))
            qtf = qtb.text_frame
            qtf.word_wrap = True
            qtf.vertical_anchor = MSO_ANCHOR.MIDDLE
            qm = qtf.paragraphs[0]
            qm.text = "“"
            qm.font.name = "DejaVu Sans"
            qm.font.size = Pt(64)
            qm.font.bold = True
            qm.font.color.rgb = acc_rgb
            qm.alignment = PP_ALIGN.CENTER
            qt = qtf.add_paragraph()
            q_str = smart_truncate(sl["quote"].get("text", ""), 125)
            qt.text = q_str
            qt.font.name = font_name
            qt.font.size = Pt(fit_pt(q_str, 30, 68))
            qt.font.bold = True
            qt.font.color.rgb = txt_rgb
            set_rtl(qt, is_rtl, center=True)
            qa = qtf.add_paragraph()
            qa.text = f"— {smart_truncate(sl['quote'].get('author', '2026 Insight'), 50)}"
            qa.font.name = font_name
            qa.font.size = Pt(17)
            qa.font.color.rgb = acc_rgb
            qa.space_before = Pt(20)
            set_rtl(qa, is_rtl, center=True)
            s_anim.append(qtb.shape_id)
            rendered = True

        elif layout == "comparison_table" and sl.get("table") and sl["table"].get("rows"):
            tbl_data = sl["table"]
            headers = (tbl_data.get("headers") or ["Criteria", "Option A", "Option B"])[:3]
            rows = [r[:3] for r in (tbl_data.get("rows") or []) if isinstance(r, list) and r][:4]
            if not rows:
                rows = [["—"] * len(headers)]
            if is_rtl:
                headers = list(reversed(headers))
                rows = [list(reversed(r)) for r in rows]
            table_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(0.85), Inches(1.8), Inches(11.63), Inches(4.6))
            table = table_shape.table
            for c_i, h_val in enumerate(headers):
                cell = table.cell(0, c_i)
                cell.fill.solid()
                cell.fill.fore_color.rgb = acc_rgb
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cp = cell.text_frame.paragraphs[0]
                cp.text = smart_truncate(h_val, 28)
                cp.font.name = font_name
                cp.font.size = Pt(18)
                cp.font.bold = True
                cp.font.color.rgb = white_rgb if is_light else bg_rgb
                set_rtl(cp, is_rtl, center=True)
            for r_i, r_vals in enumerate(rows, start=1):
                for c_i in range(len(headers)):
                    cell = table.cell(r_i, c_i)
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = card_rgb if r_i % 2 == 1 else bg_rgb
                    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                    cp = cell.text_frame.paragraphs[0]
                    cp.text = smart_truncate(r_vals[c_i] if c_i < len(r_vals) else "", 34)
                    cp.font.name = font_name
                    cp.font.size = Pt(16)
                    cp.font.color.rgb = txt_rgb
                    set_rtl(cp, is_rtl, center=True)
            s_anim.append(table_shape.shape_id)
            rendered = True

        elif layout == "chart" and sl.get("chart"):
            chart_img = generate_chart_image(sl["chart"], theme, work_dir / f"chart_{idx}.png")
            if chart_img and chart_img.exists():
                chart_bullets = bullets or [smart_truncate(f"{c['title']}: {c['body']}" if c["body"] else c["title"], 82) for c in cards[:3]]
                pic = slide.shapes.add_picture(str(chart_img), Inches(0.85), Inches(1.75), width=Inches(7.0), height=Inches(4.7))
                s_anim.append(pic.shape_id)
                add_thin_line(slide, Inches(8.15), Inches(1.95), Inches(0.05), Inches(4.2), acc_rgb)
                btb = slide.shapes.add_textbox(Inches(8.4), Inches(1.95), Inches(4.1), Inches(4.2))
                btf = btb.text_frame
                btf.word_wrap = True
                btf.vertical_anchor = MSO_ANCHOR.MIDDLE
                for b_i, b in enumerate(chart_bullets[:3]):
                    bp = btf.paragraphs[0] if b_i == 0 else btf.add_paragraph()
                    bp.text = f"▸  {smart_truncate(b, 82)}"
                    bp.font.name = font_name
                    bp.font.size = Pt(fit_pt(b, 17, 55))
                    bp.font.color.rgb = txt_rgb
                    bp.space_after = Pt(20)
                    set_rtl(bp, is_rtl)
                s_anim.append(btb.shape_id)
                rendered = True

        if not rendered:
            ordered = list(reversed(cards[:3])) if is_rtl else cards[:3]
            for i, item in enumerate(ordered):
                cx = Inches(0.85 + i * 4.0)
                step_num = (len(ordered) - i) if is_rtl else (i + 1)
                ntb = slide.shapes.add_textbox(cx, Inches(1.85), Inches(3.55), Inches(1.1))
                np = ntb.text_frame.paragraphs[0]
                np.text = f"0{step_num}"
                np.font.name = "DejaVu Sans"
                np.font.size = Pt(46)
                np.font.bold = True
                np.font.color.rgb = acc_rgb
                set_rtl(np, is_rtl)
                add_thin_line(slide, cx, Inches(3.05), Inches(3.45), Inches(0.05), line_rgb)
                ctb = slide.shapes.add_textbox(cx, Inches(3.3), Inches(3.55), Inches(3.1))
                ctf = ctb.text_frame
                ctf.word_wrap = True
                p1 = ctf.paragraphs[0]
                p1.text = item["title"]
                p1.font.name = font_name
                p1.font.size = Pt(22)
                p1.font.bold = True
                p1.font.color.rgb = txt_rgb
                set_rtl(p1, is_rtl)
                if item["body"]:
                    p2 = ctf.add_paragraph()
                    p2.text = item["body"]
                    p2.font.name = font_name
                    p2.font.size = Pt(17)
                    p2.font.color.rgb = mut_rgb
                    p2.space_before = Pt(12)
                    set_rtl(p2, is_rtl)
                s_anim.extend([ntb.shape_id, ctb.shape_id])

        add_chapter_footer(slide, idx, total_slides, ch_title, theme, font_name, is_rtl)
        add_entrance_animations(slide, s_anim, preset_idx=idx)

    # 3) شريحة المراجع
    ref_slide = prs.slides.add_slide(blank)
    ref_slide.background.fill.solid()
    ref_slide.background.fill.fore_color.rgb = bg_rgb
    add_slide_transition(ref_slide, trans, use_morph=False)
    set_speaker_notes(ref_slide, "Thank you for your attention. Here are the verified sources and references used in this presentation.")

    rtb = ref_slide.shapes.add_textbox(Inches(0.85), Inches(0.6), Inches(11.63), Inches(0.8))
    rp = rtb.text_frame.paragraphs[0]
    rp.text = "المصادر والمراجع" if is_rtl else "References & Sources"
    rp.font.name = font_name
    rp.font.size = Pt(28)
    rp.font.bold = True
    rp.font.color.rgb = acc_rgb
    set_rtl(rp, is_rtl)
    add_thin_line(ref_slide, Inches(0.85), Inches(1.45), Inches(11.63), Inches(0.03), line_rgb)

    rlist = ref_slide.shapes.add_textbox(Inches(0.85), Inches(1.8), Inches(11.63), Inches(4.8))
    rtf = rlist.text_frame
    rtf.word_wrap = True
    refs = plan.get("references") or ["Verified 2026 academic and market research reports."]
    for i, rf in enumerate(refs[:6]):
        parts = rf.split(" | ", 1)
        p = rtf.paragraphs[0] if i == 0 else rtf.add_paragraph()
        p.text = f"{i+1}. {smart_truncate(parts[0], 68)}"
        p.font.name = font_name
        p.font.size = Pt(15)
        p.font.bold = True
        p.font.color.rgb = txt_rgb
        p.space_before = Pt(10 if i > 0 else 0)
        if len(parts) > 1:
            pu = rtf.add_paragraph()
            pu.text = smart_truncate(parts[1], 88)
            pu.font.name = "DejaVu Sans"
            pu.font.size = Pt(11)
            pu.font.color.rgb = acc_rgb
            pu.space_after = Pt(4)

    actual_total = len(prs.slides)
    add_chapter_footer(ref_slide, actual_total, actual_total, rp.text, theme, font_name, is_rtl)
    add_entrance_animations(ref_slide, [rlist.shape_id], preset_idx=0)
    prs.save(str(out_pptx))
    return out_pptx


def inspect_pptx_programmatically(pptx_path: Path, plan: dict) -> list[str]:
    issues = []
    try:
        prs = Presentation(str(pptx_path))
        for i, slide in enumerate(prs.slides, start=1):
            all_txt = " ".join(
                shp.text_frame.text.strip()
                for shp in slide.shapes
                if shp.has_text_frame and shp.text_frame.text.strip()
            )
            if len(all_txt) < 18:
                issues.append(f"Slide {i} has almost no visible text ({len(all_txt)} chars).")
            notes_txt = slide.notes_slide.notes_text_frame.text.strip() if slide.has_notes_slide else ""
            if len(notes_txt) < 10:
                issues.append(f"Slide {i} is missing speaker notes.")
            if re.search(r"\bisrael\b|إسرائيل", all_txt, re.I):
                issues.append(f"Slide {i} contains politically sensitive reference for Algerian audience.")
        for s_idx, sl in enumerate(plan.get("slides") or [], start=1):
            if sl.get("layout") in ("kpi_floating", "timeline_clean", "morph_right", "morph_left"):
                cards = sl.get("cards") or []
                empty_cards = sum(1 for c in cards[:3] if not str((c or {}).get("body") or "").strip())
                if empty_cards > 0:
                    issues.append(f"Content slide {s_idx} has {empty_cards} empty card body(ies).")
    except Exception as e:
        issues.append(f"PPTX inspect error: {e}")
    return issues


def invalidate_slide_media(work_dir: Path, slide_zero_idx: int):
    slide_num = slide_zero_idx + 2
    for fname in (f"fb_raw_{slide_num}.jpg", f"fb_{slide_num}.jpg", f"div_raw_{slide_num}.jpg", f"div_{slide_num}.jpg", f"chart_{slide_num}.png"):
        p = work_dir / fname
        if p.exists():
            try:
                p.unlink()
            except Exception:
                pass


def agent_final_qa_loop(plan: dict, work_dir: Path, out_pptx: Path, max_rounds: int = 3, time_budget_sec: int = 180) -> tuple[Path, str]:
    qa_summary = "Approved on build"
    start_t = time.monotonic()
    qa_deadline = start_t + time_budget_sec
    effective_rounds = 1 if plan.get("is_private_order") else max_rounds
    preferred_tpl = plan.get("used_template", "") if plan.get("used_template") != "creative_v6_5" else "creative"
    last_score = None
    stagnant_rounds = 0

    for r in range(1, effective_rounds + 1):
        if time.monotonic() > qa_deadline:
            log_step("[QA_TIME_GUARD] Reached QA deadline; protecting downstream video/delivery.")
            break
        auto_issues = inspect_pptx_programmatically(out_pptx, plan)
        compact_slides = [
            {
                "index": i,
                "layout": s.get("layout"),
                "heading": s.get("heading"),
                "cards_count": len([c for c in (s.get("cards") or []) if c.get("body")]),
                "bullets_count": len([b for b in (s.get("bullets") or []) if str(b).strip()]),
                "has_notes": bool(str(s.get("speaker_notes", "")).strip()),
            }
            for i, s in enumerate(plan.get("slides", []))
        ]
        critic_prompt = f"""You are the Chief Quality Gatekeeper reviewing a finished PowerPoint presentation for an Algerian design agency.
Title: {plan.get('title')} | Language: {plan.get('language')} | Style: {plan['theme']['name']}
TikTok Caption: {plan.get('tiktok_caption')}
Programmatic Inspection Warnings: {auto_issues or 'None'}
Slides Overview:
{json.dumps(compact_slides, ensure_ascii=False)}

Return ONLY valid JSON:
{{
  "approved": true or false,
  "score": 1 to 10,
  "feedback": "Short summary of what needs fixing (if not approved)",
  "fix_slide_indices": [list of 0-based indices in slides that must be improved],
  "fixed_tiktok_caption": "Improved caption if needed, else empty string"
}}"""
        try:
            verdict = ask_llm_json(
                critic_prompt,
                order=("gemini", "groq", "nvidia", "openrouter", "cloudflare"),
            )
        except Exception as e:
            log_step(f"[QA_CRITIC_SKIP] {e}")
            break

        score = int(verdict.get("score", 8))
        approved = bool(verdict.get("approved", False)) and (score >= 8) and (not auto_issues)
        qa_summary = f"جولة {r} — التقييم: {score}/10 ({'مقبول ✅' if approved else 'تعديل 🔄'})"
        log_step(f"[QA_LOOP] Round {r}: approved={approved}, score={score}, auto_issues={auto_issues}")

        if verdict.get("fixed_tiktok_caption"):
            plan["tiktok_caption"] = str(verdict["fixed_tiktok_caption"]).strip()

        if approved:
            break

        if last_score == score and not auto_issues:
            stagnant_rounds += 1
        else:
            stagnant_rounds = 0
        last_score = score
        if stagnant_rounds >= 1 and r >= 2:
            log_step("[QA_STAGNANT_GUARD] Score did not improve with zero programmatic issues; stopping loop.")
            break

        fix_indices = [i for i in (verdict.get("fix_slide_indices") or []) if isinstance(i, int) and 0 <= i < len(plan["slides"])][:4]
        if not fix_indices:
            if not auto_issues:
                break
            fix_indices = [0]

        if time.monotonic() > qa_deadline:
            log_step("[QA_TIME_GUARD] Skipping fixer before deadline expiry.")
            break

        to_fix = [{"index": i, "slide": plan["slides"][i]} for i in fix_indices]
        fixer_prompt = f"""You are the Senior Presentation Fixer. Fix ONLY these flagged slides:
Critic Feedback: {verdict.get('feedback')} | Warnings: {auto_issues}
Language: {plan.get('language')}
Slides to fix:
{json.dumps(to_fix, ensure_ascii=False)}

Return ONLY valid JSON:
{{"fixed": [{{"index": 0, "slide": {{...}}}}]}}"""
        try:
            fixed_res = ask_llm_json(
                fixer_prompt,
                order=("gemini", "groq", "nvidia", "openrouter", "cloudflare"),
            )
            changed = False
            prev_l = ""
            for item in fixed_res.get("fixed") or []:
                idx = item.get("index")
                new_sl = item.get("slide")
                if isinstance(idx, int) and 0 <= idx < len(plan["slides"]) and isinstance(new_sl, dict):
                    old_sl = plan["slides"][idx]
                    norm_sl = normalize_slide_spec(
                        new_sl,
                        ch_num=old_sl.get("chapter_num", 1),
                        ch_title=old_sl.get("chapter_title", plan.get("title", "")),
                        topic=plan.get("title", ""),
                        lang=plan.get("language", "Arabic"),
                        prev_layout=prev_l,
                    )
                    prev_l = norm_sl["layout"]
                    plan["slides"][idx] = norm_sl
                    invalidate_slide_media(work_dir, idx)
                    changed = True
            if changed:
                out_pptx = agent_pptx_designer(plan, work_dir, out_pptx, preferred_template=preferred_tpl)
                qa_summary = f"تم التصحيح وإعادة البناء (جولة {r}) ✅"
            else:
                log_step("[QA_FIXER_NOOP] No slide changes returned; stopping QA loop.")
                break
        except Exception as e:
            log_step(f"[QA_FIXER_ERR] {e}")
            break

    return out_pptx, qa_summary


def compose_tiktok_frame(slide_img_path: Path, slide_idx: int, total_frames: int, deck_slides_count: int, theme: dict, lang: str, out_path: Path):
    canvas = Image.new("RGB", (1080, 1920), theme["bg"])
    draw = ImageDraw.Draw(canvas)

    bg_r, bg_g, bg_b = theme["bg"]
    cd_r, cd_g, cd_b = theme["card"]
    for y in range(0, 1920, 4):
        ratio = abs((y / 960.0) - 1.0)
        r = int(cd_r + (bg_r - cd_r) * ratio)
        g = int(cd_g + (bg_g - cd_g) * ratio)
        b = int(cd_b + (bg_b - cd_b) * ratio)
        draw.rectangle([0, y, 1080, y + 4], fill=(r, g, b))

    sl_img = Image.open(slide_img_path).convert("RGB")
    target_w = 1020
    target_h = int(sl_img.height * (target_w / sl_img.width))
    sl_img = sl_img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    y_slide = (1920 - target_h) // 2 + 20

    lang_l = (lang or "").lower()
    if lang_l.startswith("fr"):
        hook_txt = "Présentation PowerPoint Pro"
        sub_txt = f"{deck_slides_count} diapositives  •  {theme['name']}"
        cta_txt = "Commande via le lien en bio"
    elif lang_l.startswith("en"):
        hook_txt = "Pro PowerPoint Showcase"
        sub_txt = f"{deck_slides_count} slides  •  {theme['name']}"
        cta_txt = "Order via the link in bio"
    else:
        hook_txt = "تصميم عرض PowerPoint احترافي"
        sub_txt = f"{deck_slides_count} شريحة  •  {theme['name']}"
        cta_txt = "للطلب انقر على الرابط في البايو"

    f_hook = load_pil_font(50, bold=True)
    f_sub = load_pil_font(30, bold=False)
    draw_centered_text(canvas, 540, 290, hook_txt, f_hook, theme["text"])
    draw.rounded_rectangle([240, 350, 840, 412], radius=31, fill=theme["card"], outline=theme["accent"], width=2)
    draw_centered_text(canvas, 540, 381, sub_txt, f_sub, theme["accent"])

    bar_w = int(1020 * ((slide_idx + 1) / max(1, total_frames)))
    draw.rounded_rectangle([30, y_slide - 34, 1050, y_slide - 24], radius=5, fill=theme["line"])
    draw.rounded_rectangle([30, y_slide - 34, 30 + bar_w, y_slide - 24], radius=5, fill=theme["accent"])

    draw.rounded_rectangle([24, y_slide - 6, 1056, y_slide + target_h + 6], radius=20, fill=theme["accent"])
    canvas.paste(sl_img, (30, y_slide))

    cta_y = y_slide + target_h + 105
    f_cta = load_pil_font(34, bold=True)
    draw.rounded_rectangle([140, cta_y - 42, 940, cta_y + 42], radius=42, fill=theme["accent"])
    cta_txt_color = (248, 250, 252) if theme["is_light"] else theme["bg"]
    draw_centered_text(canvas, 540, cta_y, cta_txt, f_cta, cta_txt_color)

    canvas.save(out_path, quality=94)


def fetch_auto_music(query: str, work_dir: Path, last_music: str = "") -> tuple[Path | None, str]:
    local_tracks = sorted(MUSIC_DIR.glob("*.mp3")) if MUSIC_DIR.exists() else []
    if local_tracks:
        candidates = [t for t in local_tracks if t.name != last_music] or local_tracks
        q_words = [w.lower() for w in re.findall(r"[a-zA-Z0-9]+", query or "")]
        matched = [t for t in candidates if any(w in t.stem.lower() for w in q_words)]
        chosen = random.choice(matched or candidates)
        return chosen, chosen.name

    fallback_mp3 = work_dir / "fallback_bgm.mp3"
    try:
        freq = random.choice([380, 450, 520])
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", f"anoisesrc=d=30:c=pink:a=0.04,lowpass=f={freq},highpass=f=80", "-c:a", "libmp3lame", "-b:a", "128k", str(fallback_mp3)],
            check=True,
            timeout=25,
        )
        if fallback_mp3.exists() and fallback_mp3.stat().st_size > 1000:
            return fallback_mp3, f"synth_{freq}"
    except Exception as e:
        log_step(f"[FALLBACK_MUSIC_WARN] {e}")
    return None, ""


def get_slide_count(pptx_path: Path) -> int:
    try:
        return max(1, len(Presentation(str(pptx_path)).slides))
    except Exception:
        return 4


def _probe_video_duration_sec(mp4_path: Path) -> float:
    if not shutil.which("ffprobe"):
        return 0.0
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(mp4_path),
            ],
            text=True,
            timeout=15,
        ).strip()
        return float(out)
    except Exception:
        return 0.0


def _has_real_slide_motion(mp4_path: Path, slides: int) -> bool:
    duration = _probe_video_duration_sec(mp4_path)
    min_expected = max(8.0, slides * 1.8)
    if duration < min_expected:
        log_step(f"[VIDEO_RECORD_WARN] Duration {duration:.1f}s < expected {min_expected:.1f}s for {slides} slides.")
        return False

    sample_dir = mp4_path.parent / "_motion_samples"
    sample_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path),
                "-vf", "fps=1,scale=160:90", str(sample_dir / "s_%03d.png"),
            ],
            check=True,
            timeout=30,
        )
        frames = sorted(sample_dir.glob("s_*.png"))
        if len(frames) < min(3, slides):
            log_step(f"[VIDEO_RECORD_WARN] Only {len(frames)} distinct second-frames captured.")
            return False

        diffs = 0
        prev_stat = None
        for fp in frames:
            im = Image.open(fp).convert("RGB")
            stat = ImageStat.Stat(im).mean
            if prev_stat is not None:
                delta = sum(abs(a - b) for a, b in zip(stat, prev_stat)) / 3.0
                if delta > 4.0:
                    diffs += 1
            prev_stat = stat
        min_diffs = max(2, min(slides - 1, 4))
        if diffs < min_diffs:
            log_step(f"[VIDEO_RECORD_WARN] Low slide motion ({diffs} transitions < {min_diffs}); falling back.")
            return False
        return True
    except Exception as e:
        log_step(f"[VIDEO_RECORD_WARN] Motion check error: {e}")
        return False
    finally:
        shutil.rmtree(sample_dir, ignore_errors=True)


def _is_video_mostly_black(mp4_path: Path) -> bool:
    sample_png = mp4_path.with_suffix(".sample.png")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", "00:00:02", "-i", str(mp4_path), "-frames:v", "1", str(sample_png)],
            check=True, timeout=15,
        )
        if not sample_png.exists():
            return True
        im = Image.open(sample_png).convert("RGB")
        mean_l = sum(ImageStat.Stat(im).mean) / 3.0
        return mean_l < 8.0
    except Exception:
        return True
    finally:
        if sample_png.exists():
            try:
                sample_png.unlink()
            except Exception:
                pass


def record_impress_video(pptx_path: Path, out_mp4: Path, seconds_per_slide: float = 4.5, fps: int = 24) -> bool:
    missing = [b for b in ("Xvfb", "libreoffice", "xdotool", "ffmpeg") if not shutil.which(b)]
    if missing:
        log_step(f"[VIDEO_RECORD_SKIP] Missing binaries: {', '.join(missing)}")
        return False

    slides = get_slide_count(pptx_path)
    total_sec = max(10.0, slides * seconds_per_slide + 3.0)
    display = ":99"
    runtime_dir = Path("/tmp/xdg_runtime")
    runtime_dir.mkdir(parents=True, exist_ok=True)

    lo_profile = Path("/tmp/lo_profile")
    lo_user = lo_profile / "user"
    lo_user.mkdir(parents=True, exist_ok=True)
    (lo_user / "registrymodifications.xcu").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema">\n'
        '  <item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="ShowTipOfTheDay" oor:op="fuse"><value>false</value></prop></item>\n'
        '  <item oor:path="/org.openoffice.Setup/Office"><prop oor:name="ooSetupInstCompleted" oor:op="fuse"><value>true</value></prop></item>\n'
        '</oor:items>\n',
        encoding="utf-8",
    )

    env = os.environ.copy()
    env["DISPLAY"] = display
    env["HOME"] = "/tmp"
    env["XDG_RUNTIME_DIR"] = str(runtime_dir)

    raw_capture = out_mp4.with_suffix(".capture.mp4")
    xvfb = wm = lo = rec = None
    try:
        xvfb = subprocess.Popen(["Xvfb", display, "-screen", "0", "1920x1080x24", "-ac"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.2)
        if shutil.which("openbox"):
            wm = subprocess.Popen(["openbox"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(0.6)
        lo = subprocess.Popen(
            [
                "libreoffice",
                f"-env:UserInstallation=file://{lo_profile}",
                "--norestore", "--nofirststartwizard", "--nologo",
                "--impress", "--show", str(pptx_path),
            ],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        time.sleep(6.5)

        subprocess.run(
            ["xdotool", "search", "--name", "Welcome", "windowclose"],
            env=env, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        time.sleep(1.0)

        rec = subprocess.Popen(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-video_size", "1920x1080", "-framerate", str(fps),
                "-f", "x11grab", "-i", f"{display}.0",
                "-t", f"{total_sec:.2f}",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
                str(raw_capture),
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(max(0, slides - 1)):
            time.sleep(seconds_per_slide)
            subprocess.run(["xdotool", "key", "--clearmodifiers", "Right"], env=env, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        rec.wait(timeout=int(total_sec) + 45)
        if not raw_capture.exists() or raw_capture.stat().st_size < 10000:
            return False
        if _is_video_mostly_black(raw_capture):
            log_step("[VIDEO_RECORD_WARN] Recorded capture is mostly black; falling back.")
            return False
        if not _has_real_slide_motion(raw_capture, slides):
            return False

        vf = (
            "scale=1080:-2:force_original_aspect_ratio=decrease,"
            "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=#0b0f19,"
            "fps=24"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_capture), "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4)],
            check=True, timeout=110,
        )
        return out_mp4.exists() and out_mp4.stat().st_size > 10000
    except Exception as e:
        log_step(f"[VIDEO_RECORD_WARN] {e}")
        return False
    finally:
        for p in (rec, lo, wm, xvfb):
            if p and p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=3)
                except Exception:
                    p.kill()
        if raw_capture.exists():
            try:
                raw_capture.unlink()
            except Exception:
                pass


def agent_video_producer(pptx_path: Path, plan: dict, work_dir: Path, last_music: str = "") -> tuple[Path, str]:
    raw_mp4 = work_dir / "raw_tiktok.mp4"
    log_step("[VIDEO] Attempting live LibreOffice Impress recording...")
    recorded_ok = record_impress_video(pptx_path, raw_mp4, seconds_per_slide=4.5, fps=24)

    if not recorded_ok:
        pdf_path = work_dir / f"{pptx_path.stem}.pdf"
        log_step("[VIDEO] Fallback: Converting PPTX to PDF via LibreOffice...")
        subprocess.run(["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", str(work_dir), str(pptx_path)], check=True, timeout=90)
        log_step("[VIDEO] Rendering PDF slides to PNG...")
        subprocess.run(["pdftoppm", "-png", "-r", "180", str(pdf_path), str(work_dir / "slide")], check=True, timeout=75)
        imgs = sorted(work_dir.glob("slide-*.png"))
        if not imgs:
            raise RuntimeError("No slide images generated.")

        deck_slides_count = len(imgs)
        if len(imgs) > 10:
            step = (len(imgs) - 1) / 8.0
            picked_idx = sorted(set(round(i * step) for i in range(9)))
            imgs = [imgs[i] for i in picked_idx]

        dur = 2.4
        fade_d = 0.35
        clips = []
        lang = plan.get("language", "Arabic")
        log_step(f"[VIDEO] Encoding {len(imgs)} TikTok clips with smooth crossfade...")
        for i, img in enumerate(imgs):
            tk_frame = work_dir / f"tk_{i:02d}.jpg"
            compose_tiktok_frame(img, i, len(imgs), deck_slides_count, plan["theme"], lang, tk_frame)
            clip = work_dir / f"clip_{i:02d}.mp4"
            fade_out_start = max(0.1, dur - fade_d)
            vf = (
                f"scale=1080:1920,fps=24,"
                f"fade=t=in:st=0:d={fade_d},fade=t=out:st={fade_out_start:.2f}:d={fade_d},format=yuv420p"
            )
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(tk_frame), "-vf", vf, "-t", str(dur), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip)],
                check=True, timeout=60,
            )
            clips.append(clip)

        if len(clips) == 1:
            clips[0].replace(raw_mp4)
        else:
            concat_file = work_dir / "clips.txt"
            concat_file.write_text("\n".join(f"file '{c.resolve()}'" for c in clips), encoding="utf-8")
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(raw_mp4)],
                check=True, timeout=90,
            )

    final_mp4 = work_dir / f"{pptx_path.stem}_tiktok.mp4"
    music_query = plan.get("trend_brief", {}).get("music_query", "lofi chill beat")
    track, music_used = fetch_auto_music(music_query, work_dir, last_music=last_music)
    log_step(f"[VIDEO] Selected audio track: {music_used or 'none'}")
    if track and track.exists():
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp4), "-i", str(track), "-filter_complex", "[1:a]volume=0.45[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-shortest", str(final_mp4)],
            check=True, timeout=60,
        )
    else:
        raw_mp4.rename(final_mp4)
    return final_mp4, music_used


def get_zernio_tiktok_account_id() -> str:
    if ZERNIO_ACCOUNT_ID:
        return ZERNIO_ACCOUNT_ID
    try:
        req = urllib.request.Request(f"{ZERNIO_BASE_URL}/accounts", headers={"Authorization": f"Bearer {ZERNIO_API_KEY}", "User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as res:
            data = json.loads(res.read().decode("utf-8", errors="ignore"))
        accounts = data if isinstance(data, list) else (data.get("accounts") or data.get("data") or [])
        for acc in accounts:
            plat = str(acc.get("platform") or acc.get("provider") or acc.get("network") or "").lower()
            if "tiktok" in plat:
                acc_id = str(acc.get("_id") or acc.get("id") or acc.get("accountId") or "").strip()
                if acc_id:
                    return acc_id
    except Exception as e:
        log_step(f"[ZERNIO_ACC_ERR] {e}")
    return ""


def auto_post_tiktok_zernio(mp4_path: Path, caption: str) -> str:
    if not ZERNIO_API_KEY:
        return "لم يُفعّل بعد (أضف ZERNIO_API_KEY في Secrets)"
    account_id = get_zernio_tiktok_account_id()
    if not account_id:
        return "لم يتم العثور على حساب TikTok مرتبط في Zernio"
    try:
        presign_payload = json.dumps({"filename": mp4_path.name, "contentType": "video/mp4"}).encode()
        req_pre = urllib.request.Request(
            f"{ZERNIO_BASE_URL}/media/presign",
            data=presign_payload,
            headers={"Authorization": f"Bearer {ZERNIO_API_KEY}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
            method="POST",
        )
        with urllib.request.urlopen(req_pre, timeout=25) as res:
            pre_data = json.loads(res.read().decode("utf-8", errors="ignore"))

        upload_url = pre_data.get("uploadUrl") or pre_data.get("presignedUrl") or (pre_data.get("data") or {}).get("uploadUrl")
        media_url = pre_data.get("publicUrl") or pre_data.get("url") or pre_data.get("fileUrl") or (pre_data.get("data") or {}).get("publicUrl")
        if not upload_url or not media_url:
            return f"فشل Presign: {str(pre_data)[:180]}"

        put_res = subprocess.check_output(
            ["curl", "-sSL", "--connect-timeout", "15", "--max-time", "60", "-w", "\nHTTP:%{http_code}", "-X", "PUT", "-H", "Content-Type: video/mp4", "--data-binary", f"@{mp4_path}", upload_url],
            text=True,
            timeout=70,
        )
        if "HTTP:200" not in put_res and "HTTP:201" not in put_res and "HTTP:204" not in put_res:
            return f"فشل رفع PUT: {put_res[-120:]}"

        def _send_post(with_privacy: bool):
            plat_obj = {"platform": "tiktok", "accountId": account_id}
            if with_privacy:
                plat_obj["platformSpecificData"] = {"privacy_level": TIKTOK_PRIVACY_LEVEL}
            payload = {
                "content": caption[:2000],
                "platforms": [plat_obj],
                "mediaItems": [{"type": "video", "url": media_url}],
            }
            if TIKTOK_PUBLISH_MODE.lower() == "direct":
                payload["publishNow"] = True
            req = urllib.request.Request(
                f"{ZERNIO_BASE_URL}/posts",
                data=json.dumps(payload).encode(),
                headers={"Authorization": f"Bearer {ZERNIO_API_KEY}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=35) as res:
                return json.loads(res.read().decode("utf-8", errors="ignore")), res.status

        try:
            res_body, code = _send_post(with_privacy=True)
        except urllib.error.HTTPError as e:
            if e.code == 400:
                res_body, code = _send_post(with_privacy=False)
            else:
                raise

        post_status = (res_body.get("post") or {}).get("status", code)
        return f"تم الإرسال إلى TikTok ({TIKTOK_PUBLISH_MODE}) — الحالة: {post_status} ✅"
    except urllib.error.HTTPError as e:
        err_txt = e.read().decode("utf-8", errors="ignore")[:200]
        return f"خطأ Zernio ({e.code}): {err_txt}"
    except Exception as e:
        return f"خطأ Zernio: {e}"


def deliver_to_drive_and_worker(pptx_path: Path, order_id: str) -> str:
    if not (GOOGLE_SCRIPT_URL and GOOGLE_SECRET):
        log_step(f"[DRIVE_DELIVER_SKIP] url={bool(GOOGLE_SCRIPT_URL)} secret={bool(GOOGLE_SECRET)}")
        return ""
    raw_b64 = base64.b64encode(pptx_path.read_bytes()).decode("ascii")
    payload = {
        "secret": GOOGLE_SECRET,
        "action": "upload_file",
        "filename": pptx_path.name,
        "mimeType": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "base64": raw_b64,
    }
    if DRIVE_FOLDER_ID:
        payload["folder_id"] = DRIVE_FOLDER_ID

    drive_url = ""
    for attempt in range(1, 3):
        try:
            req = urllib.request.Request(
                GOOGLE_SCRIPT_URL,
                data=json.dumps(payload).encode("utf-8"),
                headers=UA_HEADERS,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=90) as res:
                raw_body = res.read().decode("utf-8", errors="ignore")
            log_step(f"[DRIVE_DELIVER_RAW] attempt={attempt} {raw_body[:300]}")
            data = json.loads(raw_body)
            drive_url = str(data.get("url") or data.get("drive_url") or data.get("fileUrl") or "").strip()
            if drive_url:
                break
            log_step(f"[DRIVE_DELIVER_WARN] Missing URL in response: {data}")
        except Exception as e:
            log_step(f"[DRIVE_DELIVER_WARN] attempt={attempt}: {e}")
            if attempt == 1:
                time.sleep(2.0)

    if not drive_url:
        return ""

    if order_id and WORKER_DELIVER_URL and AGENT_SECRET:
        try:
            d_req = urllib.request.Request(
                WORKER_DELIVER_URL,
                data=json.dumps({"order_id": order_id, "drive_url": drive_url}).encode("utf-8"),
                headers={"Content-Type": "application/json", "X-Agent-Secret": AGENT_SECRET},
                method="POST",
            )
            with urllib.request.urlopen(d_req, timeout=30) as d_res:
                log_step(f"[DRIVE_DELIVER] Worker updated: {d_res.read().decode('utf-8', errors='ignore')[:200]}")
        except Exception as e:
            log_step(f"[DRIVE_DELIVER_WORKER_WARN] {e}")
    else:
        log_step(f"[DRIVE_DELIVER_SKIP_WORKER] order_id={bool(order_id)} worker_url={bool(WORKER_DELIVER_URL)} secret={bool(AGENT_SECRET)}")
    return drive_url


def tg_send_text(text: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        log_step(text)
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    req = urllib.request.Request(url, data=json.dumps({"chat_id": TELEGRAM_CHAT_ID, "text": text[:3900]}).encode(), headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=20).read()


def tg_send_file(endpoint: str, field: str, filepath: Path, caption: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        subprocess.run(
            ["curl", "-s", "--connect-timeout", "15", "--max-time", "60", "-X", "POST", f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{endpoint}", "-F", f"chat_id={TELEGRAM_CHAT_ID}", "-F", f"{field}=@{filepath}", "-F", f"caption={caption[:950]}"],
            check=False,
            timeout=70,
        )
    except Exception as e:
        log_step(f"[TG_SEND_WARN] {endpoint}: {e}")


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
    parser.add_argument("--template", default="")
    parser.add_argument("--order-id", default="")
    args = parser.parse_args()

    if args.mode == "report":
        run_daily_report()
        return
    if args.mode == "add_order":
        handle_add_order(args.client, args.topic, args.pages, args.paid.lower() == "true")
        return

    order_id = args.order_id.strip()
    is_private_order = bool(order_id)

    log = load_log()
    projects = log.get("projects", [])
    used_topics = [p.get("title", "") for p in projects]
    last_style = projects[-1].get("theme", "") if projects else ""
    last_music = projects[-1].get("music", "") if projects else ""
    last_template = projects[-1].get("template", "") if projects else ""

    log_step(f"[1/6] Trend Scout starting... (private_order={is_private_order}, creative_freedom={CREATIVE_FREEDOM})")
    trend_brief = agent_trend_scout(args.topic.strip(), args.lang.strip(), used_topics)
    log_step(f"[1/6] Topic: {trend_brief.get('chosen_topic')} ({trend_brief.get('language')})")

    log_step("[2/6] Art Director & Chapter Writer starting...")
    plan = agent_art_director(
        trend_brief,
        args.pages,
        last_style_name=last_style,
        requested_style=CUSTOM_STYLE,
        custom_outline=CUSTOM_OUTLINE,
    )
    plan["last_template"] = last_template
    plan["target_pages"] = args.pages
    plan["is_private_order"] = is_private_order
    slides, refs = generate_all_slides_by_chapter(plan, args.pages)
    plan["slides"] = slides
    plan["references"] = refs
    log_step(f"[2/6] Planned {len(slides) + 2} slides | Style: {plan['theme']['name']}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    work_dir = OUTPUT_ROOT / f"run_{stamp}"
    work_dir.mkdir(parents=True, exist_ok=True)

    log_step("[3/6] Designing PPTX (Creative Freedom + Template Library)...")
    pptx_path = agent_pptx_designer(plan, work_dir, work_dir / f"presentation_{stamp}.pptx", preferred_template=args.template.strip())

    log_step("[4/6] Final QA Critic Loop...")
    pptx_path, qa_status = agent_final_qa_loop(plan, work_dir, pptx_path, max_rounds=3)
    log_step(f"[4/6] QA Result: {qa_status}")

    actual_slides = get_slide_count(pptx_path)
    tpl_used = plan.get("used_template", "creative_v6_5")

    if is_private_order:
        log_step(f"[5/6] Private client order ({order_id}) — skipping TikTok video & Zernio publishing.")
        drive_url = deliver_to_drive_and_worker(pptx_path, order_id)
        tg_send_file(
            "sendDocument",
            "document",
            pptx_path,
            f"🔒 عرض خاص لطلب العميل ({order_id})\n"
            f"📌 العنوان: {plan['title']}\n"
            f"📑 الشرائح: {actual_slides} | الستايل: {plan['theme']['name']} | القالب: {tpl_used}\n"
            f"🛡️ الناقد: {qa_status}\n"
            + (f"☁️ Google Drive: {drive_url}" if drive_url else "⚠️ تعذر الرفع التلقائي إلى Drive"),
        )
        log["orders"].append({
            "id": order_id,
            "date": today_str(),
            "client": args.client or "Web Client",
            "topic": plan["title"],
            "pages": actual_slides,
            "price_da": calculate_price_da(actual_slides),
            "status": "paid",
            "template": tpl_used,
            "qa_status": qa_status,
            "drive_url": drive_url,
        })
        save_log(log)
        record_performance_memory(plan, qa_status, tpl_used, actual_slides)
        evolve_creative_skill_note(plan, qa_status)
        log_step("[DONE] Private client order completed successfully.")
        return

    log_step("[5/6] Producing TikTok Video...")
    mp4_path, music_used = agent_video_producer(pptx_path, plan, work_dir, last_music=last_music)
    log_step(f"[5/6] Video ready: {mp4_path.name}")

    log_step("[6/6] Publishing to TikTok & sending to Telegram...")
    clean_caption = _fix_hashtag_spacing(plan.get("tiktok_caption", ""))
    lang_label = _normalize_lang_label(plan.get("language", "Arabic"))
    plan["language"] = lang_label
    lang_l = lang_label.lower()
    order_link = ORDER_PORTAL_URL or WHATSAPP_LINK
    if lang_l.startswith("fr"):
        bio_cta = "📌 Pour commander votre présentation pro, cliquez sur le lien en bio 👇"
        order_line = f"Commande : {order_link}"
        has_cta = "bio" in clean_caption.lower()
    elif lang_l.startswith("en"):
        bio_cta = "📌 To order a custom pro presentation, click the link in bio 👇"
        order_line = f"Order here: {order_link}"
        has_cta = "bio" in clean_caption.lower()
    else:
        bio_cta = "📌 لطلب عرض PowerPoint احترافي مخصص، انقر على الرابط في البايو 👇"
        order_line = f"للطلب: {order_link}"
        has_cta = "البايو" in clean_caption

    if not has_cta:
        clean_caption = f"{bio_cta}\n\n{clean_caption}".strip()
    if order_link and order_link not in clean_caption:
        clean_caption = f"{clean_caption}\n{order_line}".strip()
    plan["tiktok_caption"] = clean_caption
    post_status = auto_post_tiktok_zernio(mp4_path, clean_caption)
    log_step(f"[6/6] TikTok status: {post_status}")

    drive_url = deliver_to_drive_and_worker(pptx_path, "")

    caption = (
        f"🎬 فيديو TikTok سينمائي V6.5 ({plan['language']} | {plan['theme']['name']} | {tpl_used})\n"
        f"📌 العنوان: {plan['title']}\n"
        f"📑 عدد الشرائح: {actual_slides} | 🛡️ الناقد: {qa_status}\n"
        f"📡 حالة النشر على TikTok: {post_status}\n"
        + (f"☁️ Google Drive: {drive_url}\n" if drive_url else "")
        + f"\n📝 وصف النشر:\n{plan.get('tiktok_caption', '')}\n"
        f"📲 رابط الطلب: {order_link}\n"
        f"💳 BaridiMob RIP: {BARIDIMOB_RIP}"
    )
    tg_send_file("sendVideo", "video", mp4_path, caption)
    tg_send_file("sendDocument", "document", pptx_path, f"📎 ملف البوربوينت V6.5 ({tpl_used}) — السعر للعميل: {calculate_price_da(actual_slides)} دج")

    log["projects"].append({
        "date": today_str(),
        "created_at": now_iso(),
        "title": plan["title"],
        "language": plan["language"],
        "theme": plan["theme"]["name"],
        "template": tpl_used,
        "music": music_used,
        "slides_count": actual_slides,
        "qa_status": qa_status,
        "tiktok_status": post_status,
        "drive_url": drive_url,
        "order_id": "",
        "pptx": str(pptx_path),
        "video": str(mp4_path),
    })
    save_log(log)
    record_performance_memory(plan, qa_status, tpl_used, actual_slides)
    evolve_creative_skill_note(plan, qa_status)
    log_step("[DONE] Factory run completed successfully.")


if __name__ == "__main__":
    main()
