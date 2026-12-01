"""End-to-end smoke tests for the MOMO FLOWTRACE AI data pipeline.

Run from the repository root with:
    python test_flowtrace.py
"""
import traceback
import sys

import pandas as pd

import engine
from engine import STATUS, validation

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="backslashreplace")


RECON_COLUMNS = [
    "record_id",
    "order_id",
    "txn_id",
    "status",
    "reason",
    "order_amount",
    "txn_amount",
    "amount_diff",
    "order_time",
    "txn_time",
    "time_diff_min",
    "match_score",
]
ANOMALY_COLUMNS = [
    "txn_id",
    "anomaly_score",
    "is_anomaly",
    "reasons",
    "suggestion",
]


def _normalize_sample():
    orders_raw, txns_raw = engine.make_sample()
    orders, order_warnings = engine.normalize_orders(orders_raw)
    txns, txn_warnings = engine.normalize_transactions(txns_raw)
    return orders_raw, txns_raw, orders, txns, order_warnings, txn_warnings


def test_sample_generation_normalization_and_validation():
    (
        orders_raw,
        txns_raw,
        orders,
        txns,
        order_warnings,
        txn_warnings,
    ) = _normalize_sample()

    assert not orders_raw.empty and not txns_raw.empty, "make_sample() phải tạo dữ liệu."
    assert len(orders) == len(orders_raw), "Chuẩn hóa làm thay đổi số dòng đơn hàng."
    assert len(txns) == len(txns_raw), "Chuẩn hóa làm thay đổi số dòng giao dịch."
    assert {"order_id", "order_time", "amount"}.issubset(orders.columns)
    assert {"txn_id", "txn_time", "amount", "content"}.issubset(txns.columns)
    assert pd.api.types.is_datetime64_any_dtype(orders["order_time"])
    assert pd.api.types.is_datetime64_any_dtype(txns["txn_time"])
    assert pd.api.types.is_numeric_dtype(orders["amount"])
    assert pd.api.types.is_numeric_dtype(txns["amount"])
    assert not order_warnings, f"Dữ liệu mẫu đơn hàng có cảnh báo: {order_warnings}"
    assert not txn_warnings, f"Dữ liệu mẫu giao dịch có cảnh báo: {txn_warnings}"

    validated_orders = orders.rename(
        columns={"order_time": "created_at", "note": "description"}
    )
    validated_txns = txns.rename(
        columns={
            "txn_id": "transaction_id",
            "txn_time": "transaction_time",
            "content": "description",
        }
    )
    order_validation = validation.validate_orders(validated_orders)
    txn_validation = validation.validate_transactions(validated_txns)
    assert order_validation["is_valid"], order_validation["errors"]
    assert txn_validation["is_valid"], txn_validation["errors"]


def test_sample_end_to_end_pipeline_and_output_contracts():
    _, _, orders, txns, _, _ = _normalize_sample()
    recon = engine.reconcile(orders, txns)
    anomalies = engine.detect_anomalies(txns, recon)

    assert list(recon.columns) == RECON_COLUMNS, (
        f"Cột reconcile không đúng: {recon.columns.tolist()}"
    )
    assert recon["record_id"].is_unique, "record_id phải duy nhất."
    assert len(recon) >= max(len(orders), len(txns)), (
        f"Số dòng reconcile bất hợp lý: {len(recon)}"
    )
    assert set(recon["status"]).issubset(STATUS), (
        f"Có trạng thái không được hỗ trợ: {set(recon['status']) - set(STATUS)}"
    )
    assert list(anomalies.columns) == ANOMALY_COLUMNS
    assert len(anomalies) == len(txns), (
        "detect_anomalies() phải trả đúng một dòng cho mỗi giao dịch."
    )
    assert anomalies["anomaly_score"].between(0, 1).all(), (
        "anomaly_score phải nằm trong khoảng 0..1."
    )
    flagged = anomalies["is_anomaly"]
    assert anomalies.loc[flagged, "reasons"].str.strip().ne("").all(), (
        "Cảnh báo thiếu reasons."
    )
    assert anomalies.loc[flagged, "suggestion"].str.strip().ne("").all(), (
        "Cảnh báo thiếu suggestion."
    )


def test_reconciliation_business_cases():
    orders_raw = pd.DataFrame(
        [
            ("MATCH", "28/11/2026 09:00", 100_000),
            ("MISSING", "28/11/2026 10:00", 200_000),
            ("WRONG", "28/11/2026 11:00", 300_000),
            ("DUP", "28/11/2026 12:00", 400_000),
            ("FALLBACK", "28/11/2026 15:00", 500_000),
        ],
        columns=["Mã đơn", "Thời gian đặt", "Số tiền"],
    )
    txns_raw = pd.DataFrame(
        [
            ("T-MATCH", "28/11/2026 09:05", 100_000, "Thanh toan MATCH"),
            ("T-WRONG", "28/11/2026 11:05", 290_000, "Thanh toan WRONG"),
            ("T-DUP-1", "28/11/2026 12:05", 400_000, "Thanh toan DUP"),
            ("T-DUP-2", "28/11/2026 12:07", 400_000, "Thanh toan DUP"),
            ("T-FALLBACK", "28/11/2026 15:10", 500_000, "Chuyen khoan"),
            ("T-UNKNOWN", "28/11/2026 20:00", 75_000, "Khong ro don"),
        ],
        columns=["Mã GD", "Thời gian", "Số tiền", "Nội dung CK"],
    )
    orders, _ = engine.normalize_orders(orders_raw)
    txns, _ = engine.normalize_transactions(txns_raw)
    recon = engine.reconcile(orders, txns)

    def statuses_for(order_id):
        return recon.loc[recon["order_id"] == order_id, "status"].tolist()

    assert statuses_for("MATCH") == ["KHOP"], statuses_for("MATCH")
    assert statuses_for("MISSING") == ["THIEU_GD"], statuses_for("MISSING")
    assert statuses_for("WRONG") == ["SAI_TIEN"], statuses_for("WRONG")
    assert statuses_for("DUP") == ["TRUNG", "TRUNG"], statuses_for("DUP")
    assert statuses_for("FALLBACK") == ["CAN_KIEM_TRA"], statuses_for("FALLBACK")
    assert recon.loc[recon["txn_id"] == "T-UNKNOWN", "status"].tolist() == [
        "KHONG_RO_DON"
    ]


def test_anomaly_detection_categories_and_missing_rows():
    txns = pd.DataFrame(
        [
            ("N1", 100_000, "28/11/2026 09:00"),
            ("N2", 100_000, "28/11/2026 09:05"),
            ("N3", 100_000, "28/11/2026 09:10"),
            ("BIG", 5_000_000, "28/11/2026 09:15"),
            ("EARLY", 100_000, "28/11/2026 03:15"),
            ("DUP", 100_000, "28/11/2026 09:20"),
            ("WRONG", 100_000, "28/11/2026 09:25"),
            ("UNKNOWN", 100_000, "28/11/2026 09:30"),
            ("MISSING", pd.NA, pd.NaT),
        ],
        columns=["txn_id", "amount", "txn_time"],
        index=[1, 3, 5, 7, 9, 11, 13, 15, 17],
    )
    recon = pd.DataFrame(
        [
            ("N1", "KHOP"),
            ("N2", "KHOP"),
            ("N3", "KHOP"),
            ("BIG", "SAI_TIEN"),
            ("EARLY", "KHOP"),
            ("DUP", "TRUNG"),
            ("WRONG", "SAI_TIEN"),
            ("UNKNOWN", "KHONG_RO_DON"),
        ],
        columns=["txn_id", "status"],
    )
    anomalies = engine.detect_anomalies(txns, recon).set_index("txn_id")

    for txn_id, expected in [
        ("BIG", "khác biệt đáng kể"),
        ("EARLY", "03:15"),
        ("DUP", "TRUNG"),
        ("WRONG", "SAI_TIEN"),
        ("UNKNOWN", "KHONG_RO_DON"),
        ("MISSING", "bị thiếu hoặc không hợp lệ"),
    ]:
        row = anomalies.loc[txn_id]
        assert row["is_anomaly"], f"{txn_id} phải được cảnh báo."
        assert expected in row["reasons"], (
            f"{txn_id} thiếu lý do '{expected}': {row['reasons']}"
        )
        assert row["suggestion"].strip(), f"{txn_id} thiếu đề xuất."

    assert anomalies["anomaly_score"].between(0, 1).all()


def test_invalid_and_missing_input_data():
    bad_orders_raw = pd.DataFrame(
        [("", "ngay-khong-hop-le", "khong-phai-so")],
        columns=["Mã đơn", "Thời gian đặt", "Số tiền"],
    )
    bad_orders, order_messages = engine.normalize_orders(bad_orders_raw)
    assert pd.isna(bad_orders.loc[0, "amount"]), "Số tiền sai phải được đánh dấu thiếu."
    assert pd.isna(bad_orders.loc[0, "order_time"]), "Ngày sai phải thành NaT."
    assert order_messages, "Chuẩn hóa phải trả thông báo cho dữ liệu lỗi."

    invalid_order_validation = validation.validate_orders(
        bad_orders.rename(columns={"order_time": "created_at", "note": "description"})
    )
    assert not invalid_order_validation["is_valid"]
    assert invalid_order_validation["errors"]

    bad_txns_raw = pd.DataFrame(
        [("T-BAD", "sai-ngay", "abc", "noi dung")],
        columns=["Mã GD", "Thời gian", "Số tiền", "Nội dung CK"],
    )
    bad_txns, txn_messages = engine.normalize_transactions(bad_txns_raw)
    assert pd.isna(bad_txns.loc[0, "amount"])
    assert pd.isna(bad_txns.loc[0, "txn_time"])
    assert txn_messages

    invalid_txn_validation = validation.validate_transactions(
        bad_txns.rename(
            columns={
                "txn_id": "transaction_id",
                "txn_time": "transaction_time",
                "content": "description",
            }
        )
    )
    assert not invalid_txn_validation["is_valid"]
    assert invalid_txn_validation["errors"]

    try:
        engine.normalize_orders(pd.DataFrame({"cot_khong_hop_le": [1]}))
    except ValueError as error:
        assert "Thiếu cột bắt buộc" in str(error), str(error)
    else:
        raise AssertionError("Thiếu cột bắt buộc phải báo ValueError.")


def test_substring_order_id_collision():
    short_order = pd.DataFrame(
        [("DH10", "28/11/2026 09:00", 100_000)],
        columns=["Mã đơn", "Thời gian đặt", "Số tiền"],
    )
    long_reference = pd.DataFrame(
        [("T-100", "28/11/2026 09:05", 200_000, "DH100")],
        columns=["Mã GD", "Thời gian", "Số tiền", "Nội dung CK"],
    )
    orders, _ = engine.normalize_orders(short_order)
    txns, _ = engine.normalize_transactions(long_reference)
    recon = engine.reconcile(orders, txns)
    assert not (
        (recon["order_id"] == "DH10") & (recon["txn_id"] == "T-100")
    ).any(), "DH10 không được khớp với nội dung chỉ tham chiếu DH100."

    for content in ("DH100", "Thanh toan DH100", "Thanh toan DH 100"):
        orders_raw = pd.DataFrame(
            [("DH100", "28/11/2026 09:00", 200_000)],
            columns=["Mã đơn", "Thời gian đặt", "Số tiền"],
        )
        txns_raw = pd.DataFrame(
            [("T-100", "28/11/2026 09:05", 200_000, content)],
            columns=["Mã GD", "Thời gian", "Số tiền", "Nội dung CK"],
        )
        orders, _ = engine.normalize_orders(orders_raw)
        txns, _ = engine.normalize_transactions(txns_raw)
        recon = engine.reconcile(orders, txns)
        match = recon[
            (recon["order_id"] == "DH100") & (recon["txn_id"] == "T-100")
        ]
        assert len(match) == 1 and match.iloc[0]["status"] == "KHOP", (
            f"Mã DH100 không được nhận diện từ nội dung: {content!r}"
        )

    duplicate_orders, _ = engine.normalize_orders(
        pd.DataFrame(
            [("DUP", "28/11/2026 12:00", 400_000)],
            columns=["Mã đơn", "Thời gian đặt", "Số tiền"],
        )
    )
    duplicate_txns, _ = engine.normalize_transactions(
        pd.DataFrame(
            [
                ("T-DUP-1", "28/11/2026 12:05", 400_000, "Thanh toan DUP"),
                ("T-DUP-2", "28/11/2026 12:07", 400_000, "Thanh toan DUP"),
            ],
            columns=["Mã GD", "Thời gian", "Số tiền", "Nội dung CK"],
        )
    )
    duplicate_recon = engine.reconcile(duplicate_orders, duplicate_txns)
    assert duplicate_recon["status"].tolist() == ["TRUNG", "TRUNG"], (
        "Hai giao dịch cùng mã đơn vẫn phải được phân loại TRUNG."
    )


def run_check(name, test):
    try:
        test()
    except Exception as error:
        print(f"FAIL: {name} — {type(error).__name__}: {error}")
        traceback.print_exc()
        return False
    print(f"PASS: {name}")
    return True


def main():
    checks = [
        ("Tạo mẫu, chuẩn hóa và kiểm định dữ liệu", test_sample_generation_normalization_and_validation),
        ("Pipeline mẫu và cấu trúc đầu ra", test_sample_end_to_end_pipeline_and_output_contracts),
        ("Các trạng thái đối soát nghiệp vụ", test_reconciliation_business_cases),
        ("Phân loại anomaly và dữ liệu thiếu", test_anomaly_detection_categories_and_missing_rows),
        ("Dữ liệu thiếu và sai định dạng", test_invalid_and_missing_input_data),
        ("Tránh khớp nhầm mã đơn dạng chuỗi con", test_substring_order_id_collision),
    ]
    results = [run_check(name, test) for name, test in checks]
    passed = sum(results)
    failed = len(results) - passed
    print(f"\nKết quả: {passed} PASS, {failed} FAIL / {len(results)} nhóm.")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
