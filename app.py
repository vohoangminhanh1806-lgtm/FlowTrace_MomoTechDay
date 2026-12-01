"""MOMO FLOWTRACE AI — ứng dụng web đối soát đơn hàng và giao dịch.

Chạy:  streamlit run app.py
"""
import streamlit as st
from html import escape

import engine
from ui import state, theme

st.set_page_config(page_title="MoMo FlowTrace AI", page_icon="🔎", layout="wide")

theme.inject()

pages = [
    st.Page("views/overview.py", title="Tổng quan", icon="📊", default=True),
    st.Page("views/data.py", title="Dữ liệu", icon="📁"),
    st.Page("views/recon.py", title="Đối soát", icon="🔁"),
    st.Page("views/ai.py", title="Phân tích & Copilot", icon="🧠"),
    st.Page("views/report.py", title="Báo cáo", icon="📄"),
]
nav = st.navigation(pages)

with st.sidebar:
    st.markdown(
        '<div class="ft-brand"><div class="logo">🔎</div>'
        '<div class="name">MOMO FLOWTRACE AI</div>'
        '<div class="tag">Đối chiếu đơn hàng và giao dịch; hỗ trợ rà soát, '
        'không thay thế xác nhận ngân hàng.</div></div>',
        unsafe_allow_html=True,
    )
    # Minh bạch nguồn dữ liệu (tiêu chí chấm "Tính minh bạch")
    src = st.session_state.get("source")
    if src == "sample":
        st.markdown('<div class="ft-source" style="background:rgba(251,191,36,.16);border:1px solid rgba(251,191,36,.5)">'
                    '🧪 <b>Dữ liệu mẫu (mô phỏng)</b><br>Không phải giao dịch thật.</div>', unsafe_allow_html=True)
    elif src == "upload":
        o, t = st.session_state.get("file_names", ("", ""))
        st.markdown('<div class="ft-source" style="background:rgba(56,189,248,.16);border:1px solid rgba(56,189,248,.5)">'
                    f'📤 <b>Dữ liệu người dùng tải lên</b><br>'
                    f'Đơn hàng: {escape(str(o))}<br>Giao dịch: {escape(str(t))}</div>',
                    unsafe_allow_html=True)
    else:
        st.markdown('<div class="ft-source" style="background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.2)">'
                    '📭 Chưa có dữ liệu</div>', unsafe_allow_html=True)
    if state.has_data() and st.button("↺ Xóa dữ liệu, làm lại", width="stretch"):
        state.clear_data()
        st.rerun()
    tmp = [n for n, src in engine.SOURCE.items() if src == "tam_thoi"]
    if tmp:
        st.caption("⚙️ Còn dùng bản tạm cho: " + ", ".join(tmp))

nav.run()
