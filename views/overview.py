"""Trang Tổng quan: chỉ số chính, biểu đồ trạng thái, dòng tiền theo giờ, cảnh báo nổi bật."""
import pandas as pd
import plotly.express as px
import streamlit as st

from engine import STATUS, STATUS_COLOR
from ui import fmt, state

st.title("📊 Tổng quan đối soát")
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

c = st.columns(6)
c[0].metric("Đơn hàng", f"{len(orders)}")
c[1].metric("Giao dịch", f"{len(txns)}")
c[2].metric("Khớp", f"{n_ok}", fmt.pct(n_ok, len(orders)) + " số đơn", delta_color="off", delta_arrow="off")
c[3].metric("Cần xử lý", f"{n_problem}")
c[4].metric("Cảnh báo AI", f"{n_anom}")
c[5].metric("Tiền chưa thu", fmt.vnd(unpaid), f"Lệch {fmt.vnd(diff_abs)}", delta_color="off", delta_arrow="off")

left, right = st.columns([1, 1.4])
with left:
    st.subheader("Kết quả đối soát")
    pie = counts.rename(index=STATUS).reset_index()
    pie.columns = ["Trạng thái", "Số lượng"]
    fig = px.pie(pie, names="Trạng thái", values="Số lượng", hole=0.55,
                 color="Trạng thái", color_discrete_map={STATUS[k]: v for k, v in STATUS_COLOR.items()})
    fig.update_traces(textinfo="value", sort=False)
    fig.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=320, legend=dict(orientation="v"))
    st.plotly_chart(fig, width="stretch")
with right:
    st.subheader("Tiền nhận theo giờ")
    t = txns.dropna(subset=["txn_time"]).copy()
    t["Giờ"] = t["txn_time"].dt.floor("h")
    st_map = recon.dropna(subset=["txn_id"]).set_index("txn_id")["status"]
    t["Nhóm"] = t["txn_id"].map(lambda x: "Khớp" if st_map.get(x) == "KHOP" else "Cần xem lại")
    by_h = t.groupby(["Giờ", "Nhóm"], as_index=False)["amount"].sum()
    fig2 = px.bar(by_h, x="Giờ", y="amount", color="Nhóm",
                  color_discrete_map={"Khớp": "#16a34a", "Cần xem lại": "#dc2626"},
                  labels={"amount": "Số tiền (đ)", "Giờ": ""})
    fig2.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=320, legend_title_text="", bargap=0.15)
    fig2.update_yaxes(tickformat=",.0f")
    fig2.update_xaxes(tickformat="%H:%M<br>%d/%m")
    fig2.update_layout(separators=",.")
    st.plotly_chart(fig2, width="stretch")

st.subheader("Việc cần xử lý trước")
problems = recon[recon.status != "KHOP"].copy()
order_rank = {"SAI_TIEN": 0, "TRUNG": 1, "KHONG_RO_DON": 2, "THIEU_GD": 3, "CAN_KIEM_TRA": 4}
problems["_r"] = problems["status"].map(order_rank)
problems = problems.sort_values(["_r", "record_id"]).head(8)
if problems.empty:
    st.success("Tất cả đơn hàng đều khớp với giao dịch. 🎉")
for p in problems.itertuples():
    ref = " · ".join(x for x in [f"Đơn {p.order_id}" if p.order_id else "", f"GD {p.txn_id}" if p.txn_id else ""] if x)
    amount = p.txn_amount if pd.notna(p.txn_amount) else p.order_amount
    st.markdown(f'<div class="ft-card">{fmt.badge(p.status)} &nbsp; <b>{ref}</b> · {fmt.vnd(amount)}'
                f'<div class="ft-muted" style="margin-top:6px">{p.reason}</div></div>', unsafe_allow_html=True)
if n_problem > 8:
    st.page_link("views/recon.py", label=f"Xem tất cả {n_problem} trường hợp ở trang Đối soát →")
