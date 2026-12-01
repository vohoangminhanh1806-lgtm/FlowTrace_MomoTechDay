"""Regression tests for the generated MOMO FLOWTRACE AI demo dataset."""
import json
import sys
import unittest
from pathlib import Path

import pandas as pd
from pandas.testing import assert_frame_equal

import engine


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"


def _pipeline(orders_raw, txns_raw):
    orders, order_warnings = engine.normalize_orders(orders_raw)
    txns, txn_warnings = engine.normalize_transactions(txns_raw)
    recon = engine.reconcile(orders, txns)
    anomalies = engine.detect_anomalies(txns, recon)
    return orders, txns, recon, anomalies, order_warnings, txn_warnings


def _actual_counts(orders, txns, recon):
    txn_count = lambda status: recon.loc[
        recon["status"].eq(status), "txn_id"
    ].nunique()
    order_count = lambda status: recon.loc[
        recon["status"].eq(status), "order_id"
    ].nunique()
    return {
        "total_orders": len(orders),
        "total_transactions": len(txns),
        "matched_orders": order_count("KHOP"),
        "missing_orders": order_count("THIEU_GD"),
        "wrong_amount_transactions": txn_count("SAI_TIEN"),
        "duplicate_transactions": txn_count("TRUNG"),
        "unknown_order_transactions": txn_count("KHONG_RO_DON"),
        "needs_review_transactions": txn_count("CAN_KIEM_TRA"),
    }


class DemoDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (DATA / "demo_expected_results.json").open(encoding="utf-8") as file:
            cls.expected = json.load(file)
        cls.csv_orders = pd.read_csv(DATA / "sample_orders.csv")
        cls.csv_txns = pd.read_csv(DATA / "sample_transactions.csv")
        csv_dates = pd.to_datetime(
            pd.concat(
                [
                    cls.csv_orders["Thời gian đặt"],
                    cls.csv_txns["Thời gian"],
                ],
                ignore_index=True,
            ),
            errors="raise",
        ).dt.normalize().unique()
        if len(csv_dates) != 1:
            raise AssertionError(f"CSV demo dùng nhiều ngày: {csv_dates}")
        cls.demo_date = pd.Timestamp(csv_dates[0])

    def test_seed_reproducibility_and_csv_source_sync(self):
        orders_a, txns_a = engine.make_sample(seed=7, demo_date=self.demo_date)
        orders_b, txns_b = engine.make_sample(seed=7, demo_date=self.demo_date)
        assert_frame_equal(orders_a, orders_b)
        assert_frame_equal(txns_a, txns_b)
        assert_frame_equal(orders_a, self.csv_orders)
        assert_frame_equal(txns_a, self.csv_txns)

        default_orders, default_txns = engine.make_sample()
        today = pd.Timestamp.now().normalize()
        for frame, column in (
            (default_orders, "Thời gian đặt"),
            (default_txns, "Thời gian"),
        ):
            dates = pd.to_datetime(frame[column]).dt.normalize().unique()
            self.assertEqual(list(dates), [today])

    def test_normalization_is_clean_and_timestamps_share_demo_day(self):
        orders, txns, _, _, order_warnings, txn_warnings = _pipeline(
            self.csv_orders, self.csv_txns
        )
        self.assertFalse(order_warnings, order_warnings)
        self.assertFalse(txn_warnings, txn_warnings)
        self.assertEqual(len(orders), len(self.csv_orders))
        self.assertEqual(len(txns), len(self.csv_txns))
        self.assertTrue(orders["order_time"].notna().all())
        self.assertTrue(txns["txn_time"].notna().all())
        self.assertEqual(
            set(orders["order_time"].dt.normalize()),
            {self.demo_date},
        )
        self.assertEqual(
            set(txns["txn_time"].dt.normalize()),
            {self.demo_date},
        )

    def test_unique_source_ids_and_intentional_scenarios(self):
        orders_raw, txns_raw = engine.make_sample(
            seed=7, demo_date=self.demo_date
        )
        self.assertTrue(orders_raw["Mã đơn"].is_unique)
        self.assertTrue(txns_raw["Mã GD"].is_unique)
        orders, txns, recon, anomalies, _, _ = _pipeline(orders_raw, txns_raw)
        examples = self.expected["examples"]

        def result_rows(order_id=None, txn_id=None):
            rows = recon
            if order_id is not None:
                rows = rows[rows["order_id"].eq(order_id)]
            if txn_id is not None:
                rows = rows[rows["txn_id"].eq(txn_id)]
            return rows

        matched = examples["matched"]
        row = result_rows(matched["order_ids"][0], matched["transaction_ids"][0])
        self.assertEqual(row["status"].tolist(), ["KHOP"])

        missing = examples["missing_transaction"]["order_ids"][0]
        self.assertEqual(result_rows(order_id=missing)["status"].tolist(), ["THIEU_GD"])

        for case_name, status in (
            ("underpayment", "SAI_TIEN"),
            ("overpayment", "SAI_TIEN"),
            ("manual_review", "CAN_KIEM_TRA"),
        ):
            case = examples[case_name]
            row = result_rows(case["order_ids"][0], case["transaction_ids"][0])
            self.assertEqual(row["status"].tolist(), [status], case_name)

        duplicate = examples["suspected_duplicate"]
        duplicate_rows = result_rows(order_id=duplicate["order_ids"][0])
        self.assertEqual(
            set(duplicate_rows["txn_id"]),
            set(duplicate["transaction_ids"]),
        )
        self.assertEqual(duplicate_rows["status"].tolist(), ["TRUNG", "TRUNG"])
        all_duplicate_rows = recon[recon["status"].eq("TRUNG")]
        self.assertEqual(
            set(all_duplicate_rows["order_id"]),
            set(duplicate["order_ids"]),
        )
        self.assertEqual(
            set(all_duplicate_rows["txn_id"]),
            set(duplicate["transaction_ids"]),
        )
        self.assertIn("Nghi ngờ", " ".join(duplicate_rows["reason"]))
        self.assertNotIn("thanh toán thành công", " ".join(duplicate_rows["reason"]).lower())

        unknown_id = examples["unknown_order"]["transaction_ids"][0]
        unknown_row = result_rows(txn_id=unknown_id)
        self.assertEqual(unknown_row["status"].tolist(), ["KHONG_RO_DON"])
        self.assertTrue(unknown_row["order_id"].isna().all())

        fallback_id = examples["manual_review"]["transaction_ids"][0]
        self.assertEqual(
            result_rows(txn_id=fallback_id)["status"].tolist(),
            ["CAN_KIEM_TRA"],
        )

        anomaly_examples = examples["anomalies"]
        anomaly_by_id = anomalies.set_index("txn_id")
        for txn_id, reason in anomaly_examples.items():
            self.assertTrue(anomaly_by_id.loc[txn_id, "is_anomaly"], txn_id)
            self.assertIn(reason, anomaly_by_id.loc[txn_id, "reasons"])

        self.assertEqual(len(orders), self.expected["counts"]["total_orders"])
        self.assertEqual(len(txns), self.expected["counts"]["total_transactions"])

    def test_pipeline_counts_match_generated_expectations(self):
        orders, txns, recon, _, order_warnings, txn_warnings = _pipeline(
            self.csv_orders, self.csv_txns
        )
        self.assertFalse(order_warnings, order_warnings)
        self.assertFalse(txn_warnings, txn_warnings)
        self.assertEqual(_actual_counts(orders, txns, recon), self.expected["counts"])


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    unittest.main(verbosity=2)
