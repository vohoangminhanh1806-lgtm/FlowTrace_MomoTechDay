"""Trang Tổng quan: chỉ số chính, biểu đồ trạng thái, dòng tiền theo giờ, cảnh báo nổi bật."""
import html

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from engine import STATUS, STATUS_COLOR
from ui import fmt, state, theme

theme.hero("📊", "Tổng quan đối soát",
           "Tóm tắt kết quả ghép đơn với giao dịch, các khoản cần rà soát và cảnh báo theo quy tắc.")
if state.need_data():
    st.stop()
res = state.get_results()
if res is None:
    st.stop()

orders, txns, recon, anom = res["orders"], res["txns"], res["recon"], res["anomalies"]
counts = recon["status"].value_counts()
n_ok = int(counts.get("KHOP", 0))
n_problem = int(len(recon) - n_ok)
n_anom = int(anom["is_anomaly"].sum())
diff_abs = recon.loc[recon.status == "SAI_TIEN", "amount_diff"].abs().sum()
unpaid = recon.loc[recon.status == "THIEU_GD", "order_amount"].sum()

theme.kpis([
    {"label": "Đơn hàng", "value": len(orders), "icon": "🧾", "color": "#6D28D9",
     "sub": f"Tổng {fmt.vnd(orders['amount'].sum())}"},
    {"label": "Giao dịch", "value": len(txns), "icon": "💸", "color": "#0EA5E9",
     "sub": f"Tổng trong dữ liệu {fmt.vnd(txns['amount'].sum())}"},
    {"label": "Khớp hoàn toàn", "value": n_ok, "icon": "✅", "color": "#10B981",
     "sub": f"{fmt.pct(n_ok, len(orders))} đơn KHOP / {len(orders)} đơn"},
    {"label": "Cần xử lý", "value": n_problem, "icon": "🛠️", "color": "#F59E0B",
     "sub": "Thiếu, sai, nghi trùng, chưa rõ, cần kiểm tra"},
    {"label": "Cảnh báo theo quy tắc", "value": n_anom, "icon": "🧠", "color": "#EF4444",
     "sub": "Không phải xác suất gian lận"},
    {"label": "Giá trị đơn THIEU_GD", "value": fmt.vnd(unpaid), "icon": "⏳", "color": "#A50064",
     "sub": f"Chênh lệch sai tiền: {fmt.vnd(diff_abs)}"},
])
st.caption(
    "KHOP là số đơn khớp trên tổng số đơn hàng. THIEU_GD chỉ có nghĩa là "
    "chưa tìm thấy giao dịch trong dữ liệu đã tải, không khẳng định khách chưa thanh toán."
)

left, right = st.columns([1, 1.45])
with left:
    theme.section("Kết quả đối soát")
    short = {**STATUS, "KHONG_RO_DON": "GD không rõ đơn", "THIEU_GD": "Chưa có GD"}  # tên ngắn cho chú thích
    pie = counts.rename(index=short).reset_index()
    pie.columns = ["Trạng thái", "Số lượng"]
    fig = px.pie(pie, names="Trạng thái", values="Số lượng", hole=0.62,
                 color="Trạng thái", color_discrete_map={short[k]: v for k, v in STATUS_COLOR.items()})
    fig.update_traces(textinfo="value", sort=False, marker=dict(line=dict(color="#fff", width=3)),
                      hovertemplate="%{label}: %{value}<extra></extra>")
    rate = fmt.pct(n_ok, len(orders))
    fig.add_annotation(text=f"<b style='font-size:26px'>{rate}</b><br><span style='color:#6b6170'>đơn KHOP</span>",
                       showarrow=False, font=dict(size=14))
    theme.style_fig(fig, 340)
    fig.update_traces(domain=dict(x=[0, 0.5]))
    fig.update_layout(legend=dict(orientation="v", y=0.5, yanchor="middle", x=0.53, font=dict(size=11.5)),
                      margin=dict(t=10, b=10, l=0, r=0))
    fig.layout.annotations[0].update(x=0.25, xref="paper")
    st.plotly_chart(fig, width="stretch")
with right:
    theme.section("Giá trị giao dịch theo giờ")
    st.caption("Phân nhóm theo kết quả đối soát; giá trị biểu đồ là tổng trong file giao dịch.")
    t = txns.dropna(subset=["txn_time"]).copy()
    t["Giờ"] = t["txn_time"].dt.floor("h")
    matched = recon.dropna(subset=["txn_id"])
    status_by_txn = matched.groupby("txn_id", sort=False)["status"].agg(
        lambda statuses: statuses.iloc[0] if statuses.nunique() == 1 else "CAN_KIEM_TRA"
    )
    t["Nhóm"] = t["txn_id"].map(status_by_txn).eq("KHOP").map(
        {True: "Khớp", False: "Cần xem lại"}
    )
    by_h = t.groupby(["Giờ", "Nhóm"], as_index=False)["amount"].sum()
    fig2 = go.Figure()
    for name, color in [("Khớp", "#10B981"), ("Cần xem lại", "#EF4444")]:
        d = by_h[by_h["Nhóm"] == name]
        fig2.add_bar(x=d["Giờ"], y=d["amount"], name=name, marker=dict(color=color, cornerradius=6),
                     hovertemplate="%{x|%H:%M %d/%m}<br>%{y:,.0f} đ<extra>" + name + "</extra>")
    theme.style_fig(fig2, 340)
    fig2.update_layout(barmode="stack", bargap=0.25, legend=dict(orientation="h", y=1.08, x=0))
    fig2.update_yaxes(tickformat=",.0f", title="Số tiền (đ)")
    fig2.update_xaxes(tickformat="%H:%M<br>%d/%m")
    st.plotly_chart(fig2, width="stretch")

theme.section("Các kết quả cần rà soát trước")
st.caption("TRUNG là nghi trùng theo dữ liệu đối soát; hãy xác minh sao kê trước khi kết luận.")
problems = recon[recon.status != "KHOP"].copy()
order_rank = {"SAI_TIEN": 0, "TRUNG": 1, "KHONG_RO_DON": 2, "THIEU_GD": 3, "CAN_KIEM_TRA": 4}
problems["_r"] = problems["status"].map(order_rank)
problems = problems.sort_values(["_r", "record_id"]).head(8)
if problems.empty:
    st.success("Tất cả đơn hàng đều khớp với giao dịch. 🎉")
cols = st.columns(2)
for i, p in enumerate(problems.itertuples()):
    order_ref = (
        f"Đơn {p.order_id}"
        if pd.notna(p.order_id) and str(p.order_id).strip()
        else ""
    )
    txn_ref = (
        f"GD {p.txn_id}"
        if pd.notna(p.txn_id) and str(p.txn_id).strip()
        else ""
    )
    ref = " · ".join(value for value in (order_ref, txn_ref) if value)
    amount = p.txn_amount if pd.notna(p.txn_amount) else p.order_amount
    color = STATUS_COLOR.get(p.status, "#64748b")
    cols[i % 2].markdown(
        f'<div class="ft-card" style="border-left:5px solid {color}">{fmt.badge(p.status)} &nbsp; '
        f'<b>{html.escape(ref)}</b> · {fmt.vnd(amount)}'
        f'<div class="ft-muted" style="margin-top:6px">{html.escape(str(p.reason))}</div></div>',
        unsafe_allow_html=True)
if n_problem > 8:
    st.page_link("views/recon.py", label=f"Xem tất cả {n_problem} trường hợp ở trang Đối soát →", icon="🔁")
