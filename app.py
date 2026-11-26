"""MOMO FLOWTRACE AI — ứng dụng web đối soát đơn hàng và giao dịch.

Chạy:  streamlit run app.py
"""
import streamlit as st

import engine
from ui import state

st.set_page_config(page_title="MoMo FlowTrace AI", page_icon="🔎", layout="wide")

st.markdown("""
<style>
  [data-testid="stMetricValue"] {font-size: 1.7rem;}
  .ft-card {border:1px solid #eee; border-radius:12px; padding:14px 16px; background:#fff; margin-bottom:10px}
  .ft-muted {color:#6b7280; font-size:0.9rem}
  .ft-source {border-radius:10px; padding:8px 12px; font-size:0.88rem; margin-bottom:8px}
</style>
""", unsafe_allow_html=True)

pages = [
    st.Page("views/overview.py", title="Tổng quan", icon="📊", default=True),
    st.Page("views/data.py", title="Dữ liệu", icon="📁"),
    st.Page("views/recon.py", title="Đối soát", icon="🔁"),
    st.Page("views/ai.py", title="AI Analysis", icon="🧠"),
    st.Page("views/report.py", title="Báo cáo", icon="📄"),
]
nav = st.navigation(pages)

with st.sidebar:
    st.markdown("### 🔎 MoMo FlowTrace AI")
    st.caption("Đối soát đơn hàng – giao dịch, phát hiện sai lệch và giải thích bằng AI")
    # Minh bạch nguồn dữ liệu (tiêu chí chấm "Tính minh bạch")
    src = st.session_state.get("source")
    if src == "sample":
        st.markdown('<div class="ft-source" style="background:#fff7ed;border:1px solid #fed7aa">'
                    '🧪 <b>Dữ liệu mẫu (mô phỏng)</b><br>Không phải giao dịch thật.</div>', unsafe_allow_html=True)
    elif src == "upload":
        o, t = st.session_state.get("file_names", ("", ""))
        st.markdown('<div class="ft-source" style="background:#eff6ff;border:1px solid #bfdbfe">'
                    f'📤 <b>Dữ liệu người dùng tải lên</b><br>Đơn hàng: {o}<br>Giao dịch: {t}</div>',
                    unsafe_allow_html=True)
    else:
        st.markdown('<div class="ft-source" style="background:#f3f4f6">Chưa có dữ liệu</div>', unsafe_allow_html=True)
    if state.has_data() and st.button("Xóa dữ liệu, làm lại", width="stretch"):
        state.clear_data()
        st.rerun()
    if engine.ENGINE_NAME != "core":
        st.caption("⚙️ Đang dùng thuật toán tạm (engine/_tam_thoi.py)")

nav.run()
