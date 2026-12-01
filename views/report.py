"""Trang Báo cáo: tóm tắt kết quả và xuất Excel / CSV."""
from datetime import datetime

import streamlit as st

from engine import STATUS
from ui import fmt, state, theme
from views.report_export import build_report_tables, create_excel_report


theme.hero(
    "📄",
    "Báo cáo đối soát",
    "Xem số liệu theo nguồn hiện tại, tải báo cáo Excel 4 sheet hoặc các bảng CSV để lưu và rà soát.",
)
if state.need_data():
    st.stop()
res = state.get_results()
if res is None:
    st.stop()

orders, txns, recon, anom = (
    res["orders"],
    res["txns"],
    res["recon"],
    res["anomalies"],
)
source = (
    "Dữ liệu mẫu (mô phỏng)"
    if st.session_state.source == "sample"
    else "Người dùng tải lên: " + " / ".join(st.session_state.file_names)
)
created = datetime.now()
report_tables = build_report_tables(
    orders, txns, recon, anom, source, exported_at=created
)
summary = report_tables["summary"]
summary_display = summary.copy()

def _display_value(row):
    label, value = row["Chỉ tiêu"], row["Giá trị"]
    if label == "Thời điểm xuất báo cáo":
        return fmt.dt(value)
    if label in {
        "Tổng giá trị đơn hàng",
        "Tổng giá trị giao dịch",
        "Tổng giá trị đơn THIEU_GD",
        "Tổng chênh lệch sai tiền (tổng |amount_diff|)",
        "Tổng tiền giao dịch cần rà soát (txn_id duy nhất)",
    }:
        return fmt.vnd(value)
    if "Tỷ lệ đơn khớp" in label:
        return fmt.pct(report_tables["matched_orders"], len(orders))
    return str(value)


summary_display["Giá trị"] = summary.apply(_display_value, axis=1)
counts = report_tables["status_counts"]

theme.kpis(
    [
        {"label": "Đơn hàng", "value": len(orders), "icon": "🧾", "color": "#6D28D9"},
        {
            "label": "Khớp",
            "value": int(counts.get("KHOP", 0)),
            "icon": "✅",
            "color": "#10B981",
        },
        {
            "label": "Cần xử lý",
            "value": int(len(recon) - counts.get("KHOP", 0)),
            "icon": "🛠️",
            "color": "#F59E0B",
        },
        {
            "label": "Cảnh báo",
            "value": report_tables["anomaly_count"],
            "icon": "🧠",
            "color": "#EF4444",
        },
    ]
)
theme.section("Bảng tóm tắt")
st.dataframe(summary_display, width="stretch", hide_index=True)

recon_out = report_tables["recon"]
anom_out = report_tables["alerts"]


def to_excel() -> bytes:
    return create_excel_report(
        orders, txns, recon, anom, source, exported_at=created
    )


stamp = created.strftime("%Y%m%d_%H%M")
theme.section("Tải báo cáo")
st.caption(
    "Excel gồm tổng quan, toàn bộ kết quả đối soát, cảnh báo bất thường và dữ liệu chuẩn hóa. "
    "Hai file CSV bên dưới có thể mở riêng trong Excel hoặc công cụ bảng tính."
)
c1, c2, c3 = st.columns(3)
c1.download_button(
    "⬇️ Excel (.xlsx) · 4 sheet",
    to_excel(),
    f"FlowTrace_bao_cao_{stamp}.xlsx",
    type="primary",
    width="stretch",
)
c2.download_button(
    "⬇️ Đối soát (.csv)",
    recon_out.to_csv(index=False).encode("utf-8-sig"),
    f"FlowTrace_doi_soat_{stamp}.csv",
    mime="text/csv",
    width="stretch",
)
c3.download_button(
    "⬇️ Cảnh báo (.csv)",
    anom_out.to_csv(index=False).encode("utf-8-sig"),
    f"FlowTrace_canh_bao_{stamp}.csv",
    mime="text/csv",
    width="stretch",
)
st.caption(
    "Excel gồm Tong_quan, Chi_tiet_doi_soat, Canh_bao và Du_lieu_goc. "
    "Điểm bất thường là điểm theo quy tắc, không phải xác suất gian lận."
)

with st.expander("Xem trước: các trường hợp cần xử lý"):
    st.dataframe(
        recon_out[recon_out["Trạng thái"] != f"{STATUS['KHOP']} (KHOP)"],
        width="stretch",
        hide_index=True,
    )
