"""Giao diện: CSS toàn cục, banner đầu trang, thẻ chỉ số, kiểu biểu đồ."""
import html

import streamlit as st

PINK = "#A50064"
PINK2 = "#D82D8B"
PURPLE = "#6D28D9"
PALETTE = ["#A50064", "#6D28D9", "#0EA5E9", "#F59E0B", "#10B981", "#EF4444", "#64748B"]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea, select,
[data-testid="stSidebarNav"] span, [data-testid="stMetric"] * {
  font-family: 'Be Vietnam Pro', system-ui, sans-serif !important;
}
/* nền trang */
[data-testid="stAppViewContainer"] {
  background:
    radial-gradient(1200px 400px at 100% -10%, #fde7f3 0%, transparent 60%),
    radial-gradient(900px 380px at -10% 0%, #ede9fe 0%, transparent 55%),
    #fcfaff;
}
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.2rem; max-width: 1280px; }

/* thanh bên */
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #4a0a3a 0%, #6b0f55 45%, #3b0f6b 100%);
}
[data-testid="stSidebar"] * { color: #fbe7f3; }
[data-testid="stSidebarNav"] a { border-radius: 12px; margin: 2px 6px; padding: 6px 10px; }
[data-testid="stSidebarNav"] a:hover { background: rgba(255,255,255,0.10); }
[data-testid="stSidebarNav"] a[aria-current="page"] {
  background: linear-gradient(90deg, rgba(255,255,255,0.22), rgba(255,255,255,0.06));
  box-shadow: inset 3px 0 0 #ff8ad1;
}
[data-testid="stSidebarNav"] a[aria-current="page"] span { color: #fff !important; font-weight: 700; }
[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,0.15); }
[data-testid="stSidebar"] .stButton button {
  background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.25); color: #fff;
}
[data-testid="stSidebar"] .stButton button:hover { background: rgba(255,255,255,0.2); border-color: #fff; }

/* nút */
.stButton button, .stDownloadButton button {
  border-radius: 12px; font-weight: 600; transition: all .15s ease;
}
[data-testid="stBaseButton-primary"] {
  background: linear-gradient(90deg, #A50064, #D82D8B 60%, #7C3AED) !important;
  border: 0 !important; color: #fff !important; box-shadow: 0 6px 18px -6px rgba(165,0,100,.55);
}
[data-testid="stBaseButton-primary"]:hover { transform: translateY(-1px); box-shadow: 0 10px 22px -8px rgba(165,0,100,.65); }
[data-testid="stBaseButton-secondary"]:hover { border-color: #A50064 !important; color: #A50064 !important; }

/* tab dạng viên thuốc */
[role="tablist"] { gap: 8px; border-bottom: none !important; box-shadow: none !important; padding-bottom: 4px; }
[data-testid="stTab"] {
  background: #fff; border: 1px solid #f1d3e6; border-radius: 999px; padding: 6px 18px !important;
  margin: 0 !important; transition: all .15s ease;
}
[data-testid="stTab"]:hover { border-color: #A50064; }
[data-testid="stTab"][aria-selected="true"] {
  background: linear-gradient(90deg, #A50064, #7C3AED); border-color: transparent;
  box-shadow: 0 6px 16px -8px rgba(165,0,100,.6);
}
[data-testid="stTab"][aria-selected="true"] p { color: #fff !important; font-weight: 600; }
[data-testid="stTab"]::after, [data-testid="stTab"]::before { display: none !important; }

/* khung bảng, expander, upload, chat */
[data-testid="stDataFrame"], [data-testid="stExpander"], [data-testid="stFileUploaderDropzone"] {
  border-radius: 16px !important; box-shadow: 0 8px 24px -14px rgba(76, 29, 149, .25); background: #fff;
}
[data-testid="stFileUploaderDropzone"] { border: 2px dashed #e9a8cf !important; background: #fff7fb !important; }
[data-testid="stChatMessage"] { border-radius: 16px; background: #fff; box-shadow: 0 6px 18px -12px rgba(0,0,0,.25); }
[data-testid="stPlotlyChart"] { background:#fff; border-radius: 18px; padding: 8px; box-shadow: 0 10px 30px -18px rgba(76,29,149,.35); }
[data-testid="stAlert"] { border-radius: 14px; }

/* các khối tự vẽ */
.ft-hero {
  position: relative; overflow: hidden; border-radius: 22px; padding: 26px 30px; margin-bottom: 22px; color: #fff;
  background: linear-gradient(120deg, #A50064 0%, #D82D8B 45%, #7C3AED 100%);
  box-shadow: 0 18px 40px -20px rgba(165,0,100,.7);
}
.ft-hero:before, .ft-hero:after {
  content: ""; position: absolute; border-radius: 50%; background: rgba(255,255,255,.12);
}
.ft-hero:before { width: 260px; height: 260px; right: -60px; top: -110px; }
.ft-hero:after { width: 160px; height: 160px; right: 140px; bottom: -90px; background: rgba(255,255,255,.08); }
.ft-hero .ic { font-size: 2.1rem; line-height: 1; }
.ft-hero h1 { color: #fff !important; font-size: 1.9rem; font-weight: 800; margin: 6px 0 4px; padding: 0; }
.ft-hero p { color: rgba(255,255,255,.88); margin: 0; font-size: 1rem; max-width: 760px; }
.ft-hero .chip {
  display: inline-block; margin-top: 12px; padding: 4px 12px; border-radius: 999px; font-size: .82rem;
  background: rgba(255,255,255,.18); border: 1px solid rgba(255,255,255,.35);
}

.ft-kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin: 4px 0 18px; }
.ft-kpis.n1 { grid-template-columns: 1fr; } .ft-kpis.n2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.ft-kpis.n3 { grid-template-columns: repeat(3, minmax(0, 1fr)); } .ft-kpis.n5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.ft-kpis.n6 { grid-template-columns: repeat(6, minmax(0, 1fr)); }
@media (max-width: 1100px) { .ft-kpis.n5, .ft-kpis.n6 { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 640px) { .ft-kpis, .ft-kpis.n3, .ft-kpis.n5, .ft-kpis.n6 { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.ft-kpi {
  background: #fff; border-radius: 18px; padding: 16px 18px; position: relative; overflow: hidden;
  box-shadow: 0 12px 28px -18px rgba(76,29,149,.45); border: 1px solid #f3e8f1;
}
.ft-kpi .bar { position: absolute; left: 0; top: 0; bottom: 0; width: 5px; }
.ft-kpi .top { display: flex; align-items: center; justify-content: space-between; }
.ft-kpi .lbl { color: #6b6170; font-size: .84rem; font-weight: 500; line-height: 1.25; padding-right: 6px; }
.ft-kpi .ico { width: 36px; height: 36px; border-radius: 11px; display: grid; place-items: center; font-size: 1.1rem; }
.ft-kpi .val { font-size: 1.55rem; white-space: nowrap; font-weight: 800; color: #1f1a24; margin-top: 6px; letter-spacing: -.5px; }
.ft-kpi .sub { font-size: .8rem; margin-top: 2px; font-weight: 600; }

.ft-card {
  border: 1px solid #f1e6ef; border-radius: 16px; padding: 14px 18px; background: #fff; margin-bottom: 10px;
  box-shadow: 0 8px 22px -16px rgba(76,29,149,.35); transition: transform .12s ease, box-shadow .12s ease;
}
.ft-card:hover { transform: translateY(-1px); box-shadow: 0 14px 28px -16px rgba(165,0,100,.45); }
.ft-muted { color: #6b7280; font-size: .9rem; }
.ft-section { font-size: 1.15rem; font-weight: 700; margin: 8px 0 10px; display: flex; align-items: center; gap: 8px; }
.ft-section:before { content: ""; width: 6px; height: 20px; border-radius: 4px; background: linear-gradient(#A50064, #7C3AED); }

.ft-brand { padding: 6px 4px 2px; }
.ft-brand .logo {
  width: 44px; height: 44px; border-radius: 14px; display: grid; place-items: center; font-size: 1.4rem;
  background: linear-gradient(135deg, #ff6fb5, #a855f7); box-shadow: 0 8px 20px -8px rgba(255,111,181,.8);
}
.ft-brand .name { font-weight: 800; font-size: 1.15rem; color: #fff; margin-top: 8px; }
.ft-brand .tag { font-size: .82rem; opacity: .8; }
.ft-source { border-radius: 14px; padding: 10px 12px; font-size: 0.86rem; margin: 8px 0; line-height: 1.5; }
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
        font=dict(family="Be Vietnam Pro, system-ui, sans-serif", color="#3b3442", size=13),
        colorway=PALETTE, legend_title_text="", separators=",.",
        hoverlabel=dict(bgcolor="#fff", bordercolor="#e9d5ff", font_size=13),
    )
    fig.update_xaxes(showgrid=False, linecolor="#eadff0")
    fig.update_yaxes(gridcolor="#f3e8f5", zeroline=False)
    return fig
