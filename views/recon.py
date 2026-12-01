"""Trang Đối soát: bảng kết quả, bộ lọc theo trạng thái, chi tiết từng giao dịch."""
import html

import pandas as pd
import streamlit as st

from engine import STATUS, STATUS_COLOR
from ui import fmt, state, theme

theme.hero(
    "🔁",
    "Đối soát đơn hàng – giao dịch",
    "Lọc theo trạng thái, xem lý do ghép và hướng rà soát cho từng kết quả.",
)
if state.need_data():
    st.stop()
res = state.get_results()
if res is None:
    st.stop()

recon, anom = res["recon"], res["anomalies"]
counts = recon["status"].value_counts()
STATUS_ACTIONS = {
    "KHOP": "Mã đơn và số tiền khớp trong dữ liệu đã tải; lưu chứng từ để tra cứu khi cần.",
    "SAI_TIEN": "So sánh tiền đơn với tiền giao dịch và kiểm tra chứng từ/sao kê gốc.",
    "THIEU_GD": "Kiểm tra kỳ sao kê, tài khoản nhận và nội dung chuyển khoản. Trạng thái này không khẳng định khách chưa thanh toán.",
    "TRUNG": "Đối chiếu từng dòng trên sao kê trước khi kết luận; đây là nghi trùng, không khẳng định cả hai giao dịch thành công.",
    "KHONG_RO_DON": "Đối chiếu nội dung, thời gian và chứng từ thủ công; không tự gắn giao dịch vào đơn khi thiếu căn cứ.",
    "CAN_KIEM_TRA": "Xác minh thủ công các thông tin liên quan trước khi xác nhận trạng thái.",
}

# ---------------------------------------------------------------- bộ lọc
codes = [k for k in STATUS if k in counts.index]
f1, f2, f3 = st.columns([2.2, 1.4, 1])
with f1:
    chosen = st.multiselect("Trạng thái", codes, default=codes,
                            format_func=lambda k: f"{STATUS[k]} ({counts.get(k, 0)})")
with f2:
    q = st.text_input("Tìm mã đơn / mã GD / lý do", placeholder="VD: DH1023")
with f3:
    only_problem = st.toggle("Chỉ xem cần xử lý", value=False)

view = recon[recon["status"].isin(chosen)]
if only_problem:
    view = view[view["status"] != "KHOP"]
if q.strip():
    s = q.strip().lower()
    mask = (view["order_id"].fillna("").str.lower().str.contains(s, regex=False)
            | view["txn_id"].fillna("").str.lower().str.contains(s, regex=False)
            | view["reason"].str.lower().str.contains(s, regex=False))
    view = view[mask]

theme.kpis([{"label": STATUS[k], "value": int(counts.get(k, 0)), "icon": ic, "color": STATUS_COLOR[k]}
            for k, ic in [("KHOP", "✅"), ("SAI_TIEN", "💰"), ("THIEU_GD", "⏳"), ("TRUNG", "🔁"),
                          ("KHONG_RO_DON", "❓"), ("CAN_KIEM_TRA", "🔍")]])
st.caption(f"Hiển thị {len(view)}/{len(recon)} kết quả. Bấm vào một dòng để xem chi tiết.")
st.caption("Mỗi dòng là một kết quả đối soát; giao dịch TRUNG có thể xuất hiện ở nhiều dòng để thể hiện các tham chiếu cần rà soát.")

def _money_txt(x):  # ô trống hiện "—" thay vì "None"
    return "—" if pd.isna(x) else f"{x:,.0f}".replace(",", ".")


def _time_txt(x):
    return "—" if pd.isna(x) else pd.Timestamp(x).strftime("%d/%m %H:%M")


table = view.assign(status_label=view["status"].map(STATUS),
                    order_id=view["order_id"].fillna("—"), txn_id=view["txn_id"].fillna("—"),
                    order_amount=view["order_amount"].map(_money_txt),
                    txn_amount=view["txn_amount"].map(_money_txt),
                    amount_diff=view["amount_diff"].map(
                        lambda x: "—" if pd.isna(x) else ("+" if x > 0 else "") + _money_txt(x)),
                    order_time=view["order_time"].map(_time_txt),
                    txn_time=view["txn_time"].map(_time_txt))[
    ["record_id", "status_label", "order_id", "txn_id", "order_amount", "txn_amount", "amount_diff",
     "order_time", "txn_time", "match_score", "reason"]]
event = st.dataframe(
    table, width="stretch", hide_index=True, height=420,
    on_select="rerun", selection_mode="single-row", key="recon_table",
    column_config={
        "record_id": None,
        "status_label": "Trạng thái",
        "order_id": "Mã đơn",
        "txn_id": "Mã GD",
        "order_amount": st.column_config.TextColumn("Tiền đơn (đ)", alignment="right"),
        "txn_amount": st.column_config.TextColumn("Tiền nhận (đ)", alignment="right"),
        "amount_diff": st.column_config.TextColumn("Chênh lệch (đ)", alignment="right"),
        "order_time": st.column_config.TextColumn("Giờ đặt"),
        "txn_time": st.column_config.TextColumn("Giờ nhận tiền"),
        "match_score": st.column_config.ProgressColumn("Độ tin cậy", min_value=0, max_value=100, format="%d"),
        "reason": st.column_config.TextColumn("Lý do", width="large"),
    })

# ---------------------------------------------------------------- chi tiết
rows = event.selection.rows if event and event.selection else []
if not rows:
    st.info("👆 Chọn một dòng trong bảng để xem chi tiết đơn hàng và giao dịch.")
    st.stop()

r = view.iloc[rows[0]]
st.divider()
st.markdown(f'<div class="ft-section">Chi tiết &nbsp; {fmt.badge(r.status)}</div>', unsafe_allow_html=True)
st.markdown(f"**Lý do:** {r.reason}")
st.info(f"Hướng xử lý gợi ý: {STATUS_ACTIONS.get(r.status, 'Kiểm tra dữ liệu và chứng từ gốc.')}")

orders, txns = res["orders"], res["txns"]
cA, cB = st.columns(2)
with cA:
    theme.section("🧾 Đơn hàng")
    if pd.notna(r.order_id) and str(r.order_id).strip():
        o = orders[orders.order_id == r.order_id].iloc[0]
        customer = o.get("customer", "—")
        customer = "—" if pd.isna(customer) else str(customer)
        st.markdown(f"""<div class="ft-card">
<b>Mã đơn:</b> {html.escape(str(o.order_id))}<br><b>Thời gian đặt:</b> {fmt.dt(o.order_time)}<br>
<b>Số tiền:</b> {fmt.vnd(o.amount)}<br><b>Khách hàng:</b> {html.escape(customer)}</div>""", unsafe_allow_html=True)
    else:
        st.warning("Không có đơn hàng tương ứng.")
with cB:
    theme.section("💸 Giao dịch")
    if pd.notna(r.txn_id) and str(r.txn_id).strip():
        t = txns[txns.txn_id == r.txn_id].iloc[0]
        content = "—" if pd.isna(t.content) else str(t.content)
        sender = t.get("sender", "—")
        sender = "—" if pd.isna(sender) else str(sender)
        st.markdown(f"""<div class="ft-card">
<b>Mã GD:</b> {html.escape(str(t.txn_id))}<br><b>Thời gian:</b> {fmt.dt(t.txn_time)}<br>
<b>Số tiền:</b> {fmt.vnd(t.amount)}<br><b>Nội dung CK:</b> “{html.escape(content)}”<br>
<b>Người chuyển:</b> {html.escape(sender)}</div>""", unsafe_allow_html=True)
    else:
        st.warning("Chưa nhận được giao dịch nào cho đơn này.")

diff_color = "#10B981" if pd.isna(r.amount_diff) or r.amount_diff == 0 else "#EF4444"
theme.kpis([
    {"label": "Chênh lệch tiền", "value": fmt.signed_vnd(r.amount_diff), "icon": "⚖️", "color": diff_color},
    {"label": "Từ lúc đặt đến lúc nhận tiền", "icon": "⏱️", "color": "#0EA5E9",
     "value": "—" if pd.isna(r.time_diff_min) else f"{r.time_diff_min:.0f} phút"},
    {"label": "Độ tin cậy ghép cặp", "value": f"{r.match_score:.0f}/100", "icon": "🎯", "color": "#6D28D9"},
])

if pd.notna(r.txn_id) and str(r.txn_id).strip():
    a = anom[anom.txn_id == r.txn_id]
    if len(a) and a.iloc[0].is_anomaly:
        lv, color = fmt.severity(a.iloc[0].anomaly_score)
        st.markdown(f'<div class="ft-card" style="border-color:{color}">🧭 <b>Cảnh báo theo quy tắc – mức {lv}</b> '
                    f'(điểm {a.iloc[0].anomaly_score:.2f}, không phải xác suất gian lận)<br>'
                    f'{html.escape(str(a.iloc[0].reasons))}<br>'
                    f'<span class="ft-muted">Đề xuất: {html.escape(str(a.iloc[0].suggestion))}</span></div>',
                    unsafe_allow_html=True)

related = recon[(recon.order_id == r.order_id) & recon.order_id.notna() & (recon.record_id != r.record_id)]
if len(related):
    st.markdown("**Các giao dịch khác gắn với cùng đơn:**")
    for x in related.itertuples():
        st.markdown(f"- {fmt.badge(x.status)} GD {html.escape(str(x.txn_id))} · "
                    f"{fmt.vnd(x.txn_amount)} · {fmt.dt(x.txn_time)}",
                    unsafe_allow_html=True)
