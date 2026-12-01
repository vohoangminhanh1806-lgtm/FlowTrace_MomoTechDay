"""Tests for the in-memory Excel reconciliation report."""
import io
import unittest

import pandas as pd
from openpyxl import load_workbook

import engine
from engine import STATUS_COLOR
from views.report_export import build_report_tables, create_excel_report


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        orders_raw, txns_raw = engine.make_sample(seed=7)
        cls.orders, _ = engine.normalize_orders(orders_raw)
        cls.txns, _ = engine.normalize_transactions(txns_raw)
        cls.recon = engine.reconcile(cls.orders, cls.txns)
        cls.anomalies = engine.detect_anomalies(cls.txns, cls.recon)
        cls.exported_at = pd.Timestamp("2026-11-29 19:30")

    def _report_inputs(self):
        txns = self.txns.iloc[::-1].copy()
        txns.index = range(100, 100 + len(txns))
        anomalies = self.anomalies.iloc[::-1].copy()
        anomalies.index = range(300, 300 + len(anomalies))

        duplicate_recon_row = (
            self.recon.loc[self.recon["txn_id"].eq("GD-DUP-1")]
            .iloc[[0]]
            .assign(status="CAN_KIEM_TRA")
        )
        recon = pd.concat([self.recon, duplicate_recon_row], ignore_index=True)
        return self.orders, txns, recon, anomalies

    def _workbook(self):
        inputs = self._report_inputs()
        data = create_excel_report(
            *inputs, "Dữ liệu mẫu (mô phỏng)", exported_at=self.exported_at
        )
        return data, load_workbook(io.BytesIO(data), data_only=True)

    def test_creates_openable_workbook_with_required_sheets(self):
        _, workbook = self._workbook()
        self.assertEqual(
            workbook.sheetnames,
            ["Tong_quan", "Chi_tiet_doi_soat", "Canh_bao", "Du_lieu_goc"],
        )
        self.assertEqual(workbook["Chi_tiet_doi_soat"].max_row, len(self.recon) + 2)
        self.assertEqual(
            [cell.value for cell in workbook["Chi_tiet_doi_soat"][1]],
            [
                "Mã dòng", "Mã đơn", "Mã giao dịch", "Trạng thái", "Lý do",
                "Tiền đơn", "Tiền nhận", "Chênh lệch", "Giờ đặt",
                "Giờ nhận tiền", "Chênh lệch thời gian (phút)", "Điểm ghép",
            ],
        )
        self.assertEqual(
            [cell.value for cell in workbook["Canh_bao"][1]],
            [
                "Mã giao dịch", "Thời gian", "Số tiền", "Nội dung chuyển khoản",
                "Trạng thái đối soát", "Điểm bất thường", "Lý do cảnh báo",
                "Đề xuất xử lý",
            ],
        )

    def test_alerts_are_joined_by_id_and_not_multiplied_by_reconciliation(self):
        orders, txns, recon, anomalies = self._report_inputs()
        tables = build_report_tables(
            orders, txns, recon, anomalies, "Dữ liệu mẫu", self.exported_at
        )
        alerts = tables["alerts"].set_index("Mã giao dịch")
        flagged_count = int(anomalies["is_anomaly"].sum())
        self.assertEqual(len(alerts), flagged_count)
        self.assertTrue(alerts.index.is_unique)
        expected_ids = set(
            anomalies.loc[anomalies["is_anomaly"], "txn_id"]
        )
        self.assertEqual(set(alerts.index), expected_ids)

        high = alerts.loc["GD-HIGH"]
        expected_reason = anomalies.loc[
            anomalies["txn_id"].eq("GD-HIGH"), "reasons"
        ].iloc[0]
        self.assertEqual(high["Số tiền"], 5_000_000)
        self.assertEqual(high["Lý do cảnh báo"], expected_reason)
        self.assertEqual(high["Trạng thái đối soát"], "Khớp (KHOP)")
        duplicate = alerts.loc["GD-DUP-1"]
        self.assertEqual(
            duplicate["Trạng thái đối soát"],
            "Giao dịch trùng (TRUNG) / Cần kiểm tra (CAN_KIEM_TRA)",
        )

    def test_summary_uses_order_and_unique_transaction_accounting(self):
        inputs = self._report_inputs()
        tables = build_report_tables(
            *inputs, "Dữ liệu mẫu", exported_at=self.exported_at
        )
        summary = tables["summary"].set_index("Chỉ tiêu")["Giá trị"]
        self.assertEqual(summary["Tên sản phẩm"], "MOMO FLOWTRACE AI")
        self.assertEqual(summary["Nguồn dữ liệu"], "Dữ liệu mẫu")
        self.assertEqual(summary["Tổng đơn hàng"], 8)
        self.assertEqual(summary["Tổng giao dịch"], 9)
        self.assertEqual(
            summary["Tổng giá trị đơn hàng"],
            float(self.orders["amount"].sum()),
        )
        self.assertEqual(
            summary["Tổng giá trị giao dịch"],
            float(self.txns["amount"].sum()),
        )
        self.assertEqual(summary["Tổng giá trị đơn THIEU_GD"], 180_000)
        self.assertEqual(
            summary["Tổng chênh lệch sai tiền (tổng |amount_diff|)"],
            25_000,
        )
        self.assertEqual(
            summary["Tổng tiền giao dịch cần rà soát (txn_id duy nhất)"],
            860_000,
        )
        self.assertEqual(
            summary["Tỷ lệ đơn khớp (số đơn KHOP / tổng số đơn hàng)"],
            3 / 8,
        )
        self.assertEqual(summary["Số giao dịch bị cảnh báo bất thường"], 7)

    def test_alert_without_matching_transaction_keeps_blank_details(self):
        orphan_anomaly = pd.DataFrame(
            [
                {
                    "txn_id": "GD-NOT-LOADED",
                    "is_anomaly": True,
                    "anomaly_score": 0.5,
                    "reasons": "Không có giao dịch nguồn",
                    "suggestion": "Kiểm tra dữ liệu nguồn",
                }
            ]
        )
        anomalies = pd.concat(
            [self.anomalies, orphan_anomaly], ignore_index=True
        )
        tables = build_report_tables(
            self.orders,
            self.txns,
            self.recon,
            anomalies,
            "Dữ liệu mẫu",
            self.exported_at,
        )
        alert = tables["alerts"].set_index("Mã giao dịch").loc["GD-NOT-LOADED"]
        self.assertTrue(pd.isna(alert["Thời gian"]))
        self.assertTrue(pd.isna(alert["Số tiền"]))
        self.assertTrue(pd.isna(alert["Trạng thái đối soát"]))

    def test_workbook_data_formats_filters_and_status_colors(self):
        _, workbook = self._workbook()
        summary = workbook["Tong_quan"]
        recon = workbook["Chi_tiet_doi_soat"]
        alerts = workbook["Canh_bao"]
        raw = workbook["Du_lieu_goc"]

        self.assertTrue(summary["A1"].font.bold)
        self.assertEqual(summary["A1"].fill.fgColor.rgb[-6:].lower(), "17365d")
        summary_rows = {
            summary.cell(row, 1).value: row
            for row in range(2, summary.max_row + 1)
        }
        self.assertEqual(
            summary.cell(summary_rows["Tổng giá trị đơn hàng"], 2).number_format,
            '#,##0 "đ"',
        )
        self.assertEqual(
            summary.cell(summary_rows["Thời điểm xuất báo cáo"], 2).number_format,
            "dd/mm/yyyy hh:mm",
        )
        self.assertEqual(
            summary.cell(
                summary_rows[
                    "Tỷ lệ đơn khớp (số đơn KHOP / tổng số đơn hàng)"
                ],
                2,
            ).number_format,
            "0.0%",
        )

        khop_row = next(
            row
            for row in range(2, recon.max_row + 1)
            if recon.cell(row, 4).value == "Khớp (KHOP)"
        )
        trung_row = next(
            row
            for row in range(2, recon.max_row + 1)
            if recon.cell(row, 4).value == "Giao dịch trùng (TRUNG)"
        )
        self.assertEqual(
            recon.cell(khop_row, 4).fill.fgColor.rgb[-6:].lower(),
            STATUS_COLOR["KHOP"].lstrip("#"),
        )
        self.assertEqual(
            recon.cell(trung_row, 4).fill.fgColor.rgb[-6:].lower(),
            STATUS_COLOR["TRUNG"].lstrip("#"),
        )
        self.assertNotEqual(
            recon.cell(khop_row, 4).fill.fgColor.rgb[-6:].lower(),
            recon.cell(trung_row, 4).fill.fgColor.rgb[-6:].lower(),
        )
        self.assertEqual(recon["I2"].number_format, "dd/mm/yyyy hh:mm")
        self.assertEqual(recon["F2"].number_format, '#,##0 "đ"')
        self.assertEqual(recon["L2"].number_format, "0.00")
        self.assertTrue(recon.auto_filter.ref)
        self.assertTrue(alerts.auto_filter.ref)
        self.assertEqual(len(raw.tables), 2)

        alert_ids = {
            alerts.cell(row, 1).value: row
            for row in range(2, alerts.max_row + 1)
        }
        high_row = alert_ids["GD-HIGH"]
        self.assertEqual(alerts.cell(high_row, 2).number_format, "dd/mm/yyyy hh:mm")
        self.assertEqual(alerts.cell(high_row, 6).number_format, "0.00")

    def test_empty_data_still_produces_valid_four_sheet_workbook(self):
        orders = pd.DataFrame(columns=["order_id", "order_time", "amount"])
        txns = pd.DataFrame(columns=["txn_id", "txn_time", "amount", "content"])
        recon = pd.DataFrame(columns=engine.reconcile(
            self.orders.iloc[:0], self.txns.iloc[:0]
        ).columns)
        anomalies = pd.DataFrame(
            columns=["txn_id", "is_anomaly", "anomaly_score", "reasons", "suggestion"]
        )
        data = create_excel_report(
            orders, txns, recon, anomalies, "Dữ liệu rỗng", self.exported_at
        )
        workbook = load_workbook(io.BytesIO(data), data_only=True)
        self.assertEqual(
            workbook.sheetnames,
            ["Tong_quan", "Chi_tiet_doi_soat", "Canh_bao", "Du_lieu_goc"],
        )
        summary = workbook["Tong_quan"]
        self.assertEqual(summary["B5"].value, 0)
        self.assertEqual(workbook["Canh_bao"].max_row, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
