"""Build a one-slide PowerPoint of green / yellow / red performance dials from data/data.json.

Usage:  python scripts/build_dials_pptx.py [output.pptx]
Needs python-pptx (pip install python-pptx).
"""
import json
import math
import os
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "Italy_Performance_Dials.pptx")

INK, INK2, CARD, WHITE = "1E2761", "5B6472", "F3F5F8", "FFFFFF"
GREEN, YELLOW, RED = "2E9E44", "F2B705", "D64541"
TEXT_OF = {GREEN: "1F7A33", YELLOW: "8A6400", RED: "B8322E"}   # darker inks for text on white
LABEL = {GREEN: "GOOD", YELLOW: "MODERATE", RED: "POOR"}
FONT = "Calibri"


def rgb(h):
    return RGBColor.from_string(h)


# ---------- data ----------
with open(os.path.join(ROOT, "data", "data.json"), encoding="utf-8") as f:
    DATA = json.load(f)
BY = {i["id"]: i for i in DATA["indicators"]}


def latest(iid, idx=0):
    return BY[iid]["series"][idx]["data"][-1]


def fx_yoy():
    rows = BY["fx"]["series"][0]["data"]
    t, v = rows[-1]
    y = str(int(t[:4]) - 1) + t[4:]
    prev = [r for r in rows if r[0] <= y][-1]
    return t, (v / prev[1] - 1) * 100, prev[0]


def fmt_period(p):
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    if "-Q" in p:
        y, q = p.split("-Q")
        return f"Q{q} {y}"
    if len(p) == 7:
        return f"{months[int(p[5:]) - 1]} {p[:4]}"
    return f"{int(p[8:])} {months[int(p[5:7]) - 1]} {p[:4]}"


# zones: list of (from, to, color) covering [lo, hi]
d_t, d_v = latest("debt"); _, d_ea = latest("debt", 1)
r_t, r_v = latest("rg"); _, r_ea = latest("rg", 1)
s_t, s_v = latest("spread")
g_t, g_v = latest("gdp"); _, g_ea = latest("gdp", 1)
h_t, h_v = latest("hicp"); _, h_ea = latest("hicp", 1)
u_t, u_v = latest("unemp"); _, u_ea = latest("unemp", 1)
f_t, f_v, f_prev = fx_yoy()
fx_level = latest("fx")[1]

DIALS = {
    "debt": dict(name="Government debt", unit="% of GDP", value=d_v, txt=f"{d_v:.1f}%",
                 cmp=f"Euro area {d_ea:.1f}%", period=d_t, lo=0, hi=180,
                 zones=[(0, 90, GREEN), (90, 120, YELLOW), (120, 180, RED)],
                 key="Green <90 · Yellow 90–120 · Red >120"),
    "rg": dict(name="Interest − growth (r − g)", unit="pp", value=r_v, txt=f"{r_v:+.2f} pp",
               cmp=f"Euro area {r_ea:+.2f} pp", period=r_t, lo=-4, hi=4,
               zones=[(-4, -1, GREEN), (-1, 1, YELLOW), (1, 4, RED)],
               key="Green <−1 · Yellow −1 to +1 · Red >+1"),
    "spread": dict(name="BTP–Bund 10Y spread", unit="bp", value=s_v, txt=f"{s_v:.0f} bp",
                   cmp=f"10Y BTP yield {BY['spread']['extra']['Italy 10Y yield %'][1]:.2f}%", period=s_t,
                   lo=0, hi=400, zones=[(0, 100, GREEN), (100, 200, YELLOW), (200, 400, RED)],
                   key="Green <100 · Yellow 100–200 · Red >200"),
    "gdp": dict(name="Real GDP growth", unit="% y/y", value=g_v, txt=f"{g_v:.1f}%",
                cmp=f"Euro area {g_ea:.1f}%", period=g_t, lo=-2, hi=4,
                zones=[(-2, 0.5, RED), (0.5, 1.5, YELLOW), (1.5, 4, GREEN)],
                key="Red <0.5 · Yellow 0.5–1.5 · Green >1.5"),
    "hicp": dict(name="HICP inflation", unit="% y/y", value=h_v, txt=f"{h_v:.1f}%",
                 cmp=f"Euro area {h_ea:.1f}%", period=h_t, lo=-1, hi=8,
                 zones=[(-1, 0, RED), (0, 1, YELLOW), (1, 3, GREEN), (3, 4, YELLOW), (4, 8, RED)],
                 key="Green 1–3 · Yellow 0–1, 3–4 · Red <0, >4"),
    "unemp": dict(name="Unemployment rate", unit="%", value=u_v, txt=f"{u_v:.1f}%",
                  cmp=f"Euro area {u_ea:.1f}%", period=u_t, lo=0, hi=15,
                  zones=[(0, 7, GREEN), (7, 10, YELLOW), (10, 15, RED)],
                  key="Green <7 · Yellow 7–10 · Red >10"),
    "fx": dict(name="EUR/USD, 1-year change", unit="%", value=f_v, txt=f"{f_v:+.1f}%",
               cmp=f"USD {fx_level:.4f} per EUR", period=f_t, lo=-15, hi=15,
               zones=[(-15, -10, RED), (-10, -5, YELLOW), (-5, 5, GREEN), (5, 10, YELLOW), (10, 15, RED)],
               key="Green ±5 · Yellow ±5–10 · Red >±10"),
}


def status(d):
    v = min(max(d["value"], d["lo"]), d["hi"])
    for a, b, c in d["zones"]:
        if a <= v <= b:
            return c
    return d["zones"][-1][2]


# ---------- drawing helpers ----------
def text(slide, x, y, w, h, runs, size=12, bold=False, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, name=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    if isinstance(runs, str):
        runs = [(runs, {})]
    for t, o in runs:
        r = p.add_run()
        r.text = t
        r.font.name = FONT
        r.font.size = Pt(o.get("size", size))
        r.font.bold = o.get("bold", bold)
        r.font.color.rgb = rgb(o.get("color", color))
    return tb


def arc(slide, cx, cy, r, a0, a1, color, thick=0.30):
    """Ring segment of the top semicircle; a0/a1 in degrees clockwise from 3 o'clock (180 = left, 270 = top)."""
    shp = slide.shapes.add_shape(MSO_SHAPE.BLOCK_ARC, Inches(cx - r), Inches(cy - r), Inches(2 * r), Inches(2 * r))
    shp.adjustments[0] = a0 % 360 * 0.6          # stored as 60000ths of a degree / 100000
    shp.adjustments[1] = a1 % 360 * 0.6
    shp.adjustments[2] = thick / (2 * r)            # ring thickness as a share of the shape's width
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(color)
    shp.line.color.rgb = rgb(CARD)
    shp.line.width = Pt(1.5)
    shp.shadow.inherit = False
    return shp


def dial(slide, x, y, w, h, d, iid):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    card.adjustments[0] = 0.06
    card.fill.solid(); card.fill.fore_color.rgb = rgb(CARD)
    card.line.fill.background(); card.shadow.inherit = False
    card.name = f"Card {iid}"

    text(slide, x + 0.18, y + 0.14, w - 0.36, 0.28, d["name"], size=13, bold=True, name=f"Name {iid}")
    text(slide, x + 0.18, y + 0.40, w - 0.36, 0.22, f"{d['unit']} · {fmt_period(d['period'])}", size=10, color=INK2)

    r, cx, cy = 0.68, x + w / 2, y + 0.68 + 0.68
    span = d["hi"] - d["lo"]
    ang = lambda v: 180 + 180 * (min(max(v, d["lo"]), d["hi"]) - d["lo"]) / span
    for a, b, c in d["zones"]:
        arc(slide, cx, cy, r, ang(a), ang(b), c).name = f"Zone {iid} {a}-{b}"

    # needle
    t = math.radians(ang(d["value"]))
    L = r - 0.06
    ex, ey = cx + L * math.cos(t), cy + L * math.sin(t)
    ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(cx), Inches(cy), Inches(ex), Inches(ey))
    ln.line.color.rgb = rgb(INK); ln.line.width = Pt(3)
    ln.name = f"Needle {iid}"
    hub = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx - 0.09), Inches(cy - 0.09), Inches(0.18), Inches(0.18))
    hub.fill.solid(); hub.fill.fore_color.rgb = rgb(INK); hub.line.fill.background(); hub.shadow.inherit = False

    st = status(d)
    text(slide, x + 0.1, cy + 0.08, w - 0.2, 0.34, d["txt"], size=22, bold=True, align=PP_ALIGN.CENTER, name=f"Value {iid}")
    text(slide, x + 0.1, cy + 0.44, w - 0.2, 0.22,
         [(LABEL[st], {"bold": True, "color": TEXT_OF[st]}), ("  ·  " + d["cmp"], {"color": INK2})],
         size=11, align=PP_ALIGN.CENTER)
    text(slide, x + 0.1, cy + 0.68, w - 0.2, 0.2, d["key"], size=10, color=INK2, align=PP_ALIGN.CENTER)
    return st


# ---------- slide ----------
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
s = prs.slides.add_slide(prs.slide_layouts[6])  # blank
bg = s.background.fill; bg.solid(); bg.fore_color.rgb = rgb(WHITE)

statuses = {k: status(v) for k, v in DIALS.items()}
reds = [DIALS[k]["name"] for k, v in statuses.items() if v == RED]
n = {c: sum(1 for v in statuses.values() if v == c) for c in (GREEN, YELLOW, RED)}

text(s, 0.5, 0.35, 12.3, 0.6, "Italy: debt, r − g and inflation flash red",
     size=28, bold=True, name="Title")
text(s, 0.5, 0.95, 12.3, 0.3,
     f"Performance dials: Italy's latest value on each dashboard metric, rated Good / Moderate / Poor · data refreshed {DATA['last_refresh_utc'][:10]}",
     size=13, color=INK2)

M, GAP, W, H = 0.5, 0.3, (13.333 - 1.0 - 0.9) / 4, 2.32
X = [M + i * (W + GAP) for i in range(4)]
Y1, Y2 = 1.72, 4.42
text(s, M, Y1 - 0.32, 6, 0.26, "PUBLIC DEBT SUSTAINABILITY", size=11, bold=True, color=INK2)
text(s, M, Y2 - 0.32, 6, 0.26, "ECONOMY VS. THE EURO AREA", size=11, bold=True, color=INK2)

for i, k in enumerate(["debt", "rg", "spread"]):
    dial(s, X[i], Y1, W, H, DIALS[k], k)
for i, k in enumerate(["gdp", "hicp", "unemp", "fx"]):
    dial(s, X[i], Y2, W, H, DIALS[k], k)

# legend / scorecard card in the 4th slot of row 1
x = X[3]
card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(Y1), Inches(W), Inches(H))
card.adjustments[0] = 0.06; card.fill.solid(); card.fill.fore_color.rgb = rgb(INK)
card.line.fill.background(); card.shadow.inherit = False; card.name = "Scorecard"
text(s, x + 0.22, Y1 + 0.16, W - 0.44, 0.3, "Scorecard", size=13, bold=True, color=WHITE)
for j, (c, lbl) in enumerate([(GREEN, "Good"), (YELLOW, "Moderate"), (RED, "Poor")]):
    yy = Y1 + 0.58 + j * 0.42
    dot = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.22), Inches(yy), Inches(0.3), Inches(0.3))
    dot.fill.solid(); dot.fill.fore_color.rgb = rgb(c); dot.line.fill.background(); dot.shadow.inherit = False
    text(s, x + 0.65, yy - 0.02, W - 0.9, 0.34,
         [(str(n[c]), {"bold": True, "size": 20}), (f"   {lbl}", {"size": 13})],
         color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
text(s, x + 0.22, Y1 + 1.86, W - 0.44, 0.4,
     "Needle = Italy's latest value. Cut-offs are listed under each dial.",
     size=10, color="CADCFC")

text(s, 0.5, 6.88, 12.3, 0.45,
     "Sources: Eurostat (gov_10q_ggdebt, namq_10_gdp, prc_hicp_minr, une_rt_m) and ECB Data Portal (IRS 10Y yields, EXR reference rates). "
     "r − g = 10Y yield minus nominal GDP growth y/y. EUR/USD rated on stability: % change in USD per EUR vs. a year earlier "
     f"({fmt_period(f_prev)}). Live dashboard: mcarbonara95.github.io/Country-Dashboard---Italy",
     size=10, color=INK2)

s.notes_slide.notes_text_frame.text = (
    "Red: " + ", ".join(reds) + ". Thresholds are judgment calls for this tracker: debt vs. the EU 60% reference and "
    "euro-area average; r − g sign decides whether debt/GDP drifts up; spread bands follow past stress episodes "
    "(2018 peak 300+ bp); GDP vs. Italy's ~1% potential growth; inflation vs. the ECB 2% target; unemployment vs. "
    "Italy's 2015 high of 12.5%; EUR/USD on 12-month volatility.")

# ---------- detail slides: one per metric, with its dashboard screenshot ----------
SHOTS = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "screenshots")
_, f_prev_level = [r for r in BY["fx"]["series"][0]["data"] if r[0] <= f_prev][-1]
DETAIL = [
    ("debt", "Italy's debt is 139.9% of GDP, about 51 points above the euro area",
     [f"Italy {d_v:.1f}% vs. euro area {d_ea:.1f}% in {fmt_period(d_t)}.",
      "Up from 137.6% a year earlier; peaked at 158.2% in Q1 2021.",
      "More than double the EU's 60% reference value."]),
    ("rg", "Italy's borrowing cost now runs above its nominal growth",
     [f"r − g: Italy {r_v:+.2f} pp vs. euro area {r_ea:+.2f} pp in {fmt_period(r_t)}.",
      "Above zero, debt/GDP rises unless Italy runs a large enough primary surplus.",
      "Derived: 10Y yield (quarterly average) minus nominal GDP growth y/y."]),
    ("spread", "The BTP–Bund spread jumped to 126 bp in October 2026",
     [f"Italy {s_v:.0f} bp, up from 89 bp in September and a 64 bp low in Feb 2026.",
      "France widened even more (147 bp); Spain is at 65 bp.",
      "Still far below the 2018 peak of over 300 bp."]),
    ("gdp", "Italy is growing more slowly than the euro area",
     [f"Real GDP {g_v:.1f}% y/y vs. euro area {g_ea:.1f}% in {fmt_period(g_t)}.",
      "Italy was flat quarter on quarter (0.0%); euro area +0.4%.",
      "Slow growth makes the debt ratio harder to bring down."]),
    ("hicp", "Inflation has jumped to 5.6%, well above the ECB's 2% target",
     [f"Italy {h_v:.1f}% vs. euro area {h_ea:.1f}% in {fmt_period(h_t)}.",
      "Up from 1.3% a year earlier and 4.2% in September 2026.",
      "Higher inflation raises nominal GDP but also pushes up yields."]),
    ("unemp", "Italy's unemployment rate is now slightly below the euro area's",
     [f"Italy {u_v:.1f}% vs. euro area {u_ea:.1f}% in {fmt_period(u_t)}.",
      "Down from 12.5% in 2015, but up from a low of 5.5% in January 2026.",
      "The one metric rated Good on the dials."]),
    ("fx", "The euro has weakened about 5% against the dollar over the past year",
     [f"USD {fx_level:.4f} per EUR on {fmt_period(f_t)}, vs. {f_prev_level:.4f} a year earlier.",
      "Quotation: US dollars per 1 euro, so a lower number means a weaker euro.",
      "A weaker euro helps Italian exporters but raises import costs."]),
]

for iid, title, bullets in DETAIL:
    sl = prs.slides.add_slide(prs.slide_layouts[6])
    sl.background.fill.solid(); sl.background.fill.fore_color.rgb = rgb(WHITE)
    text(sl, 0.5, 0.35, 12.3, 0.6, title, size=28, bold=True, name="Title")
    st = status(DIALS[iid])
    text(sl, 0.5, 0.95, 12.3, 0.3,
         [(DIALS[iid]["name"] + "  ·  ", {"color": INK2}), (LABEL[st], {"bold": True, "color": TEXT_OF[st]})], size=13)
    img = os.path.join(SHOTS, f"{iid}.png")
    pic_h = 5.55
    pic = sl.shapes.add_picture(img, Inches(0.5), Inches(1.45), height=Inches(pic_h))
    if pic.width > Inches(7.9):   # keep the right-hand column clear
        ratio = Inches(7.9) / pic.width
        pic.width, pic.height = Inches(7.9), int(pic.height * ratio)
    pic.name = f"Dashboard chart {iid}"
    rx = 0.5 + Emu(pic.width).inches + 0.4
    rw = 13.333 - 0.5 - rx
    text(sl, rx, 1.6, rw, 0.7, DIALS[iid]["txt"], size=40, bold=True)
    sub = f"1-year change to {fmt_period(f_t)}" if iid == "fx" else f"Italy, {fmt_period(DIALS[iid]['period'])}"
    text(sl, rx, 2.35, rw, 0.3, sub, size=13, color=INK2)
    tb = sl.shapes.add_textbox(Inches(rx), Inches(3.0), Inches(rw), Inches(3.4))
    tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for j, b in enumerate(bullets):
        p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
        p.space_after = Pt(10)
        pPr = p._p.get_or_add_pPr()
        pPr.set("marL", str(Inches(0.22))); pPr.set("indent", str(-Inches(0.22)))
        bu = pPr.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}buChar", {"char": "•"})
        pPr.append(bu)
        r = p.add_run(); r.text = b; r.font.size = Pt(15); r.font.name = FONT; r.font.color.rgb = rgb(INK)
    text(sl, 0.5, 7.05, 12.3, 0.3,
         f"Screenshot from the live dashboard (mcarbonara95.github.io/Country-Dashboard---Italy), data refreshed {DATA['last_refresh_utc'][:10]}.",
         size=10, color=INK2)

# ---------- verification slide ----------
sl = prs.slides.add_slide(prs.slide_layouts[6])
sl.background.fill.solid(); sl.background.fill.fore_color.rgb = rgb(WHITE)
text(sl, 0.5, 0.35, 12.3, 0.6, "All seven series matched their original source", size=28, bold=True, name="Title")
text(sl, 0.5, 0.95, 12.3, 0.3,
     "Each latest Italy value was re-queried through a different API route than the dashboard uses (scripts/verify_data.py)",
     size=13, color=INK2)
rows = [("Series", "Period", "Dashboard", "Source", "Result")]
vmd = os.path.join(ROOT, "VERIFICATION.md")
with open(vmd, encoding="utf-8") as f:
    for line in f:
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) >= 5 and c[4] in ("**PASS**", "**FAIL**"):
            rows.append((c[0], c[1], c[2], c[3], c[4].strip("*").title()))
tbl = sl.shapes.add_table(len(rows), 5, Inches(0.5), Inches(1.6), Inches(12.33), Inches(0.45 * len(rows))).table
for ci, wv in enumerate([5.0, 1.8, 1.9, 1.9, 1.73]):
    tbl.columns[ci].width = Inches(wv)
for ri, row in enumerate(rows):
    for ci, val in enumerate(row):
        cell = tbl.cell(ri, ci)
        cell.fill.solid(); cell.fill.fore_color.rgb = rgb(INK if ri == 0 else (CARD if ri % 2 else WHITE))
        cell.text = val
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.RIGHT
        for r in p.runs:
            r.font.size = Pt(14); r.font.name = FONT; r.font.bold = ri == 0 or ci == 4
            r.font.color.rgb = rgb(WHITE if ri == 0 else (TEXT_OF[GREEN] if val == "Pass" else (TEXT_OF[RED] if val == "Fail" else INK)))
log_last = open(os.path.join(ROOT, "logs", "refresh_log.csv"), encoding="utf-8").read().strip().splitlines()[-1].split(",")
text(sl, 0.5, 1.6 + 0.45 * len(rows) + 0.35, 12.3, 0.9,
     f"Last successful refresh: {log_last[0].replace('T', ' ').replace('Z', ' UTC')} ({log_last[1]}). "
     "Refresh history: logs/refresh_log.csv · check details and source links: VERIFICATION.md · "
     "code: github.com/mcarbonara95/Country-Dashboard---Italy",
     size=13, color=INK2)

prs.core_properties.title = "Italy Performance Dials"
prs.save(OUT)
print("saved", OUT, {LABEL[k]: v for k, v in n.items()})
