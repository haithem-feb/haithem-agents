import os
import re
import json
import math
import base64
import random
import textwrap
import argparse
import subprocess
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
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
WHATSAPP_LINK = os.getenv("WHATSAPP_LINK", "الرابط في البايو").strip()

BARIDIMOB_RIP = "00799999002910315844"
OUTPUT_ROOT = Path("pptx_studio")
LOG_FILE = OUTPUT_ROOT / "studio_log.json"

THEMES = [
    {"name": "Dark Tech", "bg": (15, 23, 42), "card": (30, 41, 59), "accent": (56, 189, 248), "text": (241, 245, 249), "muted": (148, 163, 184)},
    {"name": "Emerald Modern", "bg": (6, 78, 59), "card": (4, 120, 87), "accent": (52, 211, 153), "text": (236, 253, 245), "muted": (167, 243, 208)},
    {"name": "Royal Academic", "bg": (248, 250, 252), "card": (226, 232, 240), "accent": (30, 64, 175), "text": (15, 23, 42), "muted": (71, 85, 105)},
    {"name": "Midnight Violet", "bg": (24, 24, 58), "card": (49, 46, 129), "accent": (244, 114, 182), "text": (255, 255, 255), "muted": (199, 210, 254)},
]

TRANSITIONS = ["fade", "push", "wipe", "cover"]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def calculate_price_da(pages: int) -> int:
    if pages <= 10:
        return 1000
    return 1000 + math.ceil((pages - 10) / 5) * 200


def shape_ar(text: str) -> str:
    if re.search(r"[\u0600-\u06FF]", str(text)):
        return get_display(arabic_reshaper.reshape(str(text)))
    return str(text)


def find_font(bold: bool = True) -> str:
    patterns = ["Amiri-Bold.ttf", "DejaVuSans-Bold.ttf"] if bold else ["Amiri-Regular.ttf", "DejaVuSans.ttf"]
    for pat in patterns:
        found = list(Path("/usr/share/fonts").rglob(pat))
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
    start = txt.find("{")
    end = txt.rfind("}")
    if start != -1 and end != -1 and end > start:
        txt = txt[start:end + 1]
    return json.loads(txt)


# ================= البحث الحقيقي (Tavily) =================
def tavily_research(query: str) -> tuple[str, list[str]]:
    if not TAVILY_API_KEY or not query:
        return "No live web search available.", []
    payload = {"api_key": TAVILY_API_KEY, "query": query, "search_depth": "basic", "max_results": 4, "include_answer": True}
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
        for r in data.get("results", [])[:4]:
            facts.append(f"- {r.get('title')}: {str(r.get('content', ''))[:260]}")
            if r.get("url"):
                refs.append(f"{r.get('title', 'Source')[:60]} — {r['url']}")
        return "\n".join(facts)[:2200], refs
    except Exception as e:
        print(f"[TAVILY_WARN] {e}")
        return "Web search unavailable.", []


# ================= استدعاء النماذج والصور =================
def ask_llm_json(prompt: str) -> dict:
    ua = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }
    errors = []

    # 1) Gemini (مع مهلة أطول ومحاولة إضافية)
    if GEMINI_API_KEY:
        model_name = "models/gemini-2.5-flash"
        try:
            list_req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}",
                headers={"User-Agent": ua["User-Agent"]},
            )
            with urllib.request.urlopen(list_req, timeout=25) as r:
                models = json.loads(r.read().decode()).get("models", [])
            picked = next(
                (
                    m["name"] for m in models
                    if "generateContent" in (m.get("supportedGenerationMethods") or [])
                    and re.search(r"flash", m.get("name", ""), re.I)
                    and not re.search(r"tts|image|audio|embedding|live", m.get("name", ""), re.I)
                ),
                model_name,
            )
            model_name = picked
        except Exception:
            pass

        for attempt in range(2):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={GEMINI_API_KEY}"
                payload = {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.6, "responseMimeType": "application/json"},
                }
                req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=ua)
                with urllib.request.urlopen(req, timeout=90) as res:
                    data = json.loads(res.read().decode())
                raw = data["candidates"][0]["content"]["parts"][0]["text"]
                return parse_json_safe(raw)
            except Exception as e:
                msg = f"GEMINI({model_name})#{attempt+1}: {e}"
                print(f"[GEMINI_FALLBACK] {msg}")
                errors.append(msg)

    # 2) Groq (اكتشاف نموذج شغال من /models ثم الاستدعاء)
    if GROQ_API_KEY:
        groq_model = "llama-3.3-70b-versatile"
        try:
            g_req = urllib.request.Request(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}", "User-Agent": ua["User-Agent"]},
            )
            with urllib.request.urlopen(g_req, timeout=20) as r:
                g_ids = [m.get("id", "") for m in json.loads(r.read().decode()).get("data", []) if m.get("id")]
            picked_g = next((m for m in g_ids if re.search(r"llama-3\.3|llama-4|qwen|deepseek", m, re.I) and not re.search(r"guard|whisper|tts", m, re.I)), None)
            if picked_g:
                groq_model = picked_g
        except Exception:
            pass

        try:
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = dict(ua, Authorization=f"Bearer {GROQ_API_KEY}")
            payload = {
                "model": groq_model,
                "messages": [{"role": "user", "content": prompt + "\nReturn ONLY valid JSON."}],
                "temperature": 0.6,
            }
            req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers)
            with urllib.request.urlopen(req, timeout=75) as res:
                data = json.loads(res.read().decode())
            raw = data["choices"][0]["message"]["content"]
            return parse_json_safe(raw)
        except Exception as e:
            msg = f"GROQ({groq_model}): {e}"
            print(f"[GROQ_FALLBACK] {msg}")
            errors.append(msg)

    # 3) Cloudflare AI (احتياطي ثالث)
    if CF_API_TOKEN and CF_ACCOUNT_ID:
        try:
            url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/v1/chat/completions"
            headers = dict(ua, Authorization=f"Bearer {CF_API_TOKEN}")
            payload = {
                "model": "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
                "messages": [{"role": "user", "content": prompt + "\nReturn ONLY valid JSON."}],
                "temperature": 0.6,
            }
            req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers)
            with urllib.request.urlopen(req, timeout=75) as res:
                data = json.loads(res.read().decode())
            raw = data["choices"][0]["message"]["content"]
            return parse_json_safe(raw)
        except Exception as e:
            msg = f"CF_AI: {e}"
            print(f"[CF_FALLBACK] {msg}")
            errors.append(msg)

    raise RuntimeError("All LLM providers failed: " + " | ".join(errors))


def generate_cf_image(prompt: str, out_path: Path) -> Path | None:
    if not (CF_API_TOKEN and CF_ACCOUNT_ID and prompt):
        return None
    headers = {"Authorization": f"Bearer {CF_API_TOKEN}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    for model in ("@cf/black-forest-labs/flux-1-schnell", "@cf/stabilityai/stable-diffusion-xl-base-1.0"):
        url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/{model}"
        req = urllib.request.Request(url, data=json.dumps({"prompt": prompt[:400]}).encode(), headers=headers, method="POST")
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

        fig, ax = plt.subplots(figsize=(6.5, 4.0), dpi=150)
        fig.patch.set_facecolor(bg_hex)
        ax.set_facecolor(bg_hex)
        shaped_labels = [shape_ar(str(lb)[:14]) for lb in labels[:5]]
        num_vals = [float(v) for v in values[:5]]

        bars = ax.bar(shaped_labels, num_vals, color=acc_hex, width=0.55)
        ax.tick_params(colors=txt_hex, labelsize=10)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("bottom", "left"):
            ax.spines[spine].set_color(txt_hex)
        ax.set_title(shape_ar(str(chart_data.get("title", ""))[:40]), color=txt_hex, fontsize=12, pad=10)
        for bar, val in zip(bars, num_vals):
            ax.text(bar.get_x() + bar.get_width() / 2, val, f"{val:g}", ha="center", va="bottom", color=txt_hex, fontsize=10, fontweight="bold")
        plt.tight_layout()
        plt.savefig(out_path, facecolor=bg_hex)
        plt.close(fig)
        return out_path
    except Exception as e:
        print(f"[CHART_ERR] {e}")
        return None


# ================= الوكيل 1: Creative Director + Researcher =================
def agent_creative_director(custom_topic: str, custom_lang: str, pages: int, used_topics: list[str]) -> dict:
    lang = custom_lang or random.choice(["Arabic", "French", "English"])
    theme = random.choice(THEMES)
    avoid = ", ".join(used_topics[-10:]) or "None"

    search_query = custom_topic or f"trending university research topic 2026 {lang} statistics"
    research_facts, refs = tavily_research(search_query)

    content_slides_count = max(3, pages - 2)
    topic_rule = f"Use this exact topic: {custom_topic}" if custom_topic else f"Pick a fresh, high-demand university research or business topic in {lang}. Avoid: {avoid}."

    prompt = f"""You are the Creative Director of a premium PowerPoint agency in Algeria.
{topic_rule}
Language: {lang}
Verified Web Research Facts (use real numbers from here when possible; never invent fake statistics):
{research_facts}

STRICT LENGTH RULES (to prevent text overflow):
- Every slide heading: MAX 7 words.
- Every bullet point: MAX 12 words.
- Max 3 bullets per slide.

Return strictly valid JSON:
{{
  "title": "Main title in {lang} (max 8 words)",
  "subtitle": "Short subtitle in {lang} (max 12 words)",
  "language": "{lang}",
  "video_hook": "Short 5-word Arabic hook for top of TikTok video, e.g. 'عندك بحث جامعي غدوة؟'",
  "cover_image_prompt": "Clean modern minimal editorial illustration in English, no text, high resolution",
  "voiceover_script": "Short 18-second spoken TikTok script in Arabic starting with the hook, showcasing this presentation, stating 1000 DA for 10 slides, and directing to WhatsApp link in bio.",
  "tiktok_caption": "Catchy TikTok caption in Arabic mentioning 1000 DA for 10 slides (+200 DA per 5 extra slides) and WhatsApp link in bio, with 4 hashtags",
  "slides": [
    {{
      "layout": "image_split | kpi_cards | chart | bullets",
      "heading": "Max 7 words",
      "bullets": ["max 12 words", "max 12 words", "max 12 words"],
      "image_prompt": "English visual prompt (only if layout is image_split)",
      "kpis": [{{"value": "85%", "label": "3 words"}}, {{"value": "3x", "label": "3 words"}}, {{"value": "2026", "label": "3 words"}}],
      "chart": {{"title": "Short title", "labels": ["A", "B", "C", "D"], "values": [25, 45, 70, 90]}}
    }}
  ]
}}
Generate exactly {content_slides_count} content slides inside "slides". Include at least 1 'image_split', 1 'kpi_cards', and 1 'chart'."""
    plan = ask_llm_json(prompt)
    plan["theme"] = theme
    plan["references"] = refs
    return plan


# ================= الوكيل 2: Visual PPTX Designer =================
def add_slide_transition(slide, transition_name: str):
    xml = f'<p:transition {nsdecls("p")} spd="med"><p:{transition_name}/></p:transition>'
    slide._element.append(parse_xml(xml))


def set_rtl(paragraph, is_rtl: bool):
    if is_rtl:
        pPr = paragraph._p.get_or_add_pPr()
        pPr.set("rtl", "1")
        paragraph.alignment = PP_ALIGN.RIGHT
    else:
        paragraph.alignment = PP_ALIGN.LEFT


def fit_font_size(text: str, base_pt: int, max_chars: int) -> int:
    if len(text) > max_chars * 1.4:
        return max(13, base_pt - 5)
    if len(text) > max_chars:
        return max(14, base_pt - 3)
    return base_pt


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
    is_rtl = plan.get("language", "").lower().startswith("ar")
    font_name = "Amiri" if is_rtl else "DejaVu Sans"
    trans = random.choice(TRANSITIONS)

    # 1) شريحة الغلاف
    s0 = prs.slides.add_slide(blank)
    s0.background.fill.solid()
    s0.background.fill.fore_color.rgb = bg_rgb
    add_slide_transition(s0, trans)

    cover_img = generate_cf_image(plan.get("cover_image_prompt", ""), work_dir / "cover.png")
    if cover_img and cover_img.exists():
        img_x = Inches(0.6) if is_rtl else Inches(7.2)
        s0.shapes.add_picture(str(cover_img), img_x, Inches(1.1), width=Inches(5.5), height=Inches(5.3))
        txt_x, txt_w = (Inches(6.5), Inches(6.1)) if is_rtl else (Inches(0.8), Inches(6.1))
    else:
        txt_x, txt_w = Inches(1.0), Inches(11.3)

    tb = s0.shapes.add_textbox(txt_x, Inches(2.0), txt_w, Inches(3.4))
    tf = tb.text_frame
    tf.word_wrap = True
    title_txt = str(plan.get("title", "Presentation"))[:90]
    p = tf.paragraphs[0]
    p.text = title_txt
    p.font.name = font_name
    p.font.size = Pt(fit_font_size(title_txt, 38, 40))
    p.font.bold = True
    p.font.color.rgb = txt_rgb
    set_rtl(p, is_rtl)

    p2 = tf.add_paragraph()
    p2.text = str(plan.get("subtitle", ""))[:120]
    p2.font.name = font_name
    p2.font.size = Pt(19)
    p2.font.color.rgb = acc_rgb
    p2.space_before = Pt(14)
    set_rtl(p2, is_rtl)

    # 2) شرائح المحتوى
    img_budget = 2
    for idx, sl in enumerate(plan.get("slides", []), start=2):
        slide = prs.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = bg_rgb
        add_slide_transition(slide, trans)

        head_txt = f"{idx:02d}  |  {str(sl.get('heading', ''))[:65]}"
        htb = slide.shapes.add_textbox(Inches(0.8), Inches(0.45), Inches(11.7), Inches(0.8))
        hp = htb.text_frame.paragraphs[0]
        hp.text = head_txt
        hp.font.name = font_name
        hp.font.size = Pt(fit_font_size(head_txt, 26, 45))
        hp.font.bold = True
        hp.font.color.rgb = txt_rgb
        set_rtl(hp, is_rtl)

        line = slide.shapes.add_shape(1, Inches(0.8), Inches(1.35), Inches(11.7), Inches(0.05))
        line.fill.solid()
        line.fill.fore_color.rgb = acc_rgb
        line.line.fill.background()

        layout = sl.get("layout", "bullets")
        bullets = [str(b)[:110] for b in (sl.get("bullets") or [])[:3]]

        if layout == "kpi_cards" and sl.get("kpis"):
            for k_i, kpi in enumerate(sl["kpis"][:3]):
                cx = Inches(0.8 + k_i * 4.05)
                card = slide.shapes.add_shape(1, cx, Inches(2.1), Inches(3.6), Inches(3.2))
                card.fill.solid()
                card.fill.fore_color.rgb = card_rgb
                card.line.color.rgb = acc_rgb

                ktb = slide.shapes.add_textbox(cx + Inches(0.2), Inches(2.4), Inches(3.2), Inches(2.5))
                ktf = ktb.text_frame
                ktf.word_wrap = True
                vp = ktf.paragraphs[0]
                vp.text = str(kpi.get("value", ""))[:12]
                vp.font.name = font_name
                vp.font.size = Pt(38)
                vp.font.bold = True
                vp.font.color.rgb = acc_rgb
                vp.alignment = PP_ALIGN.CENTER

                lp = ktf.add_paragraph()
                lp.text = str(kpi.get("label", ""))[:40]
                lp.font.name = font_name
                lp.font.size = Pt(17)
                lp.font.color.rgb = txt_rgb
                lp.space_before = Pt(10)
                lp.alignment = PP_ALIGN.CENTER

        elif layout == "chart" and sl.get("chart"):
            chart_img = generate_chart_image(sl["chart"], theme, work_dir / f"chart_{idx}.png")
            if chart_img and chart_img.exists():
                slide.shapes.add_picture(str(chart_img), Inches(0.8), Inches(1.7), width=Inches(6.9), height=Inches(4.6))
                btb = slide.shapes.add_textbox(Inches(8.0), Inches(1.9), Inches(4.5), Inches(4.4))
            else:
                btb = slide.shapes.add_textbox(Inches(0.9), Inches(1.8), Inches(11.5), Inches(4.6))
            btf = btb.text_frame
            btf.word_wrap = True
            for b_i, b in enumerate(bullets):
                bp = btf.paragraphs[0] if b_i == 0 else btf.add_paragraph()
                bp.text = f"▪  {b}"
                bp.font.name = font_name
                bp.font.size = Pt(fit_font_size(b, 18, 60))
                bp.font.color.rgb = txt_rgb
                bp.space_after = Pt(14)
                set_rtl(bp, is_rtl)

        elif layout == "image_split" and img_budget > 0:
            img_budget -= 1
            sl_img = generate_cf_image(sl.get("image_prompt", plan.get("title", "")), work_dir / f"slide_{idx}.png")
            if sl_img and sl_img.exists():
                img_x = Inches(0.8) if is_rtl else Inches(7.6)
                txt_x = Inches(6.2) if is_rtl else Inches(0.8)
                slide.shapes.add_picture(str(sl_img), img_x, Inches(1.8), width=Inches(4.9), height=Inches(4.6))
                btb = slide.shapes.add_textbox(txt_x, Inches(1.9), Inches(6.2), Inches(4.6))
            else:
                btb = slide.shapes.add_textbox(Inches(0.9), Inches(1.8), Inches(11.5), Inches(4.6))
            btf = btb.text_frame
            btf.word_wrap = True
            for b_i, b in enumerate(bullets):
                bp = btf.paragraphs[0] if b_i == 0 else btf.add_paragraph()
                bp.text = f"•  {b}"
                bp.font.name = font_name
                bp.font.size = Pt(fit_font_size(b, 20, 65))
                bp.font.color.rgb = txt_rgb
                bp.space_after = Pt(16)
                set_rtl(bp, is_rtl)

        else:
            btb = slide.shapes.add_textbox(Inches(1.0), Inches(1.85), Inches(11.3), Inches(4.7))
            btf = btb.text_frame
            btf.word_wrap = True
            for b_i, b in enumerate(bullets):
                bp = btf.paragraphs[0] if b_i == 0 else btf.add_paragraph()
                bp.text = f"•  {b}"
                bp.font.name = font_name
                bp.font.size = Pt(fit_font_size(b, 21, 75))
                bp.font.color.rgb = txt_rgb
                bp.space_after = Pt(18)
                set_rtl(bp, is_rtl)

    # 3) شريحة المراجع الحقيقية (References)
    ref_slide = prs.slides.add_slide(blank)
    ref_slide.background.fill.solid()
    ref_slide.background.fill.fore_color.rgb = bg_rgb
    add_slide_transition(ref_slide, trans)

    rtb = ref_slide.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(11.7), Inches(0.8))
    rp = rtb.text_frame.paragraphs[0]
    rp.text = "المراجع والمصادر" if is_rtl else "References & Sources"
    rp.font.name = font_name
    rp.font.size = Pt(28)
    rp.font.bold = True
    rp.font.color.rgb = acc_rgb
    set_rtl(rp, is_rtl)

    rlist = ref_slide.shapes.add_textbox(Inches(0.9), Inches(1.7), Inches(11.5), Inches(5.0))
    rtf = rlist.text_frame
    rtf.word_wrap = True
    refs = plan.get("references") or ["Compiled from verified 2026 academic & industry reports."]
    for i, rf in enumerate(refs[:5]):
        p = rtf.paragraphs[0] if i == 0 else rtf.add_paragraph()
        p.text = f"{i+1}. {rf[:115]}"
        p.font.name = "DejaVu Sans"
        p.font.size = Pt(15)
        p.font.color.rgb = txt_rgb
        p.space_after = Pt(12)

    prs.save(str(out_pptx))
    return out_pptx


# ================= الوكيل 3: Video Producer =================
def compose_tiktok_frame(slide_img_path: Path, hook_text: str, theme: dict, out_path: Path):
    canvas = Image.new("RGB", (1080, 1920), theme["bg"])
    draw = ImageDraw.Draw(canvas)

    sl_img = Image.open(slide_img_path).convert("RGB")
    target_w = 1020
    target_h = int(sl_img.height * (target_w / sl_img.width))
    sl_img = sl_img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    y_slide = (1920 - target_h) // 2
    draw.rectangle([24, y_slide - 6, 1056, y_slide + target_h + 6], fill=theme["accent"])
    canvas.paste(sl_img, (30, y_slide))

    font_path = find_font(bold=True)
    f_hook = ImageFont.truetype(font_path, 56) if font_path else ImageFont.load_default()
    f_cta = ImageFont.truetype(font_path, 42) if font_path else ImageFont.load_default()
    f_sub = ImageFont.truetype(font_path, 34) if font_path else ImageFont.load_default()

    hook_lines = textwrap.wrap(hook_text or "عرض بوربوينت احترافي لبحثك الجامعي", width=24)[:2]
    y_top = 240
    for ln in hook_lines:
        shaped = shape_ar(ln)
        bbox = draw.textbbox((0, 0), shaped, font=f_hook)
        w = bbox[2] - bbox[0]
        draw.text(((1080 - w) // 2, y_top), shaped, fill=theme["text"], font=f_hook)
        y_top += 85

    y_box = y_slide + target_h + 90
    draw.rounded_rectangle([90, y_box, 990, y_box + 230], radius=28, fill=theme["card"], outline=theme["accent"], width=4)

    cta1 = shape_ar("1000 دج لـ 10 صفحات (+200 دج / 5 صفحات)")
    b1 = draw.textbbox((0, 0), cta1, font=f_cta)
    draw.text(((1080 - (b1[2] - b1[0])) // 2, y_box + 42), cta1, fill=theme["accent"], font=f_cta)

    cta2 = shape_ar("اطلب عرضك الآن عبر واتساب في البايو")
    b2 = draw.textbbox((0, 0), cta2, font=f_sub)
    draw.text(((1080 - (b2[2] - b2[0])) // 2, y_box + 135), cta2, fill=theme["text"], font=f_sub)

    canvas.save(out_path, quality=92)


def get_audio_duration(audio_path: Path) -> float:
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)],
            text=True,
        ).strip()
        return max(8.0, float(out))
    except Exception:
        return 20.0


def agent_video_producer(pptx_path: Path, plan: dict, work_dir: Path) -> Path:
    pdf_path = work_dir / f"{pptx_path.stem}.pdf"
    subprocess.run(["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", str(work_dir), str(pptx_path)], check=True)
    subprocess.run(["pdftoppm", "-png", "-r", "150", str(pdf_path), str(work_dir / "slide")], check=True)
    imgs = sorted(work_dir.glob("slide-*.png"))
    if not imgs:
        raise RuntimeError("No slide images generated.")

    voice_path = work_dir / "voiceover.mp3"
    voice_script = plan.get("voiceover_script", "").strip()
    has_audio = False
    if voice_script:
        try:
            subprocess.run(["edge-tts", "--voice", "ar-DZ-IsmaelNeural", "--text", voice_script, "--write-media", str(voice_path)], check=True, timeout=45)
            has_audio = voice_path.exists() and voice_path.stat().st_size > 1000
        except Exception as e:
            print(f"[TTS_WARN] {e}")

    total_duration = get_audio_duration(voice_path) if has_audio else (len(imgs) * 2.2)
    per_slide_sec = max(1.6, round(total_duration / len(imgs), 2))

    frames_txt = work_dir / "frames.txt"
    lines = []
    for i, img in enumerate(imgs):
        tk_frame = work_dir / f"tk_{i:02d}.jpg"
        compose_tiktok_frame(img, plan.get("video_hook", ""), plan["theme"], tk_frame)
        lines.append(f"file '{tk_frame.resolve()}'")
        lines.append(f"duration {per_slide_sec}")
    lines.append(f"file '{(work_dir / f'tk_{len(imgs)-1:02d}.jpg').resolve()}'")
    frames_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")

    raw_mp4 = work_dir / "raw_tiktok.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(frames_txt), "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(raw_mp4)],
        check=True,
    )

    final_mp4 = work_dir / f"{pptx_path.stem}_tiktok.mp4"
    if has_audio:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(raw_mp4), "-i", str(voice_path), "-c:v", "copy", "-c:a", "aac", str(final_mp4)],
            check=True,
        )
    else:
        raw_mp4.rename(final_mp4)
    return final_mp4


# ================= تيليغرام وإدارة الطلبات والتقرير =================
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
    tg_send_text(f"🧾 تم تسجيل طلب جديد ({order['id']})\n• العميل: {order['client']}\n• الموضوع: {order['topic']}\n• الصفحات: {pages} | السعر: {price} دج\n• الحالة: {status_ar}\n💳 RIP: `{BARIDIMOB_RIP}`")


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
        f"• إجمالي الطلبات اليوم: {len(today_orders)} (بانتظار التأكيد: {pending_cnt})\n"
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
    used_topics = [p.get("title", "") for p in log.get("projects", [])]

    plan = agent_creative_director(args.topic.strip(), args.lang.strip(), args.pages, used_topics)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    work_dir = OUTPUT_ROOT / f"run_{stamp}"
    work_dir.mkdir(parents=True, exist_ok=True)

    pptx_path = agent_pptx_designer(plan, work_dir, work_dir / f"presentation_{stamp}.pptx")
    mp4_path = agent_video_producer(pptx_path, plan, work_dir)

    caption = (
        f"🎬 فيديو TikTok جاهز ({plan['language']} | {plan['theme']['name']})\n"
        f"📌 العنوان: {plan['title']}\n\n"
        f"📝 نص النشر:\n{plan.get('tiktok_caption', '')}\n"
        f"📲 رابط الطلب: {WHATSAPP_LINK}\n"
        f"💳 BaridiMob RIP: {BARIDIMOB_RIP}"
    )
    tg_send_file("sendVideo", "video", mp4_path, caption)
    tg_send_file("sendDocument", "document", pptx_path, f"📎 ملف البوربوينت ({args.pages} شرائح) — السعر للعميل: {calculate_price_da(args.pages)} دج")

    log["projects"].append({
        "date": today_str(),
        "created_at": now_iso(),
        "title": plan["title"],
        "language": plan["language"],
        "theme": plan["theme"]["name"],
        "pptx": str(pptx_path),
        "video": str(mp4_path),
    })
    save_log(log)


if __name__ == "__main__":
    main()
