"""Trang Báo cáo: tóm tắt kết quả và xuất Excel / CSV."""
import io
from datetime import datetime

import pandas as pd
import streamlit as st
from openpyxl.styles import Font

from engine import STATUS
from ui import fmt, state, theme

theme.hero("📄", "Báo cáo đối soát", "Tóm tắt kết quả và xuất file Excel / CSV để lưu sổ hoặc gửi kế toán.")
if state.need_data():
    st.stop()
res = state.get_results()
if res is None:
    st.stop()

orders, txns, recon, anom = res["orders"], res["txns"], res["recon"], res["anomalies"]
source = "Dữ liệu mẫu (mô phỏng)" if st.session_state.source == "sample" else \
    "Người dùng tải lên: " + " / ".join(st.session_state.file_names)
created = datetime.now().strftime("%d/%m/%Y %H:%M")

# ---------------------------------------------------------------- bảng tóm tắt
counts = recon["status"].value_counts()
summary = pd.DataFrame([
    ("Thời điểm lập báo cáo", created),
    ("Nguồn dữ liệu", source),
    ("Số đơn hàng", len(orders)),
    ("Số giao dịch", len(txns)),
    ("Tổng tiền đơn hàng", fmt.vnd(orders["amount"].sum())),
    ("Tổng tiền đã nhận", fmt.vnd(txns["amount"].sum())),
    *[(f"— {STATUS[k]}", int(counts.get(k, 0))) for k in STATUS],
    ("Tiền đơn chưa thu", fmt.vnd(recon.loc[recon.status == "THIEU_GD", "order_amount"].sum())),
    ("Tổng chênh lệch (sai số tiền)", fmt.vnd(recon.loc[recon.status == "SAI_TIEN", "amount_diff"].abs().sum())),
    ("Giao dịch bị AI cảnh báo", int(anom["is_anomaly"].sum())),
], columns=["Chỉ tiêu", "Giá trị"])
summary["Giá trị"] = summary["Giá trị"].astype(str)

theme.kpis([
    {"label": "Đơn hàng", "value": len(orders), "icon": "🧾", "color": "#6D28D9"},
    {"label": "Khớp", "value": int(counts.get("KHOP", 0)), "icon": "✅", "color": "#10B981"},
    {"label": "Cần xử lý", "value": int(len(recon) - counts.get("KHOP", 0)), "icon": "🛠️", "color": "#F59E0B"},
    {"label": "Cảnh báo AI", "value": int(anom["is_anomaly"].sum()), "icon": "🧠", "color": "#EF4444"},
])
theme.section("Bảng tóm tắt")
st.dataframe(summary, width="stretch", hide_index=True)

# ---------------------------------------------------------------- bảng xuất (tiêu đề tiếng Việt)
recon_out = recon.assign(status=recon["status"].map(STATUS)).rename(columns={
    "record_id": "Mã dòng", "order_id": "Mã đơn", "txn_id": "Mã GD", "status": "Trạng thái", "reason": "Lý do",
    "order_amount": "Tiền đơn", "txn_amount": "Tiền nhận", "amount_diff": "Chênh lệch",
    "order_time": "Giờ đặt", "txn_time": "Giờ nhận tiền", "time_diff_min": "Chênh lệch thời gian (phút)",
    "match_score": "Độ tin cậy"})
anom_out = txns.merge(anom, on="txn_id")
anom_out = anom_out[anom_out["is_anomaly"]].sort_values("anomaly_score", ascending=False)[
    ["txn_id", "txn_time", "amount", "content", "anomaly_score", "reasons", "suggestion"]].rename(columns={
        "txn_id": "Mã GD", "txn_time": "Thời gian", "amount": "Số tiền", "content": "Nội dung CK",
        "anomaly_score": "Điểm bất thường", "reasons": "Lý do", "suggestion": "Đề xuất"})


def to_excel() -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl", datetime_format="DD/MM/YYYY HH:MM") as w:
        sheets = {"Tóm tắt": summary, "Đối soát": recon_out, "Bất thường AI": anom_out,
                  "Cần xử lý": recon_out[recon_out["Trạng thái"] != STATUS["KHOP"]]}
        for name, df in sheets.items():
            df.to_excel(w, sheet_name=name, index=False)
            ws = w.sheets[name]
            ws.freeze_panes = "A2"
            for col in ws.columns:  # độ rộng cột vừa nội dung
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col[:200])
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 60)
            for cell in ws[1]:
                cell.font = Font(bold=True)
    return buf.getvalue()


stamp = datetime.now().strftime("%Y%m%d_%H%M")
theme.section("Tải báo cáo")
c1, c2, c3 = st.columns(3)
c1.download_button("⬇️ Tải báo cáo Excel (đầy đủ)", to_excel(), f"FlowTrace_bao_cao_{stamp}.xlsx",
                   type="primary", width="stretch")
c2.download_button("⬇️ Kết quả đối soát (.csv)", recon_out.to_csv(index=False).encode("utf-8-sig"),
                   f"FlowTrace_doi_soat_{stamp}.csv", mime="text/csv", width="stretch")
c3.download_button("⬇️ Cảnh báo AI (.csv)", anom_out.to_csv(index=False).encode("utf-8-sig"),
                   f"FlowTrace_canh_bao_{stamp}.csv", mime="text/csv", width="stretch")
st.caption("File Excel gồm 4 sheet: Tóm tắt, Đối soát, Bất thường AI, Cần xử lý.")

with st.expander("Xem trước: các trường hợp cần xử lý"):
    st.dataframe(recon_out[recon_out["Trạng thái"] != STATUS["KHOP"]], width="stretch", hide_index=True)
