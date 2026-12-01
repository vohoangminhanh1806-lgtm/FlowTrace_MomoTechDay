"""Giao diện: CSS toàn cục, banner đầu trang, thẻ chỉ số, kiểu biểu đồ."""
import html

import streamlit as st

PINK = "#A50064"
PINK2 = "#D82D8B"
PURPLE = "#6D28D9"
PALETTE = ["#A50064", "#67547F", "#0EA5E9", "#F59E0B", "#10B981", "#EF4444", "#64748B"]

CSS = """
<style>
html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea, select,
[data-testid="stSidebarNav"] span, [data-testid="stMetric"] * {
  font-family: "Segoe UI", system-ui, sans-serif !important;
}
[data-testid="stAppViewContainer"] {
  background:
    radial-gradient(900px 320px at 100% -10%, #f5edf3 0%, transparent 62%),
    #f6f7fa;
  color: #202735;
}
[data-testid="stHeader"] { background: transparent; }
.block-container { padding: 1.7rem 1.5rem 2rem; max-width: 1280px; }

[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #202333 0%, #29263a 100%);
}
[data-testid="stSidebar"] * { color: #f5f5f7; }
[data-testid="stSidebarNav"] a { border-radius: 9px; margin: 2px 6px; padding: 7px 10px; }
[data-testid="stSidebarNav"] a:hover { background: rgba(255,255,255,0.08); }
[data-testid="stSidebarNav"] a[aria-current="page"] {
  background: rgba(255,255,255,0.10);
  box-shadow: inset 3px 0 0 #d85a9b;
}
[data-testid="stSidebarNav"] a[aria-current="page"] span { color: #fff !important; font-weight: 700; }
[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,0.15); }
[data-testid="stSidebar"] .stButton button {
  background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.24); color: #fff;
}
[data-testid="stSidebar"] .stButton button:hover { background: rgba(255,255,255,0.14); border-color: #fff; }

.stButton button, .stDownloadButton button {
  border-radius: 9px; font-weight: 600; min-height: 2.65rem;
}
[data-testid="stBaseButton-primary"] {
  background: #A50064 !important;
  border: 1px solid #A50064 !important; color: #fff !important;
  box-shadow: 0 4px 12px -7px rgba(80,20,60,.55);
}
[data-testid="stBaseButton-primary"]:hover { background: #850052 !important; border-color: #850052 !important; }
[data-testid="stBaseButton-secondary"]:hover { border-color: #A50064 !important; color: #850052 !important; }
[data-testid="stBaseButton-primary"]:focus-visible,
[data-testid="stBaseButton-secondary"]:focus-visible {
  outline: 3px solid rgba(165,0,100,.35); outline-offset: 2px;
}

[role="tablist"] { gap: 6px; border-bottom: none !important; box-shadow: none !important; padding-bottom: 4px; }
[data-testid="stTab"] {
  background: #fff; border: 1px solid #e1e4eb; border-radius: 8px; padding: 6px 15px !important;
  margin: 0 !important;
}
[data-testid="stTab"]:hover { border-color: #b65b8d; }
[data-testid="stTab"][aria-selected="true"] {
  background: #A50064; border-color: #A50064;
}
[data-testid="stTab"][aria-selected="true"] p { color: #fff !important; font-weight: 600; }
[data-testid="stTab"]::after, [data-testid="stTab"]::before { display: none !important; }

[data-testid="stDataFrame"], [data-testid="stExpander"], [data-testid="stFileUploaderDropzone"] {
  border-radius: 11px !important; box-shadow: 0 5px 16px -13px rgba(35,42,58,.38); background: #fff;
}
[data-testid="stFileUploaderDropzone"] { border: 1px dashed #c88bab !important; background: #fff !important; }
[data-testid="stChatMessage"] { border-radius: 11px; background: #fff; box-shadow: 0 4px 14px -12px rgba(0,0,0,.3); }
[data-testid="stPlotlyChart"] { background:#fff; border:1px solid #e8eaf0; border-radius: 11px; padding: 6px; }
[data-testid="stAlert"] { border-radius: 10px; }

.ft-hero {
  position: relative; overflow: hidden; border-radius: 14px; padding: 22px 26px; margin-bottom: 18px; color: #fff;
  background: linear-gradient(112deg, #542644 0%, #40344f 100%);
  box-shadow: 0 9px 24px -20px rgba(36,24,43,.65);
}
.ft-hero:before, .ft-hero:after {
  content: ""; position: absolute; border-radius: 50%; background: rgba(255,255,255,.06);
}
.ft-hero:before { width: 220px; height: 220px; right: -70px; top: -120px; }
.ft-hero:after { width: 120px; height: 120px; right: 120px; bottom: -75px; background: rgba(216,90,155,.12); }
.ft-hero .ic { font-size: 1.9rem; line-height: 1; }
.ft-hero h1 { color: #fff !important; font-size: 1.75rem; font-weight: 700; margin: 6px 0 4px; padding: 0; }
.ft-hero p { color: rgba(255,255,255,.88); margin: 0; font-size: .96rem; max-width: 760px; }
.ft-hero .chip {
  display: inline-block; margin-top: 12px; padding: 4px 12px; border-radius: 999px; font-size: .82rem;
  background: rgba(255,255,255,.10); border: 1px solid rgba(255,255,255,.28);
}

.ft-kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin: 4px 0 16px; }
.ft-kpis.n1 { grid-template-columns: 1fr; } .ft-kpis.n2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.ft-kpis.n3 { grid-template-columns: repeat(3, minmax(0, 1fr)); } .ft-kpis.n5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.ft-kpis.n6 { grid-template-columns: repeat(6, minmax(0, 1fr)); }
@media (max-width: 1200px) { .ft-kpis.n5, .ft-kpis.n6 { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 900px) { .ft-kpis.n3, .ft-kpis.n4, .ft-kpis.n5, .ft-kpis.n6 { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) { .block-container { padding: 1rem .75rem; } .ft-kpis, .ft-kpis.n3, .ft-kpis.n4, .ft-kpis.n5, .ft-kpis.n6 { grid-template-columns: 1fr; } }
.ft-kpi {
  background: #fff; border-radius: 11px; padding: 14px 15px; position: relative; overflow: hidden;
  box-shadow: 0 5px 18px -15px rgba(35,42,58,.42); border: 1px solid #e7e9ef;
}
.ft-kpi .bar { position: absolute; left: 0; top: 0; bottom: 0; width: 5px; }
.ft-kpi .top { display: flex; align-items: center; justify-content: space-between; }
.ft-kpi .lbl { color: #596273; font-size: .82rem; font-weight: 600; line-height: 1.3; padding-right: 6px; }
.ft-kpi .ico { width: 34px; height: 34px; border-radius: 9px; display: grid; place-items: center; font-size: 1.05rem; flex: 0 0 auto; }
.ft-kpi .val { font-size: clamp(1.05rem, 1.4vw, 1.4rem); overflow-wrap: anywhere; font-weight: 700; color: #202735; margin-top: 6px; }
.ft-kpi .sub { font-size: .8rem; margin-top: 2px; font-weight: 600; }

.ft-card {
  border: 1px solid #e7e9ef; border-radius: 11px; padding: 14px 16px; background: #fff; margin-bottom: 10px;
  box-shadow: 0 4px 16px -14px rgba(35,42,58,.4);
}
.ft-muted { color: #626b7a; font-size: .88rem; }
.ft-section { font-size: 1.08rem; font-weight: 700; margin: 8px 0 10px; display: flex; align-items: center; gap: 8px; }
.ft-section:before { content: ""; width: 4px; height: 18px; border-radius: 3px; background: #A50064; }

.ft-brand { padding: 6px 4px 10px; }
.ft-brand .logo {
  width: 42px; height: 42px; border-radius: 10px; display: grid; place-items: center; font-size: 1.3rem;
  background: #A50064;
}
.ft-brand .name { font-weight: 700; font-size: 1.05rem; color: #fff; margin-top: 8px; }
.ft-brand .tag { font-size: .78rem; opacity: .82; line-height: 1.45; }
.ft-source { border-radius: 9px; padding: 10px 11px; font-size: 0.82rem; margin: 8px 0; line-height: 1.5; }

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { scroll-behavior: auto !important; animation-duration: .01ms !important; }
}
</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def hero(icon: str, title: str, subtitle: str, chip: str = ""):
    chip_html = f'<span class="chip">{html.escape(chip)}</span>' if chip else ""
    st.markdown(f'<div class="ft-hero"><div class="ic">{icon}</div><h1>{html.escape(title)}</h1>'
                f'<p>{html.escape(subtitle)}</p>{chip_html}</div>', unsafe_allow_html=True)


def kpis(items: list[dict]):
    """items: [{label, value, icon, color, sub?, sub_color?}]"""
    cards = []
    for it in items:
        c = it.get("color", PINK)
        sub = it.get("sub")
        sub_html = f'<div class="sub" style="color:{it.get("sub_color", c)}">{html.escape(sub)}</div>' if sub else ""
        cards.append(
            f'<div class="ft-kpi"><div class="bar" style="background:{c}"></div>'
            f'<div class="top"><span class="lbl">{html.escape(it["label"])}</span>'
            f'<span class="ico" style="background:{c}1f;color:{c}">{it.get("icon", "")}</span></div>'
            f'<div class="val">{html.escape(str(it["value"]))}</div>{sub_html}</div>')
    st.markdown(f'<div class="ft-kpis n{len(items)}">{"".join(cards)}</div>', unsafe_allow_html=True)


def section(title: str):
    st.markdown(f'<div class="ft-section">{html.escape(title)}</div>', unsafe_allow_html=True)


def style_fig(fig, height=330):
    fig.update_layout(
        height=height, margin=dict(t=16, b=10, l=10, r=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, system-ui, sans-serif", color="#3b3442", size=13),
        colorway=PALETTE, legend_title_text="", separators=",.",
        hoverlabel=dict(bgcolor="#fff", bordercolor="#e9d5ff", font_size=13),
    )
    fig.update_xaxes(showgrid=False, linecolor="#eadff0")
    fig.update_yaxes(gridcolor="#f3e8f5", zeroline=False)
    return fig
