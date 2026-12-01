"""Quản lý dữ liệu trong phiên làm việc và chạy pipeline của Người 1."""
import pandas as pd
import streamlit as st

import engine

KEYS = ("orders_raw", "txns_raw", "source", "file_names")


@st.cache_data(show_spinner="Đang chuẩn hóa dữ liệu và đối soát giao dịch…")
def run_pipeline(orders_raw: pd.DataFrame, txns_raw: pd.DataFrame) -> dict:
    orders, w1 = engine.normalize_orders(orders_raw)
    txns, w2 = engine.normalize_transactions(txns_raw)
    recon = engine.reconcile(orders, txns)
    anomalies = engine.detect_anomalies(txns, recon)
    return {"orders": orders, "txns": txns, "recon": recon, "anomalies": anomalies,
            "warnings": {"orders": w1, "txns": w2}}


def set_data(orders_raw, txns_raw, source: str, file_names=("", "")):
    st.session_state.orders_raw = orders_raw
    st.session_state.txns_raw = txns_raw
    st.session_state.source = source  # "sample" | "upload"
    st.session_state.file_names = file_names
    st.session_state.pop("chat", None)


def clear_data():
    for k in KEYS + ("chat",):
        st.session_state.pop(k, None)


def has_data() -> bool:
    return st.session_state.get("orders_raw") is not None and st.session_state.get("txns_raw") is not None


def get_results():
    """Trả về dict kết quả, hoặc None nếu chưa có dữ liệu / lỗi (lỗi được hiển thị luôn)."""
    if not has_data():
        return None
    try:
        return run_pipeline(st.session_state.orders_raw, st.session_state.txns_raw)
    except ValueError as e:
        st.error(f"Không xử lý được dữ liệu: {e}")
    except Exception as e:  # lỗi trong code engine → báo rõ để Người 1 sửa
        st.error(f"Lỗi khi chạy thuật toán ({type(e).__name__}): {e}")
    return None


def need_data():
    """Hiện hướng dẫn khi chưa có dữ liệu. Trả về True nếu trang nên dừng."""
    if has_data():
        return False
    st.info("Chưa có dữ liệu đầu vào. Hãy tải lên hai file hoặc chọn bộ dữ liệu mô phỏng.")
    st.markdown(
        "**MOMO FLOWTRACE AI** đối chiếu đơn hàng với giao dịch chuyển khoản, "
        "giải thích các trường hợp cần rà soát và hỗ trợ xuất báo cáo."
    )
    st.markdown(
        "**Quy trình:** 1. Tải file đơn hàng và giao dịch → "
        "2. Đối soát → 3. Xem phân tích → 4. Xuất báo cáo."
    )
    st.page_link(
        "views/data.py",
        label="Mở trang Dữ liệu để tải file",
        icon="📁",
    )
    if st.button("Dùng bộ dữ liệu mô phỏng", type="primary"):
        o, t = engine.make_sample()
        set_data(o, t, "sample")
        st.rerun()
    return True
