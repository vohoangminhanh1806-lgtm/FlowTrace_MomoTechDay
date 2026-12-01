"""Trang Dữ liệu: tải 2 file (đơn hàng + giao dịch) hoặc dùng dữ liệu mẫu, xem trước dữ liệu."""
import io
from pathlib import Path

import pandas as pd
import streamlit as st

import engine
from ui import state, theme

theme.hero("📁", "Dữ liệu đầu vào",
           "Chọn đúng danh sách đơn hàng và sao kê giao dịch để hệ thống chuẩn hóa, đối soát và phân tích.",
           "Bước 1 / 4 · Tải dữ liệu → Đối soát → Phân tích → Báo cáo")
st.caption(
    "Hỗ trợ CSV hoặc Excel. Tên cột có thể bằng tiếng Việt hoặc tiếng Anh; "
    "hãy chọn file đơn hàng ở khung bên trái và file giao dịch ở khung bên phải."
)


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def sample_bytes(kind: str, fmt: str) -> bytes:
    o, t = engine.make_sample()
    df = o if kind == "orders" else t
    if fmt == "csv":
        return df.to_csv(index=False).encode("utf-8-sig")
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    return buf.getvalue()


# ---------------------------------------------------------------- tải file
c1, c2 = st.columns(2)
with c1:
    theme.section("① File đơn hàng")
    st.caption("Danh sách đơn bán hàng: mã đơn, thời gian đặt và số tiền.")
    f_orders = st.file_uploader("Đơn hàng", type=["csv", "xlsx", "xlsm"], key="up_orders",
                                label_visibility="collapsed")
    st.caption("Cột cần có: **Mã đơn**, **Thời gian đặt**, **Số tiền** (tùy chọn: Khách hàng, Ghi chú)")
with c2:
    theme.section("② File giao dịch")
    st.caption("Sao kê/chứng từ chuyển khoản: mỗi dòng là một giao dịch.")
    f_txns = st.file_uploader("Giao dịch", type=["csv", "xlsx", "xlsm"], key="up_txns",
                              label_visibility="collapsed")
    st.caption("Cột cần có: **Mã GD**, **Thời gian**, **Số tiền**, **Nội dung CK** (tùy chọn: Người chuyển)")

if f_orders or f_txns:
    selected_orders = f_orders.name if f_orders else "chưa chọn"
    selected_txns = f_txns.name if f_txns else "chưa chọn"
    st.caption(
        f"File đơn hàng: **{selected_orders}** · "
        f"File giao dịch: **{selected_txns}**"
    )

b1, b2, _ = st.columns([1.2, 1.2, 3])
with b1:
    if st.button("Phân tích hai file đã chọn", type="primary", disabled=not (f_orders and f_txns),
                 width="stretch"):
        try:
            o = engine.read_table(f_orders)
            t = engine.read_table(f_txns)
        except Exception as e:
            st.error(f"Không đọc được file: {e}")
        else:
            if o.empty or t.empty:
                st.error("Một trong hai file không có dòng dữ liệu nào.")
            else:
                state.set_data(o, t, "upload", (f_orders.name, f_txns.name))
                st.rerun()
with b2:
    if st.button("Dùng dữ liệu mẫu", width="stretch"):
        o, t = engine.make_sample()
        state.set_data(o, t, "sample")
        st.rerun()

with st.expander("Tải file mẫu để xem định dạng / thử tải lên"):
    st.write(
        "Bộ dữ liệu mô phỏng một ngày bán hàng, gồm các tình huống: đơn chưa tìm thấy "
        "giao dịch, chuyển thiếu/thừa, nghi trùng, cần ghép thủ công, không rõ đơn, "
        "số tiền khác biệt lớn và giao dịch ngoài giờ."
    )
    d1, d2, d3, d4 = st.columns(4)
    d1.download_button("Đơn hàng (.xlsx)", sample_bytes("orders", "xlsx"), "don_hang_mau.xlsx")
    d2.download_button("Giao dịch (.xlsx)", sample_bytes("txns", "xlsx"), "giao_dich_mau.xlsx")
    d3.download_button("Đơn hàng (.csv)", sample_bytes("orders", "csv"), "don_hang_mau.csv", mime="text/csv")
    d4.download_button("Giao dịch (.csv)", sample_bytes("txns", "csv"), "giao_dich_mau.csv", mime="text/csv")
    st.write(
        "**CSV demo lưu sẵn** (8 đơn, 9 giao dịch), dùng để thử tải lên; "
        "nội dung đồng bộ với các tình huống của bộ demo."
    )
    e1, e2, _, _ = st.columns(4)
    e1.download_button("sample_orders.csv", (DATA_DIR / "sample_orders.csv").read_bytes(),
                       "sample_orders.csv", mime="text/csv")
    e2.download_button("sample_transactions.csv", (DATA_DIR / "sample_transactions.csv").read_bytes(),
                       "sample_transactions.csv", mime="text/csv")

st.divider()

# ---------------------------------------------------------------- xem dữ liệu
if not state.has_data():
    st.info("Chưa có dữ liệu. Tải 2 file ở trên hoặc bấm **Dùng dữ liệu mẫu**.")
    st.stop()

res = state.get_results()
src = "dữ liệu mẫu (mô phỏng)" if st.session_state.source == "sample" else "dữ liệu bạn tải lên"
theme.kpis([
    {"label": "Nguồn dữ liệu", "value": "Mẫu" if st.session_state.source == "sample" else "Tải lên",
     "icon": "🧪" if st.session_state.source == "sample" else "📤", "color": "#A50064", "sub": src},
    {"label": "Đơn hàng", "value": len(st.session_state.orders_raw), "icon": "🧾", "color": "#6D28D9"},
    {"label": "Giao dịch", "value": len(st.session_state.txns_raw), "icon": "💸", "color": "#0EA5E9"},
])
if st.session_state.source == "sample":
    st.caption("Nguồn hiện tại: bộ dữ liệu demo mô phỏng; không phải giao dịch thật.")
else:
    file_names = st.session_state.get("file_names", ("", ""))
    source_left, source_right = st.columns(2)
    source_left.caption(f"File đơn hàng: {file_names[0]}")
    source_right.caption(f"File giao dịch: {file_names[1]}")
if res is None:
    st.stop()

order_warns = res["warnings"]["orders"]
txn_warns = res["warnings"]["txns"]
warns = order_warns + txn_warns
theme.section("Chất lượng dữ liệu")
if warns:
    st.warning("Có cảnh báo cần xem trước khi dùng kết quả đối soát.")
    if order_warns:
        st.markdown("**File đơn hàng**")
        for warning in order_warns:
            st.markdown(f"- {warning}")
    if txn_warns:
        st.markdown("**File giao dịch**")
        for warning in txn_warns:
            st.markdown(f"- {warning}")
else:
    st.success("Chuẩn hóa hoàn tất; không có cảnh báo về số tiền, thời gian hoặc mã trùng.")

theme.section("Xem dữ liệu")
tab1, tab2, tab3, tab4 = st.tabs(["Đơn hàng (đã chuẩn hóa)", "Giao dịch (đã chuẩn hóa)", "Đơn hàng (gốc)", "Giao dịch (gốc)"])
with tab1:
    st.dataframe(res["orders"], width="stretch", hide_index=True, column_config={
        "order_id": "Mã đơn", "order_time": st.column_config.DatetimeColumn("Thời gian đặt", format="DD/MM/YYYY HH:mm"),
        "amount": st.column_config.NumberColumn("Số tiền (đ)", format="localized"), "customer": "Khách hàng", "note": "Ghi chú"})
with tab2:
    st.dataframe(res["txns"], width="stretch", hide_index=True, column_config={
        "txn_id": "Mã GD", "txn_time": st.column_config.DatetimeColumn("Thời gian", format="DD/MM/YYYY HH:mm"),
        "amount": st.column_config.NumberColumn("Số tiền (đ)", format="localized"), "content": "Nội dung CK",
        "sender": "Người chuyển", "channel": "Kênh"})
with tab3:
    st.dataframe(st.session_state.orders_raw, width="stretch", hide_index=True)
with tab4:
    st.dataframe(st.session_state.txns_raw, width="stretch", hide_index=True)
