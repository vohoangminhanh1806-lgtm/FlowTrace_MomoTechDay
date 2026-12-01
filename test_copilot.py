"""Focused tests for the data-driven Vietnamese Copilot.

Run from the repository root with:
    python test_copilot.py
"""
import traceback
import sys

import pandas as pd

import engine

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="backslashreplace")


def test_anomaly_count_today():
    today = pd.Timestamp.now().normalize()
    txns = pd.DataFrame(
        [
            ("YESTERDAY", today - pd.Timedelta(days=1)),
            ("TODAY", today + pd.Timedelta(hours=9)),
        ],
        columns=["txn_id", "txn_time"],
    )
    anomalies = pd.DataFrame(
        [
            ("TODAY", True, 0.8, "Số tiền bất thường"),
            ("YESTERDAY", True, 0.9, "Giao dịch ngoài giờ"),
        ],
        columns=["txn_id", "is_anomaly", "anomaly_score", "reasons"],
    )
    answer = engine.copilot(
        "Hôm nay có bao nhiêu giao dịch bất thường?",
        {"txns": txns, "anomalies": anomalies},
    )
    assert "1 giao dịch bất thường" in answer, answer
    assert today.strftime("%d/%m/%Y") in answer, answer


def test_missing_order_listing():
    recon = pd.DataFrame(
        [
            ("DH-MISS-1", "THIEU_GD", 120_000),
            ("DH-MISS-2", "THIEU_GD", 80_000),
            ("DH-PAID", "KHOP", 50_000),
        ],
        columns=["order_id", "status", "order_amount"],
    )
    answer = engine.copilot(
        "Đơn nào chưa thấy chuyển khoản?",
        {"recon": recon},
    )
    assert "DH-MISS-1" in answer and "DH-MISS-2" in answer, answer
    assert "200.000" in answer, answer
    assert "chưa tìm thấy giao dịch tương ứng" in answer, answer
    assert "chưa thanh toán" not in answer.lower(), answer


def test_explain_existing_transaction():
    data = {
        "txns": pd.DataFrame(
            [("TXN001", 95_000)],
            columns=["txn_id", "amount"],
        ),
        "recon": pd.DataFrame(
            [("TXN001", "SAI_TIEN", "Số tiền không khớp")],
            columns=["txn_id", "status", "reason"],
        ),
        "anomalies": pd.DataFrame(
            [("TXN001", True, 0.85, "Giá trị khác biệt", "Đối chiếu chứng từ")],
            columns=["txn_id", "is_anomaly", "anomaly_score", "reasons", "suggestion"],
        ),
    }
    answer = engine.copilot("Tại sao mã TXN001 bị đánh dấu?", data)
    for expected in (
        "TXN001",
        "95.000",
        "SAI_TIEN",
        "Giá trị khác biệt",
        "Số tiền không khớp",
        "Đối chiếu chứng từ",
        "0.85",
    ):
        assert expected in answer, answer


def test_unknown_transaction_is_not_invented():
    data = {
        "txns": pd.DataFrame([("TXN001", 95_000)], columns=["txn_id", "amount"]),
        "anomalies": pd.DataFrame(
            [("TXN001", True)], columns=["txn_id", "is_anomaly"]
        ),
    }
    answer = engine.copilot("Giải thích giao dịch TXN999", data)
    assert "Không tìm thấy mã giao dịch TXN999" in answer, answer


def test_review_total_deduplicates_transaction_ids():
    data = {
        "txns": pd.DataFrame(
            [
                ("T-DUP", 1_000),
                ("T-DUP", 1_000),
                ("T-WRONG", 250),
                ("T-UNKNOWN", 75),
                ("T-CHECK", 10),
            ],
            columns=["txn_id", "amount"],
        ),
        "recon": pd.DataFrame(
            [
                ("T-DUP", "TRUNG", None, None),
                ("T-DUP", "TRUNG", None, None),
                ("T-WRONG", "SAI_TIEN", None, None),
                ("T-UNKNOWN", "KHONG_RO_DON", None, None),
                ("T-CHECK", "CAN_KIEM_TRA", None, None),
                (None, "THIEU_GD", "DH-MISS", 500),
            ],
            columns=["txn_id", "status", "order_id", "order_amount"],
        ),
    }
    answer = engine.copilot("Tổng số tiền cần kiểm tra là bao nhiêu?", data)
    assert "1.335 đ" in answer, answer
    assert "4 mã giao dịch duy nhất" in answer, answer
    for status in ("TRUNG", "SAI_TIEN", "KHONG_RO_DON", "CAN_KIEM_TRA"):
        assert status in answer, answer


def test_missing_order_value_is_reported_separately():
    recon = pd.DataFrame(
        [
            ("T1", "SAI_TIEN", None, None),
            (None, "THIEU_GD", "DH-MISS", 500_000),
        ],
        columns=["txn_id", "status", "order_id", "order_amount"],
    )
    txns = pd.DataFrame([("T1", 50_000)], columns=["txn_id", "amount"])
    answer = engine.copilot(
        "Tổng giá trị đơn hàng chưa tìm thấy giao dịch",
        {"recon": recon, "txns": txns},
    )
    assert "DH-MISS" in answer and "500.000" in answer, answer
    assert "tách riêng" in answer, answer


def test_duplicate_transaction_question():
    data = {
        "txns": pd.DataFrame(
            [("T-DUP-1", 100), ("T-DUP-2", 100)],
            columns=["txn_id", "amount"],
        ),
        "recon": pd.DataFrame(
            [("T-DUP-1", "TRUNG"), ("T-DUP-2", "TRUNG")],
            columns=["txn_id", "status"],
        ),
    }
    answer = engine.copilot("Cho mình xem các giao dịch nghi trùng.", data)
    assert "2 giao dịch" in answer, answer
    assert "T-DUP-1" in answer and "T-DUP-2" in answer, answer


def test_unsupported_question_has_guidance():
    answer = engine.copilot(
        "Thời tiết ngày mai thế nào?",
        {"orders": pd.DataFrame(), "txns": pd.DataFrame()},
    )
    assert "Mình có thể trả lời" in answer, answer
    assert "đơn THIEU_GD" in answer, answer


def test_empty_malformed_and_missing_columns():
    empty_answer = engine.copilot(
        "Có bao nhiêu giao dịch bất thường?",
        {
            "anomalies": pd.DataFrame(columns=["txn_id", "is_anomaly"]),
        },
    )
    assert "0 giao dịch bất thường" in empty_answer, empty_answer

    missing_columns_answer = engine.copilot(
        "Có giao dịch bất thường không?",
        {"anomalies": pd.DataFrame({"code": ["X"]})},
    )
    assert "thiếu cột" in missing_columns_answer, missing_columns_answer

    malformed_answer = engine.copilot(
        "Giải thích giao dịch TXN-BAD",
        {
            "txns": pd.DataFrame(
                [("TXN-BAD", "không phải số")],
                columns=["txn_id", "amount"],
            ),
            "recon": pd.DataFrame(columns=["txn_id", "status", "reason"]),
            "anomalies": pd.DataFrame(
                columns=["txn_id", "is_anomaly", "anomaly_score", "reasons", "suggestion"]
            ),
        },
    )
    assert "chưa có dữ liệu" in malformed_answer, malformed_answer

    partial_summary = engine.copilot(
        "Tổng số tiền giao dịch cần kiểm tra",
        {
            "txns": pd.DataFrame([("T1", 25)], columns=["txn_id", "amount"]),
            "recon": pd.DataFrame(
                [("T1", "SAI_TIEN")], columns=["txn_id", "status"]
            ),
        },
    )
    assert "25 đ" in partial_summary, partial_summary
    assert "thiếu order_id/order_amount" in partial_summary, partial_summary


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
        ("Số giao dịch bất thường trong ngày", test_anomaly_count_today),
        ("Liệt kê đơn chưa tìm thấy giao dịch", test_missing_order_listing),
        ("Giải thích giao dịch cảnh báo tồn tại", test_explain_existing_transaction),
        ("Không tự tạo giao dịch không tồn tại", test_unknown_transaction_is_not_invented),
        ("Tổng tiền rà soát không cộng trùng txn_id", test_review_total_deduplicates_transaction_ids),
        ("Tổng giá trị đơn thiếu giao dịch tách riêng", test_missing_order_value_is_reported_separately),
        ("Tra cứu các giao dịch nghi trùng", test_duplicate_transaction_question),
        ("Hướng dẫn khi không hỗ trợ câu hỏi", test_unsupported_question_has_guidance),
        ("DataFrame rỗng, sai kiểu và thiếu cột", test_empty_malformed_and_missing_columns),
    ]
    results = [run_check(name, test) for name, test in checks]
    passed = sum(results)
    failed = len(results) - passed
    print(f"\nKết quả: {passed} PASS, {failed} FAIL / {len(results)} nhóm.")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
