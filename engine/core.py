"""Cầu nối giữa code của Người 1 và giao diện.

Dùng 3 module của Người 1:
  data_loader.read_data_file   → đọc CSV / Excel
  preprocessing.preprocess_*   → chuẩn hóa tên cột, số tiền, ngày giờ
  validation.validate_*        → kiểm tra dữ liệu, trả lỗi/cảnh báo

rồi đổi tên cột về đúng "hợp đồng" trong engine/__init__.py để giao diện dùng được.
Đối soát, chấm điểm cảnh báo, Copilot và dữ liệu mô phỏng lấy từ engine/logic.py.
"""
import warnings

import pandas as pd

from . import preprocessing, validation
from .data_loader import read_data_file
from .logic import copilot, detect_anomalies, make_sample, reconcile  # noqa: F401

# Tên cột (sau khi preprocessing chuẩn hóa: chữ thường, không dấu, gạch dưới) mà
# preprocessing.py chưa nhận ra → đổi thêm về tên chuẩn của Người 1.
EXTRA_ORDER_ALIASES = {
    "thoi_gian_dat": "created_at", "thoi_gian": "created_at", "ngay": "created_at",
    "khach_hang": "customer", "ten_khach": "customer",
}
EXTRA_TXN_ALIASES = {
    "ma_gd": "transaction_id", "txn_id": "transaction_id", "ma": "transaction_id",
    "thoi_gian": "transaction_time", "thoi_gian_gd": "transaction_time", "ngay": "transaction_time",
    "noi_dung_ck": "description", "noi_dung_chuyen_tien": "description",
    "nguoi_chuyen": "sender", "ten_chu_tk": "sender", "kenh": "channel",
}


def read_table(file) -> pd.DataFrame:
    return read_data_file(file)


def _extra_rename(df: pd.DataFrame, aliases: dict) -> pd.DataFrame:
    df = preprocessing.normalize_column_names(df)
    rename = {c: aliases[c] for c in df.columns if c in aliases and aliases[c] not in df.columns}
    return df.rename(columns=rename)


def _to_float(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").astype(float)


def _messages(result: dict) -> list[str]:
    return list(result.get("errors", [])) + list(result.get("warnings", []))


def normalize_orders(df: pd.DataFrame):
    df = _extra_rename(df, EXTRA_ORDER_ALIASES)
    if "description" not in df.columns:  # validation.py yêu cầu cột này; đơn hàng có thể không có
        df["description"] = ""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        df = preprocessing.preprocess_orders(df)
    missing = [c for c in ("order_id", "amount", "created_at") if c not in df.columns]
    if missing:
        raise ValueError(f"Thiếu cột bắt buộc: {', '.join(missing)}. Cột hiện có: {', '.join(map(str, df.columns))}")
    msgs = _messages(validation.validate_orders(df))
    out = df.rename(columns={"created_at": "order_time", "description": "note"})
    out["order_id"] = out["order_id"].astype(str).str.strip()
    out["amount"] = _to_float(out["amount"])
    return out, msgs


def normalize_transactions(df: pd.DataFrame):
    df = _extra_rename(df, EXTRA_TXN_ALIASES)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        df = preprocessing.preprocess_transactions(df)
    missing = [c for c in ("transaction_id", "amount", "transaction_time", "description") if c not in df.columns]
    if missing:
        raise ValueError(f"Thiếu cột bắt buộc: {', '.join(missing)}. Cột hiện có: {', '.join(map(str, df.columns))}")
    msgs = _messages(validation.validate_transactions(df))
    out = df.rename(columns={"transaction_id": "txn_id", "transaction_time": "txn_time", "description": "content"})
    out["txn_id"] = out["txn_id"].astype(str).str.strip()
    out["amount"] = _to_float(out["amount"])
    out["content"] = out["content"].fillna("").astype(str)
    return out, msgs
