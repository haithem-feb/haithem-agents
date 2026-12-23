from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE

Path("assets").mkdir(parents=True, exist_ok=True)
prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
blank = prs.slide_layouts[6]

def add_box(slide, name, x, y, w, h, text="", size=24, bold=False, color=(248, 250, 252)):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = RGBColor(*color)
    return tb

# شريحة 0: الغلاف
s0 = prs.slides.add_slide(blank)
s0.background.fill.solid()
s0.background.fill.fore_color.rgb = RGBColor(10, 14, 26)
add_box(s0, "TITLE", 0.85, 1.8, 7.5, 1.6, "TITLE", 44, True)
add_box(s0, "SUBTITLE", 0.85, 3.6, 7.5, 1.2, "SUBTITLE", 22, False, (148, 163, 184))
pic = s0.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(8.6), Inches(1.4), Inches(3.9), Inches(4.5))
pic.name = "HERO_IMG"

# شريحة 1: 3 بطاقات
s1 = prs.slides.add_slide(blank)
s1.background.fill.solid()
s1.background.fill.fore_color.rgb = RGBColor(10, 14, 26)
add_box(s1, "TITLE", 0.85, 0.5, 11.6, 0.9, "HEADING", 32, True)
for i in range(1, 4):
    x = 0.85 + (i - 1) * 4.0
    add_box(s1, f"CARD_{i}_TITLE", x, 2.0, 3.6, 0.8, f"CARD {i}", 22, True, (56, 189, 248))
    add_box(s1, f"CARD_{i}_BODY", x, 3.0, 3.6, 2.8, "BODY", 18, False)
add_box(s1, "FOOTER", 0.85, 6.95, 11.6, 0.4, "FOOTER", 12, False, (148, 163, 184))

# شريحة 2: رسم بياني + نقاط
s2 = prs.slides.add_slide(blank)
s2.background.fill.solid()
s2.background.fill.fore_color.rgb = RGBColor(10, 14, 26)
add_box(s2, "TITLE", 0.85, 0.5, 11.6, 0.9, "CHART", 32, True)
ch = s2.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.85), Inches(1.75), Inches(7.0), Inches(4.7))
ch.name = "CHART_IMG"
add_box(s2, "BULLETS", 8.3, 1.9, 4.2, 4.3, "BULLETS", 18, False)
add_box(s2, "FOOTER", 0.85, 6.95, 11.6, 0.4, "FOOTER", 12, False, (148, 163, 184))

# شريحة 3: مراجع
s3 = prs.slides.add_slide(blank)
s3.background.fill.solid()
s3.background.fill.fore_color.rgb = RGBColor(10, 14, 26)
add_box(s3, "TITLE", 0.85, 0.5, 11.6, 0.9, "REFERENCES", 32, True, (56, 189, 248))
add_box(s3, "BULLETS", 0.85, 1.7, 11.6, 4.8, "REFS", 16, False)
add_box(s3, "FOOTER", 0.85, 6.95, 11.6, 0.4, "FOOTER", 12, False, (148, 163, 184))

prs.save("assets/template.pptx")
print("Saved assets/template.pptx")
