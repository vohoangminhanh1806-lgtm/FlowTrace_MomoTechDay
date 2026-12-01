"""Trang AI Analysis: cảnh báo bất thường kèm lý do + đề xuất, và AI Copilot hỏi đáp dữ liệu."""
import html

import pandas as pd
import plotly.express as px
import streamlit as st

import engine
from ui import fmt, state, theme

theme.hero(
    "🧠",
    "Phân tích & Copilot",
    "Xem cảnh báo theo quy tắc, lý do và đề xuất kiểm tra; Copilot trả lời câu hỏi dựa trên dữ liệu đang mở.",
)
if state.need_data():
    st.stop()
res = state.get_results()
if res is None:
    st.stop()

txns, recon, anom = res["txns"], res["recon"], res["anomalies"]
tab_alert, tab_chat = st.tabs(["⚠️ Phân tích cảnh báo", "💬 AI Copilot"])

# ================================================================ cảnh báo
with tab_alert:
    st.caption(
        "Điểm được tính theo quy tắc từ 0 đến 1, không phải xác suất gian lận. "
        "Ngưỡng bên dưới chỉ lọc nội dung đang hiển thị."
    )
    duplicate_txn_ids = txns.loc[
        txns["txn_id"].notna() & txns["txn_id"].duplicated(keep=False), "txn_id"
    ].unique()
    duplicate_anomaly_ids = anom.loc[
        anom["txn_id"].notna() & anom["txn_id"].duplicated(keep=False), "txn_id"
    ].unique()
    if len(duplicate_txn_ids) or len(duplicate_anomaly_ids):
        duplicated = list(duplicate_txn_ids) + list(duplicate_anomaly_ids)
        st.error(
            "Không thể ghép cảnh báo an toàn vì có txn_id trùng: "
            + ", ".join(map(str, list(dict.fromkeys(duplicated))[:5]))
        )
        st.stop()

    thr = st.slider("Ngưỡng hiển thị cảnh báo", 0.0, 1.0, 0.45, 0.05)
    keyed_txns = txns.loc[txns["txn_id"].notna()].copy()
    unkeyed_txns = txns.loc[txns["txn_id"].isna()].copy()
    keyed_anomalies = anom.loc[
        anom["txn_id"].notna(),
        ["txn_id", "is_anomaly", "anomaly_score", "reasons", "suggestion"],
    ].copy()
    data = keyed_txns.merge(
        keyed_anomalies,
        on="txn_id",
        how="left",
        validate="one_to_one",
        sort=False,
    )
    if not unkeyed_txns.empty:
        for column in ("is_anomaly", "anomaly_score", "reasons", "suggestion"):
            unkeyed_txns[column] = pd.NA
        data = pd.concat([data, unkeyed_txns], ignore_index=True, sort=False)
    data["is_anomaly"] = data["is_anomaly"].fillna(False).astype(bool)
    data["anomaly_score"] = pd.to_numeric(data["anomaly_score"], errors="coerce")
    data["reasons"] = data["reasons"].fillna("").astype(str)
    data["suggestion"] = data["suggestion"].fillna("").astype(str)
    matched = recon.dropna(subset=["txn_id"])
    status_by_txn = matched.groupby("txn_id", sort=False)["status"].agg(
        lambda statuses: statuses.iloc[0] if statuses.nunique() == 1 else "CAN_KIEM_TRA"
    )
    data["recon_status"] = data["txn_id"].map(status_by_txn).fillna("").map(fmt.status_label)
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
        reasons = "".join(
            f"<li>{html.escape(reason)}</li>"
            for reason in str(x.reasons).split("; ")
            if reason
        )
        st.markdown(f"""<div class="ft-card" style="border-left:5px solid {color}">
<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px">
<b>GD {html.escape(str(x.txn_id))} · {fmt.vnd(x.amount)} · {fmt.dt(x.txn_time)}</b>
<span style="color:{color};font-weight:700">Mức {lv} · điểm {x.anomaly_score:.2f}</span></div>
<div class="ft-muted">Nội dung CK: “{html.escape(str(x.content or ''))}” · Đối soát: {html.escape(str(x.recon_status or '—'))}</div>
<ul style="margin:8px 0 4px">{reasons or '<li>Không có lý do cụ thể</li>'}</ul>
<div>👉 <b>Đề xuất:</b> {html.escape(str(x.suggestion or '—'))}</div></div>""", unsafe_allow_html=True)

# ================================================================ copilot
with tab_chat:
    st.caption(
        "Hỏi bằng tiếng Việt về dữ liệu đang mở. Câu trả lời dựa trên kết quả pipeline; "
        "các nút gợi ý thay đổi theo những trạng thái đang có."
    )
    if "chat" not in st.session_state:
        st.session_state.chat = []
    status_counts = recon["status"].value_counts()
    suggestions = {}
    if status_counts.get("THIEU_GD", 0):
        suggestions["⏳ Đơn thiếu giao dịch"] = "Đơn nào chưa thấy giao dịch?"
    if status_counts.get("SAI_TIEN", 0):
        suggestions["💰 Giao dịch sai tiền"] = "Liệt kê giao dịch sai tiền"
    if status_counts.get("TRUNG", 0):
        suggestions["🔁 Giao dịch nghi trùng"] = "Liệt kê giao dịch nghi trùng"
    if anom["is_anomaly"].fillna(False).astype(bool).any():
        suggestions["🚨 Cảnh báo bất thường"] = "Liệt kê giao dịch bất thường"

    explainable_ids = txns["txn_id"].dropna().astype(str)
    if not explainable_ids.empty:
        suggestions[f"🔎 Giải thích {explainable_ids.iloc[0]}"] = (
            f"Giải thích giao dịch {explainable_ids.iloc[0]}"
        )
    if not suggestions:
        suggestions["🔎 Có bất thường không?"] = "Có bao nhiêu giao dịch bất thường?"

    cols = st.columns(len(suggestions))
    clicked = None
    for c, (label, full) in zip(cols, suggestions.items()):
        if c.button(label, width="stretch", help=full):
            clicked = full

    for role, text in st.session_state.chat:
        with st.chat_message(role):
            st.markdown(text)

    question = st.chat_input("Ví dụ: Liệt kê giao dịch sai tiền") or clicked
    if question:
        with st.spinner("Đang tra cứu dữ liệu và kết quả đối soát…"):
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
