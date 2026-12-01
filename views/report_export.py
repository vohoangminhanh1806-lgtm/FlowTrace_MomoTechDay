"""Pure helpers for building the downloadable reconciliation report."""
import io

import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from engine import STATUS, STATUS_COLOR


RECON_COLUMNS = [
    "record_id", "order_id", "txn_id", "status", "reason",
    "order_amount", "txn_amount", "amount_diff", "order_time",
    "txn_time", "time_diff_min", "match_score",
]
ALERT_REVIEW_STATUSES = {"TRUNG", "SAI_TIEN", "KHONG_RO_DON", "CAN_KIEM_TRA"}
MONEY_FORMAT = '#,##0 "đ"'
DATETIME_FORMAT = "dd/mm/yyyy hh:mm"


def _frame_with_columns(frame, columns, name):
    if frame is None:
        frame = pd.DataFrame(columns=columns)
    if not isinstance(frame, pd.DataFrame):
        raise TypeError(f"{name} phải là pandas.DataFrame.")
    missing = [column for column in columns if column not in frame.columns]
    if missing and not frame.empty:
        raise ValueError(f"{name} thiếu cột bắt buộc: {', '.join(missing)}")
    result = frame.copy()
    for column in missing:
        result[column] = pd.Series(index=result.index, dtype="object")
    return result


def _assert_unique_ids(frame, name):
    identifiers = frame["txn_id"].dropna()
    duplicates = identifiers[identifiers.duplicated()].unique().tolist()
    if duplicates:
        display = ", ".join(map(str, duplicates[:5]))
        raise ValueError(f"{name} có txn_id trùng, không thể ghép an toàn: {display}")


def _is_true(value):
    if pd.isna(value):
        return False
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    return str(value).strip().casefold() in {"true", "1"}


def _sum_numeric(series):
    return float(pd.to_numeric(series, errors="coerce").fillna(0).sum())


def _status_text(code):
    if pd.isna(code):
        return ""
    text = str(code)
    label = STATUS.get(text, text)
    return f"{label} ({text})"


def _aggregate_statuses(recon):
    statuses = recon.loc[recon["txn_id"].notna(), ["txn_id", "status"]]
    statuses = statuses.dropna(subset=["status"])

    def combine(values):
        labels = dict.fromkeys(_status_text(value) for value in values)
        return " / ".join(labels)

    return (
        statuses.groupby("txn_id", sort=False)["status"]
        .agg(combine)
        .rename("reconciliation_status")
        .reset_index()
    )


def _build_alerts(txns, anomalies, recon):
    _assert_unique_ids(txns, "txns")
    _assert_unique_ids(anomalies, "anomalies")
    flagged = anomalies.loc[
        anomalies["is_anomaly"].map(_is_true),
        ["txn_id", "anomaly_score", "reasons", "suggestion"],
    ].copy()
    transaction_details = txns[
        ["txn_id", "txn_time", "amount", "content"]
    ].copy()

    keyed_flags = flagged.loc[flagged["txn_id"].notna()]
    unkeyed_flags = flagged.loc[flagged["txn_id"].isna()].copy()
    keyed_transactions = transaction_details.loc[
        transaction_details["txn_id"].notna()
    ]
    alerts = keyed_flags.merge(
        keyed_transactions,
        on="txn_id",
        how="left",
        validate="one_to_one",
        sort=False,
    )
    if not unkeyed_flags.empty:
        for column in ("txn_time", "amount", "content"):
            unkeyed_flags[column] = pd.NA
        alerts = pd.concat([alerts, unkeyed_flags], ignore_index=True, sort=False)

    alerts = alerts.merge(
        _aggregate_statuses(recon),
        on="txn_id",
        how="left",
        validate="many_to_one",
        sort=False,
    )
    alerts = alerts.sort_values(
        "anomaly_score", ascending=False, na_position="last", kind="stable"
    )
    alerts = alerts.rename(
        columns={
            "txn_id": "Mã giao dịch",
            "txn_time": "Thời gian",
            "amount": "Số tiền",
            "content": "Nội dung chuyển khoản",
            "reconciliation_status": "Trạng thái đối soát",
            "anomaly_score": "Điểm bất thường",
            "reasons": "Lý do cảnh báo",
            "suggestion": "Đề xuất xử lý",
        }
    )
    return alerts[
        [
            "Mã giao dịch", "Thời gian", "Số tiền", "Nội dung chuyển khoản",
            "Trạng thái đối soát", "Điểm bất thường", "Lý do cảnh báo",
            "Đề xuất xử lý",
        ]
    ].reset_index(drop=True)


def build_report_tables(orders, txns, recon, anomalies, source, exported_at=None):
    """Prepare all report tables without depending on Streamlit state."""
    orders = _frame_with_columns(
        orders, ["order_id", "order_time", "amount"], "orders"
    )
    txns = _frame_with_columns(
        txns, ["txn_id", "txn_time", "amount", "content"], "txns"
    )
    recon = _frame_with_columns(recon, RECON_COLUMNS, "recon")
    anomalies = _frame_with_columns(
        anomalies,
        ["txn_id", "is_anomaly", "anomaly_score", "reasons", "suggestion"],
        "anomalies",
    )
    _assert_unique_ids(txns, "txns")
    _assert_unique_ids(anomalies, "anomalies")

    status_counts = recon["status"].value_counts(dropna=True)
    ordered_statuses = list(STATUS) + sorted(
        set(status_counts.index).difference(STATUS)
    )
    status_rows = [
        (f"Số dòng đối soát — {_status_text(code)}", int(status_counts.get(code, 0)))
        for code in ordered_statuses
    ]
    matched_orders = recon.loc[
        recon["status"].eq("KHOP"), "order_id"
    ].dropna().nunique()
    matched_rate = matched_orders / len(orders) if len(orders) else None
    missing_order_total = _sum_numeric(
        recon.loc[recon["status"].eq("THIEU_GD"), "order_amount"]
    )
    wrong_amount_difference = _sum_numeric(
        pd.to_numeric(
            recon.loc[recon["status"].eq("SAI_TIEN"), "amount_diff"],
            errors="coerce",
        ).abs()
    )
    review_ids = (
        recon.loc[recon["status"].isin(ALERT_REVIEW_STATUSES), "txn_id"]
        .dropna()
        .drop_duplicates()
    )
    review_amount = _sum_numeric(
        txns.loc[txns["txn_id"].isin(review_ids), "amount"]
    )
    anomaly_flags = anomalies["is_anomaly"].map(_is_true)

    exported_at = pd.Timestamp.now() if exported_at is None else pd.Timestamp(exported_at)
    summary_rows = [
        ("Tên sản phẩm", "MOMO FLOWTRACE AI"),
        ("Thời điểm xuất báo cáo", exported_at.to_pydatetime()),
        ("Nguồn dữ liệu", source),
        ("Tổng đơn hàng", int(len(orders))),
        ("Tổng giao dịch", int(len(txns))),
        ("Tổng giá trị đơn hàng", _sum_numeric(orders["amount"])),
        ("Tổng giá trị giao dịch", _sum_numeric(txns["amount"])),
        ("Tỷ lệ đơn khớp (số đơn KHOP / tổng số đơn hàng)", matched_rate),
        *status_rows,
        ("Tổng giá trị đơn THIEU_GD", missing_order_total),
        ("Tổng chênh lệch sai tiền (tổng |amount_diff|)", wrong_amount_difference),
        ("Tổng tiền giao dịch cần rà soát (txn_id duy nhất)", review_amount),
        ("Số giao dịch bị cảnh báo bất thường", int(anomaly_flags.sum())),
        (
            "Ghi chú điểm bất thường",
            "Điểm theo quy tắc; không phải xác suất gian lận.",
        ),
    ]
    summary = pd.DataFrame(summary_rows, columns=["Chỉ tiêu", "Giá trị"])

    recon_out = recon.copy()
    status_codes = recon_out["status"].copy()
    recon_out["status"] = recon_out["status"].map(_status_text)
    recon_out = recon_out.rename(
        columns={
            "record_id": "Mã dòng",
            "order_id": "Mã đơn",
            "txn_id": "Mã giao dịch",
            "status": "Trạng thái",
            "reason": "Lý do",
            "order_amount": "Tiền đơn",
            "txn_amount": "Tiền nhận",
            "amount_diff": "Chênh lệch",
            "order_time": "Giờ đặt",
            "txn_time": "Giờ nhận tiền",
            "time_diff_min": "Chênh lệch thời gian (phút)",
            "match_score": "Điểm ghép",
        }
    )
    recon_out = recon_out[
        [
            "Mã dòng", "Mã đơn", "Mã giao dịch", "Trạng thái", "Lý do",
            "Tiền đơn", "Tiền nhận", "Chênh lệch", "Giờ đặt", "Giờ nhận tiền",
            "Chênh lệch thời gian (phút)", "Điểm ghép",
        ]
    ]
    alerts = _build_alerts(txns, anomalies, recon)

    return {
        "summary": summary,
        "recon": recon_out,
        "alerts": alerts,
        "orders": orders,
        "txns": txns,
        "recon_status_codes": status_codes.tolist(),
        "status_counts": {code: int(status_counts.get(code, 0)) for code in ordered_statuses},
        "matched_orders": int(matched_orders),
        "anomaly_count": int(anomaly_flags.sum()),
    }


def _add_table(ws, name, frame, header_row):
    if frame.empty or not frame.columns.is_unique:
        return
    last_row = header_row + len(frame)
    last_col = get_column_letter(len(frame.columns))
    table = Table(
        displayName=name,
        ref=f"A{header_row}:{last_col}{last_row}",
    )
    table.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    ws.add_table(table)


def _format_sheet(ws, max_width=48):
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A2"
    header_fill = PatternFill("solid", fgColor="17365D")
    header_font = Font(name="Aptos", color="FFFFFF", bold=True)
    body_font = Font(name="Aptos", size=10, color="243247")
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 30

    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.font = body_font
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    for cells in ws.columns:
        letter = get_column_letter(cells[0].column)
        longest = max(
            (
                len(str(cell.value))
                for cell in cells[:200]
                if cell.value is not None
            ),
            default=0,
        )
        ws.column_dimensions[letter].width = min(max(12, longest + 2), max_width)

    for column in ws.iter_cols():
        header = str(column[0].value or "")
        for cell in column[1:]:
            if header in {"Giờ đặt", "Giờ nhận tiền", "Thời gian"} or header in {
                "order_time", "txn_time", "created_at", "transaction_time",
            }:
                cell.number_format = DATETIME_FORMAT
            elif header in {
                "Tiền đơn", "Tiền nhận", "Chênh lệch", "Số tiền", "amount",
            }:
                cell.number_format = MONEY_FORMAT
            elif header in {"Điểm bất thường", "Điểm ghép"}:
                cell.number_format = "0.00"
            elif header == "Chênh lệch thời gian (phút)":
                cell.number_format = "0.0"
            elif isinstance(cell.value, (int, float, np.number)):
                cell.alignment = Alignment(horizontal="right", vertical="top")

    if ws.max_row > 1 and ws.max_column > 0:
        ws.auto_filter.ref = ws.dimensions


def _color_status_cell(cell, code):
    color = STATUS_COLOR.get(code)
    if color:
        cell.fill = PatternFill("solid", fgColor=color.lstrip("#"))
        cell.font = Font(name="Aptos", color="FFFFFF", bold=True)


def _format_summary(ws):
    _format_sheet(ws, max_width=54)
    for row in range(2, ws.max_row + 1):
        label = str(ws.cell(row, 1).value or "")
        value = ws.cell(row, 2)
        ws.cell(row, 1).font = Font(name="Aptos", bold=True, color="243247")
        value.font = Font(name="Aptos", bold=True, color="243247")
        if label == "Thời điểm xuất báo cáo":
            value.number_format = DATETIME_FORMAT
        elif "Tỷ lệ đơn khớp" in label:
            value.number_format = "0.0%"
        elif label in {
            "Tổng giá trị đơn hàng",
            "Tổng giá trị giao dịch",
            "Tổng giá trị đơn THIEU_GD",
            "Tổng chênh lệch sai tiền (tổng |amount_diff|)",
            "Tổng tiền giao dịch cần rà soát (txn_id duy nhất)",
        }:
            value.number_format = MONEY_FORMAT
        if label.startswith("Số dòng đối soát — "):
            code = next(
                (key for key, name in STATUS.items() if f"({key})" in label),
                None,
            )
            _color_status_cell(value, code)


def _format_reconciliation(ws, status_codes):
    _format_sheet(ws)
    status_column = 4
    for row_number, code in enumerate(status_codes, start=2):
        _color_status_cell(ws.cell(row_number, status_column), code)


def _format_alerts(ws):
    _format_sheet(ws)
    for row in range(2, ws.max_row + 1):
        text = str(ws.cell(row, 5).value or "")
        code = next(
            (key for key in STATUS if f"({key})" in text),
            None,
        )
        _color_status_cell(ws.cell(row, 5), code)


def _format_raw_data(ws, orders, txns):
    ws.sheet_view.showGridLines = False
    order_header_row = 2
    txns_title_row = len(orders) + 4
    txns_header_row = txns_title_row + 1
    order_title = ws.cell(1, 1)
    txn_title = ws.cell(txns_title_row, 1)
    title_fill = PatternFill("solid", fgColor="17365D")
    title_font = Font(name="Aptos", color="FFFFFF", bold=True, size=11)
    for title, width in (
        (order_title, len(orders.columns)),
        (txn_title, len(txns.columns)),
    ):
        title.fill = title_fill
        title.font = title_font
        title.alignment = Alignment(vertical="center")
        if width > 1:
            ws.merge_cells(
                start_row=title.row,
                start_column=1,
                end_row=title.row,
                end_column=width,
            )
    ws.row_dimensions[1].height = 24
    ws.row_dimensions[txns_title_row].height = 24
    ws.freeze_panes = "A3"
    _add_table(ws, "NormalizedOrders", orders, order_header_row)
    _add_table(ws, "NormalizedTransactions", txns, txns_header_row)
    for cells in ws.columns:
        letter = get_column_letter(cells[0].column)
        longest = max(
            (len(str(cell.value)) for cell in cells[:200] if cell.value is not None),
            default=0,
        )
        ws.column_dimensions[letter].width = min(max(12, longest + 2), 42)
        for cell in cells:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    for column_number, name in enumerate(orders.columns, start=1):
        number_format = (
            DATETIME_FORMAT
            if name in {"order_time", "created_at"}
            else MONEY_FORMAT if name == "amount" else None
        )
        if number_format:
            for row_number in range(
                order_header_row + 1,
                order_header_row + len(orders) + 1,
            ):
                ws.cell(row_number, column_number).number_format = number_format
    for column_number, name in enumerate(txns.columns, start=1):
        number_format = (
            DATETIME_FORMAT
            if name in {"txn_time", "transaction_time"}
            else MONEY_FORMAT if name == "amount" else None
        )
        if number_format:
            for row_number in range(
                txns_header_row + 1,
                txns_header_row + len(txns) + 1,
            ):
                ws.cell(row_number, column_number).number_format = number_format
    for header_row in (order_header_row, txns_header_row):
        for cell in ws[header_row]:
            cell.fill = PatternFill("solid", fgColor="5B7898")
            cell.font = Font(name="Aptos", color="FFFFFF", bold=True)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[header_row].height = 28


def create_excel_report(orders, txns, recon, anomalies, source, exported_at=None):
    """Build the four-sheet workbook in memory and return its XLSX bytes."""
    tables = build_report_tables(
        orders, txns, recon, anomalies, source, exported_at=exported_at
    )
    buffer = io.BytesIO()
    with pd.ExcelWriter(
        buffer,
        engine="openpyxl",
        datetime_format=DATETIME_FORMAT,
        date_format="dd/mm/yyyy",
    ) as writer:
        tables["summary"].to_excel(writer, sheet_name="Tong_quan", index=False)
        tables["recon"].to_excel(
            writer, sheet_name="Chi_tiet_doi_soat", index=False
        )
        tables["alerts"].to_excel(writer, sheet_name="Canh_bao", index=False)

        sheet_name = "Du_lieu_goc"
        tables["orders"].to_excel(
            writer, sheet_name=sheet_name, index=False, startrow=1
        )
        data_ws = writer.sheets[sheet_name]
        data_ws.cell(1, 1, "ĐƠN HÀNG ĐÃ CHUẨN HÓA")
        txns_title_row = len(tables["orders"]) + 4
        data_ws.cell(txns_title_row, 1, "GIAO DỊCH ĐÃ CHUẨN HÓA")
        tables["txns"].to_excel(
            writer,
            sheet_name=sheet_name,
            index=False,
            startrow=txns_title_row,
        )

        _format_summary(writer.sheets["Tong_quan"])
        _format_reconciliation(
            writer.sheets["Chi_tiet_doi_soat"], tables["recon_status_codes"]
        )
        _format_alerts(writer.sheets["Canh_bao"])
        _format_raw_data(data_ws, tables["orders"], tables["txns"])

    return buffer.getvalue()
