"""Trang AI Analysis: cảnh báo bất thường kèm lý do + đề xuất, và AI Copilot hỏi đáp dữ liệu."""
import pandas as pd
import plotly.express as px
import streamlit as st

import engine
from ui import fmt, state, theme

theme.hero("🧠", "AI Analysis", "AI chấm điểm mức độ bất thường của từng giao dịch, giải thích lý do và trả lời câu hỏi của chủ cửa hàng.")
if state.need_data():
    st.stop()
res = state.get_results()
if res is None:
    st.stop()

txns, recon, anom = res["txns"], res["recon"], res["anomalies"]
tab_alert, tab_chat = st.tabs(["⚠️ Cảnh báo bất thường", "💬 AI Copilot"])

# ================================================================ cảnh báo
with tab_alert:
    st.caption("Mô hình chấm điểm mỗi giao dịch từ 0 (bình thường) đến 1 (rất bất thường). "
               "Kéo ngưỡng để xem nhiều hay ít cảnh báo hơn.")
    thr = st.slider("Ngưỡng cảnh báo", 0.0, 1.0, 0.45, 0.05)
    data = txns.merge(anom, on="txn_id", how="left")
    st_map = recon.dropna(subset=["txn_id"]).set_index("txn_id")["status"]
    data["recon_status"] = data["txn_id"].map(lambda x: fmt.status_label(st_map.get(x, "")))
    flagged = data[data["anomaly_score"] >= thr].sort_values("anomaly_score", ascending=False)

    levels = flagged["anomaly_score"].map(lambda s: fmt.severity(s)[0]).value_counts()
    theme.kpis([
        {"label": "Giao dịch được chấm điểm", "value": len(data), "icon": "🧮", "color": "#6D28D9"},
        {"label": "Mức cao", "value": int(levels.get("Cao", 0)), "icon": "🚨", "color": "#EF4444"},
        {"label": "Mức trung bình", "value": int(levels.get("Trung bình", 0)), "icon": "⚠️", "color": "#F59E0B"},
        {"label": "Mức thấp", "value": int(levels.get("Thấp", 0)), "icon": "🔎", "color": "#64748B"},
    ])

    plot = data.dropna(subset=["txn_time"]).assign(
        Nhóm=lambda d: d["anomaly_score"].map(lambda s: "Bị cảnh báo" if s >= thr else "Bình thường"))
    fig = px.scatter(plot, x="txn_time", y="amount", color="Nhóm", size=plot["anomaly_score"].clip(lower=0.05),
                     size_max=22, hover_data={"txn_id": True, "content": True, "reasons": True, "anomaly_score": ":.2f", "Nhóm": False},
                     color_discrete_map={"Bị cảnh báo": "#EF4444", "Bình thường": "#C4B5FD"},
                     labels={"txn_time": "Thời gian", "amount": "Số tiền (đ)", "content": "Nội dung",
                             "reasons": "Lý do", "anomaly_score": "Điểm", "txn_id": "Mã GD"})
    theme.style_fig(fig, 340)
    fig.update_traces(marker=dict(line=dict(color="#fff", width=1), opacity=0.9))
    fig.update_yaxes(tickformat=",.0f")
    fig.update_xaxes(tickformat="%H:%M<br>%d/%m")
    fig.update_layout(separators=",.")
    st.plotly_chart(fig, width="stretch")

    theme.section(f"{len(flagged)} giao dịch cần kiểm tra")
    if flagged.empty:
        st.success("Không có giao dịch nào vượt ngưỡng.")
    for x in flagged.itertuples():
        lv, color = fmt.severity(x.anomaly_score)
        reasons = "".join(f"<li>{r}</li>" for r in str(x.reasons).split("; ") if r)
        st.markdown(f"""<div class="ft-card" style="border-left:5px solid {color}">
<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px">
<b>GD {x.txn_id} · {fmt.vnd(x.amount)} · {fmt.dt(x.txn_time)}</b>
<span style="color:{color};font-weight:700">Mức {lv} · điểm {x.anomaly_score:.2f}</span></div>
<div class="ft-muted">Nội dung CK: “{x.content}” · Đối soát: {x.recon_status or '—'}</div>
<ul style="margin:8px 0 4px">{reasons or '<li>Không có lý do cụ thể</li>'}</ul>
<div>👉 <b>Đề xuất:</b> {x.suggestion or '—'}</div></div>""", unsafe_allow_html=True)

# ================================================================ copilot
with tab_chat:
    st.caption("Hỏi bằng tiếng Việt về dữ liệu đang mở. AI chỉ trả lời dựa trên dữ liệu đã tải lên.")
    if "chat" not in st.session_state:
        st.session_state.chat = []
    suggestions = {  # nhãn nút ngắn → câu hỏi đầy đủ
        "📋 Tổng quan": "Tổng quan hôm nay thế nào?",
        "🔁 Giao dịch trùng": "Có giao dịch nào bị trùng không?",
        "⏳ Đơn chưa thanh toán": "Đơn nào chưa thanh toán?",
        "💰 Chuyển sai tiền": "Đơn nào khách chuyển sai tiền?",
        "🚨 Bất thường nhất": "Giao dịch nào bất thường nhất?",
    }
    cols = st.columns(len(suggestions))
    clicked = None
    for c, (label, full) in zip(cols, suggestions.items()):
        if c.button(label, width="stretch", help=full):
            clicked = full

    for role, text in st.session_state.chat:
        with st.chat_message(role):
            st.markdown(text)

    question = st.chat_input("Ví dụ: Tổng số tiền khách chuyển thiếu là bao nhiêu?") or clicked
    if question:
        with st.spinner("AI đang phân tích…"):
            try:
                answer = engine.copilot(question, {"orders": res["orders"], "txns": txns,
                                                   "recon": recon, "anomalies": anom})
            except Exception as e:
                answer = f"Xin lỗi, AI Copilot đang gặp lỗi: {e}"
        st.session_state.chat += [("user", question), ("assistant", answer)]
        st.rerun()  # vẽ lại để câu hỏi/trả lời nằm trên ô nhập
    if st.session_state.chat and st.button("Xóa cuộc trò chuyện"):
        st.session_state.chat = []
        st.rerun()
