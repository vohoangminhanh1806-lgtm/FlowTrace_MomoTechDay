"""Trang Dữ liệu: tải 2 file (đơn hàng + giao dịch) hoặc dùng dữ liệu mẫu, xem trước dữ liệu."""
import io

import pandas as pd
import streamlit as st

import engine
from ui import state

st.title("📁 Dữ liệu")
st.caption("Tải lên file đơn hàng và file giao dịch (Excel hoặc CSV). Hệ thống tự nhận diện tên cột tiếng Việt hoặc tiếng Anh.")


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
    st.subheader("1. File đơn hàng")
    f_orders = st.file_uploader("Đơn hàng", type=["csv", "xlsx", "xls"], key="up_orders",
                                label_visibility="collapsed")
    st.caption("Cột cần có: **Mã đơn**, **Thời gian đặt**, **Số tiền** (tùy chọn: Khách hàng, Ghi chú)")
with c2:
    st.subheader("2. File giao dịch")
    f_txns = st.file_uploader("Giao dịch", type=["csv", "xlsx", "xls"], key="up_txns",
                              label_visibility="collapsed")
    st.caption("Cột cần có: **Mã GD**, **Thời gian**, **Số tiền**, **Nội dung CK** (tùy chọn: Người chuyển)")

b1, b2, _ = st.columns([1.2, 1.2, 3])
with b1:
    if st.button("Phân tích dữ liệu đã tải", type="primary", disabled=not (f_orders and f_txns),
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
    st.write("Bộ dữ liệu mẫu mô phỏng 1 ngày bán hàng của quán cà phê, có cài sẵn các lỗi: "
             "đơn chưa thanh toán, chuyển thiếu/thừa tiền, chuyển 2 lần, nội dung không ghi mã đơn, giao dịch lạ.")
    d1, d2, d3, d4 = st.columns(4)
    d1.download_button("Đơn hàng (.xlsx)", sample_bytes("orders", "xlsx"), "don_hang_mau.xlsx")
    d2.download_button("Giao dịch (.xlsx)", sample_bytes("txns", "xlsx"), "giao_dich_mau.xlsx")
    d3.download_button("Đơn hàng (.csv)", sample_bytes("orders", "csv"), "don_hang_mau.csv", mime="text/csv")
    d4.download_button("Giao dịch (.csv)", sample_bytes("txns", "csv"), "giao_dich_mau.csv", mime="text/csv")

st.divider()

# ---------------------------------------------------------------- xem dữ liệu
if not state.has_data():
    st.info("Chưa có dữ liệu. Tải 2 file ở trên hoặc bấm **Dùng dữ liệu mẫu**.")
    st.stop()

res = state.get_results()
src = "dữ liệu mẫu (mô phỏng)" if st.session_state.source == "sample" else "dữ liệu bạn tải lên"
st.success(f"Đang dùng {src}: {len(st.session_state.orders_raw)} đơn hàng, {len(st.session_state.txns_raw)} giao dịch.")
if res is None:
    st.stop()

warns = res["warnings"]["orders"] + res["warnings"]["txns"]
if warns:
    st.warning("**Cảnh báo chất lượng dữ liệu:**\n\n" + "\n".join(f"- {w}" for w in warns))
else:
    st.caption("✅ Dữ liệu hợp lệ: không có dòng lỗi số tiền, thời gian hay trùng mã.")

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
