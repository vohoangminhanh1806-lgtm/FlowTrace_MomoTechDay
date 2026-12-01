"""Thuật toán nghiệp vụ của FlowTrace (dựa trên quy tắc).

- reconcile():        ghép đơn hàng với giao dịch theo mã đơn trong nội dung chuyển khoản,
                      ghép dự phòng theo số tiền + thời gian, phân loại 6 trạng thái kèm lý do.
- detect_anomalies(): chấm điểm cảnh báo 0–1 cho từng giao dịch theo quy tắc, kèm lý do và đề xuất.
- copilot():          trả lời câu hỏi tiếng Việt bằng cách truy vấn trực tiếp dữ liệu đã đối soát.
- make_sample():      bộ dữ liệu mô phỏng có kịch bản cố ý (xem data/demo_expected_results.json).

engine/core.py lấy các hàm này để cung cấp cho giao diện.
"""
import re
import unicodedata

import numpy as np
import pandas as pd


def _vnd(x) -> str:
    return f"{x:,.0f} đ".replace(",", ".")


# ---------------------------------------------------------------- đọc & chuẩn hóa
def read_table(file) -> pd.DataFrame:
    name = getattr(file, "name", str(file)).lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(file)
    return pd.read_csv(file)


def _search_text(s) -> str:
    s = unicodedata.normalize("NFD", str(s).lower())
    return "".join(
        c for c in s if unicodedata.category(c) != "Mn"
    ).replace("đ", "d")


def _key(s) -> str:
    return re.sub(r"[^a-z0-9]", "", _search_text(s))


def _referenced_orders(content: str, order_keys: list[str]) -> set[int]:
    references = set()
    for order_index, key in enumerate(order_keys):
        if not key:
            continue
        code = r"[^a-z0-9]*".join(re.escape(char) for char in key)
        pattern = rf"(?<![a-z0-9]){code}(?![a-z0-9])"
        if re.search(pattern, content):
            references.add(order_index)
    return references


ORDER_ALIASES = {
    "order_id": ["madon", "madonhang", "orderid", "order", "ma"],
    "order_time": ["thoigiandat", "thoigian", "ngay", "ngaydat", "ordertime", "time", "date"],
    "amount": ["sotien", "tongtien", "amount", "total", "giatri"],
    "customer": ["khachhang", "customer", "tenkhach"],
    "note": ["ghichu", "note"],
}
TXN_ALIASES = {
    "txn_id": ["magd", "magiaodich", "txnid", "transid", "transactionid", "ma"],
    "txn_time": ["thoigian", "thoigiangd", "ngay", "txntime", "time", "date"],
    "amount": ["sotien", "amount", "giatri"],
    "content": ["noidungck", "noidung", "content", "description", "mota"],
    "sender": ["nguoichuyen", "sender", "tenchutk"],
    "channel": ["kenh", "channel"],
}


def _rename(df: pd.DataFrame, aliases: dict) -> pd.DataFrame:
    mapping, used = {}, set()
    for target, keys in aliases.items():
        for col in df.columns:
            if col not in used and _key(col) in keys:
                mapping[col] = target
                used.add(col)
                break
    return df.rename(columns=mapping)


def _money(v):
    if pd.isna(v):
        return np.nan
    if isinstance(v, (int, float, np.number)):
        return float(v)
    digits = re.sub(r"[^\d-]", "", str(v))
    return float(digits) if digits not in ("", "-") else np.nan


def _normalize(df, aliases, id_col, time_col, required):
    warnings = []
    df = _rename(df.copy(), aliases)
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Thiếu cột bắt buộc: {', '.join(missing)}. Cột hiện có: {', '.join(map(str, df.columns))}")
    df[id_col] = df[id_col].astype(str).str.strip()
    df["amount"] = df["amount"].map(_money)
    df[time_col] = pd.to_datetime(df[time_col], errors="coerce", dayfirst=True)
    bad_amount = df["amount"].isna().sum()
    bad_time = df[time_col].isna().sum()
    if bad_amount:
        warnings.append(f"{bad_amount} dòng có số tiền không đọc được.")
    if bad_time:
        warnings.append(f"{bad_time} dòng có thời gian không đọc được.")
    dup = df[id_col].duplicated().sum()
    if dup:
        warnings.append(f"{dup} dòng trùng mã {id_col}.")
    return df, warnings


def normalize_orders(df):
    return _normalize(df, ORDER_ALIASES, "order_id", "order_time", ["order_id", "order_time", "amount"])


def normalize_transactions(df):
    df, w = _normalize(df, TXN_ALIASES, "txn_id", "txn_time", ["txn_id", "txn_time", "amount", "content"])
    df["content"] = df["content"].fillna("").astype(str)
    return df, w


# ĐỐI SOÁT
def reconcile(orders: pd.DataFrame, txns: pd.DataFrame) -> pd.DataFrame:
    tx = txns.reset_index(drop=True).copy()
    tx["_content_text"] = tx["content"].fillna("").astype(str).map(_search_text)
    order_rows = [row for _, row in orders.iterrows()]
    order_keys = [_key(row["order_id"]) for row in order_rows]

    # Resolve explicit order references first so they cannot be taken by fallback matching.
    direct_hits = [[] for _ in order_keys]
    for txn_index, content in enumerate(tx["_content_text"]):
        for order_index in _referenced_orders(content, order_keys):
            direct_hits[order_index].append(txn_index)
    direct_owners = {}
    for order_index, hits in enumerate(direct_hits):
        for txn_index in hits:
            direct_owners.setdefault(txn_index, []).append(order_index)
    explicitly_referenced = {i for hits in direct_hits for i in hits}
    used = set()
    order_results = [[] for _ in order_rows]

    for order_index, order in enumerate(order_rows):
        hits = direct_hits[order_index]
        if not hits:
            continue

        used.update(hits)
        if len(hits) > 1:
            txn_ids = ", ".join(str(tx.iloc[i]["txn_id"]) for i in hits)
            for i in hits:
                order_results[order_index].append(_row(
                    order, tx.iloc[i], "TRUNG",
                    f"Có {len(hits)} giao dịch cùng tham chiếu đơn "
                    f"{order['order_id']}: {txn_ids}. Nghi ngờ thanh toán lặp; "
                    "cần kiểm tra sao kê trước khi xác nhận.",
                    90
                ))
            continue

        txn = tx.iloc[hits[0]]
        if len(direct_owners[hits[0]]) > 1:
            order_results[order_index].append(_row(
                order, txn, "CAN_KIEM_TRA",
                "Nội dung giao dịch có thể khớp với nhiều đơn; cần xác nhận thủ công.",
                55
            ))
        elif pd.isna(txn["amount"]) or pd.isna(order["amount"]):
            order_results[order_index].append(_row(
                order, txn, "CAN_KIEM_TRA",
                "Không thể so sánh số tiền do dữ liệu thiếu hoặc không hợp lệ.",
                55
            ))
        elif txn["amount"] == order["amount"]:
            order_results[order_index].append(
                _row(order, txn, "KHOP", "Mã đơn và số tiền khớp.", 100)
            )
        else:
            difference = txn["amount"] - order["amount"]
            order_results[order_index].append(_row(
                order, txn, "SAI_TIEN",
                f"Khách chuyển {'thừa' if difference > 0 else 'thiếu'} "
                f"{_vnd(abs(difference))} so với đơn.",
                80
            ))

    # Fallback candidates are unreferenced transactions with the exact amount
    # and a timestamp within 30 minutes. Require a unique candidate on both sides.
    pending_orders = [i for i, hits in enumerate(direct_hits) if not hits]
    candidates = {}
    for order_index in pending_orders:
        order = order_rows[order_index]
        matching = []
        if pd.notna(order["amount"]) and pd.notna(order["order_time"]):
            for txn_index, txn in tx.iterrows():
                if txn_index in explicitly_referenced or txn_index in used:
                    continue
                if pd.isna(txn["amount"]) or pd.isna(txn["txn_time"]):
                    continue
                if txn["amount"] == order["amount"] and (
                    abs(txn["txn_time"] - order["order_time"]) <= pd.Timedelta(minutes=30)
                ):
                    matching.append(txn_index)
        candidates[order_index] = matching

    candidate_owners = {}
    for order_index, matching in candidates.items():
        for txn_index in matching:
            candidate_owners.setdefault(txn_index, []).append(order_index)

    fallback_matches = {}
    for order_index, matching in candidates.items():
        if len(matching) == 1 and len(candidate_owners[matching[0]]) == 1:
            fallback_matches[order_index] = matching[0]
            used.add(matching[0])

    for order_index in pending_orders:
        order = order_rows[order_index]
        if order_index in fallback_matches:
            order_results[order_index].append(_row(
                order, tx.iloc[fallback_matches[order_index]], "CAN_KIEM_TRA",
                "Không có mã đơn trong nội dung chuyển khoản; ghép theo số tiền "
                "và thời gian gần nhau. Cần xác nhận thủ công.",
                55
            ))
        else:
            order_results[order_index].append(_row(
                order, None, "THIEU_GD",
                "Không tìm thấy giao dịch có mã đơn phù hợp hoặc ứng viên ghép duy nhất.",
                0
            ))

    rows = [row for result in order_results for row in result]
    for txn_index, txn in tx.iterrows():
        if txn_index not in used:
            rows.append(_row(
                None, txn, "KHONG_RO_DON",
                "Không tìm thấy đơn hàng tương ứng với giao dịch này.",
                0
            ))

    columns = [
        "record_id", "order_id", "txn_id", "status", "reason",
        "order_amount", "txn_amount", "amount_diff", "order_time",
        "txn_time", "time_diff_min", "match_score",
    ]
    out = pd.DataFrame(rows)
    if out.empty:
        return pd.DataFrame(columns=columns)
    out.insert(0, "record_id", [f"R{i + 1:04d}" for i in range(len(out))])
    return out[columns]



def _row(o, t, status, reason, score):
    oa = o["amount"] if o is not None else np.nan
    ta = t["amount"] if t is not None else np.nan
    ot = o["order_time"] if o is not None else pd.NaT
    tt = t["txn_time"] if t is not None else pd.NaT
    return {
        "order_id": o["order_id"] if o is not None else None,
        "txn_id": t["txn_id"] if t is not None else None,
        "status": status, "reason": reason,
        "order_amount": oa, "txn_amount": ta,
        "amount_diff": ta - oa if o is not None and t is not None else np.nan,
        "order_time": ot, "txn_time": tt,
        "time_diff_min": (tt - ot).total_seconds() / 60 if o is not None and t is not None else np.nan,
        "match_score": float(score),
    }


# ---------------------------------------------------------------- bất thường
def detect_anomalies(txns: pd.DataFrame, recon: pd.DataFrame) -> pd.DataFrame:
    columns = ["txn_id", "anomaly_score", "is_anomaly", "reasons", "suggestion"]
    if txns is None:
        raise ValueError("Thiếu bảng giao dịch để phát hiện bất thường.")
    if txns.empty:
        return pd.DataFrame(columns=columns)

    required = {"txn_id", "amount", "txn_time"}
    missing = sorted(required.difference(txns.columns))
    if missing:
        raise ValueError(f"Thiếu cột giao dịch bắt buộc: {', '.join(missing)}")

    amounts = pd.to_numeric(txns["amount"], errors="coerce")
    amounts = amounts.where(np.isfinite(amounts), np.nan)
    timestamps = pd.to_datetime(
        txns["txn_time"], errors="coerce", dayfirst=True, format="mixed"
    )

    valid_amounts = amounts.dropna()
    unusual_amounts = pd.Series(False, index=txns.index)
    if len(valid_amounts) >= 3:
        median = valid_amounts.median()
        mad = (valid_amounts - median).abs().median()
        if mad > 0:
            robust_z = 0.6745 * (amounts - median).abs() / mad
            unusual_amounts = robust_z >= 3.5
        elif median > 0:
            unusual_amounts = (amounts > median * 3) | (amounts < median / 3)

    status_by_txn = {}
    if recon is not None and not recon.empty:
        missing_recon = {"txn_id", "status"}.difference(recon.columns)
        if missing_recon:
            raise ValueError(
                f"Thiếu cột đối soát bắt buộc: {', '.join(sorted(missing_recon))}"
            )
        matched = recon.dropna(subset=["txn_id"])
        for txn_id, statuses in matched.groupby("txn_id", sort=False)["status"]:
            status_by_txn[txn_id] = set(statuses.dropna().unique())

    rows = []
    for position, (_, t) in enumerate(txns.iterrows()):
        reasons, suggestions = [], []
        score = 0.0
        amount = amounts.iloc[position]
        timestamp = timestamps.iloc[position]

        if pd.isna(amount):
            reasons.append("Không thể đánh giá số tiền vì giá trị bị thiếu hoặc không hợp lệ.")
            suggestions.append("Kiểm tra và bổ sung số tiền từ dữ liệu giao dịch gốc.")
            score += 0.45
        elif amount <= 0:
            reasons.append(f"Số tiền giao dịch không dương: {_vnd(amount)}.")
            suggestions.append("Kiểm tra số tiền và đơn vị tiền trong dữ liệu gốc.")
            score += 0.45
        elif bool(unusual_amounts.iloc[position]):
            reasons.append(
                f"Số tiền {_vnd(amount)} khác biệt đáng kể so với các giao dịch còn lại."
            )
            suggestions.append(
                "Đối chiếu số tiền với đơn hàng và xác nhận lại từ dữ liệu giao dịch gốc."
            )
            score += 0.45

        if pd.isna(timestamp):
            reasons.append("Không thể kiểm tra giờ giao dịch vì thời gian bị thiếu hoặc không hợp lệ.")
            suggestions.append("Kiểm tra và bổ sung thời gian từ dữ liệu giao dịch gốc.")
            score += 0.45
        elif timestamp.hour < 6:
            reasons.append(
                f"Giao dịch lúc {timestamp:%H:%M}, ngoài khung giờ đang dùng (06:00–23:59)."
            )
            suggestions.append(
                "Đối chiếu thời điểm này với chứng từ và lịch sử bán hàng."
            )
            score += 0.45

        suspicious_statuses = status_by_txn.get(t["txn_id"], set()).intersection(
            ("TRUNG", "SAI_TIEN", "KHONG_RO_DON")
        )
        if suspicious_statuses:
            status_reasons = {
                "TRUNG": (
                    "Giao dịch bị đánh dấu nghi trùng (TRUNG).",
                    "Đối chiếu các giao dịch cùng mã đơn và xác minh từng khoản trước khi xác nhận.",
                ),
                "SAI_TIEN": (
                    "Số tiền giao dịch không khớp đơn hàng (SAI_TIEN).",
                    "So sánh số tiền giao dịch với đơn hàng và kiểm tra chứng từ gốc.",
                ),
                "KHONG_RO_DON": (
                    "Chưa tìm thấy đơn hàng tương ứng (KHONG_RO_DON).",
                    "Kiểm tra nội dung chuyển khoản và đối chiếu thủ công với danh sách đơn.",
                ),
            }
            for status in sorted(suspicious_statuses):
                reason, suggestion = status_reasons[status]
                reasons.append(reason)
                suggestions.append(suggestion)
            score += 0.45

        score = round(min(max(score, 0.0), 1.0), 2)
        rows.append({
            "txn_id": t["txn_id"],
            "anomaly_score": score,
            "is_anomaly": score >= 0.45,
            "reasons": "; ".join(reasons),
            "suggestion": "; ".join(dict.fromkeys(suggestions)),
        })
    return pd.DataFrame(rows, columns=columns)


# ---------------------------------------------------------------- copilot dựa trên dữ liệu pipeline
def _copilot_frame(data: dict, key: str):
    value = data.get(key) if isinstance(data, dict) else None
    return value if isinstance(value, pd.DataFrame) else None


def _copilot_id(value):
    if value is None or pd.isna(value):
        return None
    value = str(value).strip()
    return value or None


def _copilot_number(value):
    number = pd.to_numeric(value, errors="coerce")
    if pd.isna(number) or not np.isfinite(number):
        return None
    return float(number)


def _copilot_money(value) -> str:
    number = _copilot_number(value)
    return _vnd(number) if number is not None else "chưa có dữ liệu"


def _copilot_unique(values):
    result, seen = [], set()
    for value in values:
        if value is None or pd.isna(value):
            continue
        text = str(value).strip()
        key = text.casefold()
        if text and key not in seen:
            result.append(text)
            seen.add(key)
    return result


def _copilot_truth(value) -> bool:
    if pd.isna(value):
        return False
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, float, np.number)):
        return bool(value)
    return _key(value) in {"true", "1", "yes", "co", "batthuong", "anomaly"}


def _copilot_ids_in_question(question: str, identifiers) -> list[str]:
    text = _search_text(question)
    found = []
    for identifier in _copilot_unique(identifiers):
        key = _key(identifier)
        if key and 0 in _referenced_orders(text, [key]):
            found.append(identifier)
    return found


def _copilot_identifier_candidates(question: str) -> list[str]:
    candidates = re.findall(
        r"(?<![A-Za-z0-9])([A-Za-z]{1,12}(?:[-_]\d+|\d+)[A-Za-z0-9_-]*)(?![A-Za-z0-9])",
        question,
    )
    spaced_codes = re.findall(
        r"(?<![A-Za-z0-9])((?:TXN|GD|DH|ORDER)[\s_-]+\d+[A-Za-z0-9_-]*)(?![A-Za-z0-9])",
        question,
        flags=re.IGNORECASE,
    )
    return _copilot_unique(candidates + spaced_codes)


def _copilot_transaction_rows(txns: pd.DataFrame) -> dict:
    by_id = {}
    if txns is None or "txn_id" not in txns.columns:
        return by_id
    for _, row in txns.iterrows():
        identifier = _copilot_id(row["txn_id"])
        if identifier is None:
            continue
        key = identifier.casefold()
        if key not in by_id:
            by_id[key] = row
        elif (
            "amount" in txns.columns
            and _copilot_number(by_id[key].get("amount")) is None
            and _copilot_number(row.get("amount")) is not None
        ):
            by_id[key] = row
    return by_id


def _copilot_explain_transaction(identifier: str, data: dict) -> str:
    from . import STATUS

    txns = _copilot_frame(data, "txns")
    recon = _copilot_frame(data, "recon")
    anomalies = _copilot_frame(data, "anomalies")
    key = identifier.casefold()

    txn_rows = (
        txns[txns["txn_id"].map(lambda value: (_copilot_id(value) or "").casefold() == key)]
        if txns is not None and "txn_id" in txns.columns
        else pd.DataFrame()
    )
    amounts = (
        _copilot_unique(txn_rows["amount"].map(_copilot_money))
        if "amount" in txn_rows.columns
        else []
    )
    amount_text = ", ".join(amounts) if amounts else "chưa có dữ liệu"
    if len(txn_rows) > 1:
        amount_text += f" (mã xuất hiện ở {len(txn_rows)} dòng dữ liệu)"

    recon_rows = (
        recon[recon["txn_id"].map(lambda value: (_copilot_id(value) or "").casefold() == key)]
        if recon is not None and {"txn_id", "status"}.issubset(recon.columns)
        else pd.DataFrame()
    )
    status_codes = _copilot_unique(recon_rows["status"]) if "status" in recon_rows else []
    status_text = (
        ", ".join(f"{STATUS.get(code, code)} ({code})" for code in status_codes)
        if status_codes
        else "chưa có kết quả đối soát"
    )
    recon_reasons = (
        _copilot_unique(recon_rows["reason"])
        if "reason" in recon_rows.columns
        else []
    )

    anomaly_rows = (
        anomalies[
            anomalies["txn_id"].map(
                lambda value: (_copilot_id(value) or "").casefold() == key
            )
        ]
        if anomalies is not None and "txn_id" in anomalies.columns
        else pd.DataFrame()
    )
    scores = (
        pd.to_numeric(anomaly_rows["anomaly_score"], errors="coerce").dropna()
        if "anomaly_score" in anomaly_rows.columns
        else pd.Series(dtype=float)
    )
    score_text = f"{scores.max():.2f}" if not scores.empty else "chưa có dữ liệu"
    anomaly_reasons = (
        _copilot_unique(anomaly_rows["reasons"])
        if "reasons" in anomaly_rows.columns
        else []
    )
    suggestions = (
        _copilot_unique(anomaly_rows["suggestion"])
        if "suggestion" in anomaly_rows.columns
        else []
    )
    reasons = _copilot_unique(anomaly_reasons + recon_reasons)
    reason_text = "; ".join(reasons) if reasons else "Không có lý do cảnh báo được ghi nhận."
    suggestion_text = (
        "; ".join(suggestions) if suggestions else "Không có đề xuất xử lý trong dữ liệu."
    )

    return (
        f"1. Mã giao dịch: {identifier}\n"
        f"2. Số tiền giao dịch: {amount_text}\n"
        f"3. Trạng thái đối soát: {status_text}\n"
        f"4. Lý do cảnh báo (điểm {score_text}): {reason_text}\n"
        f"5. Đề xuất xử lý: {suggestion_text}"
    )


def _copilot_missing_orders(data: dict) -> str:
    recon = _copilot_frame(data, "recon")
    if recon is None:
        return "Không có bảng đối soát để tra cứu đơn chưa tìm thấy giao dịch."
    required = {"order_id", "order_amount", "status"}
    if not required.issubset(recon.columns):
        missing = ", ".join(sorted(required.difference(recon.columns)))
        return f"Không thể tra cứu đơn thiếu giao dịch: bảng đối soát thiếu cột {missing}."

    rows = recon[recon["status"].astype("string").fillna("").eq("THIEU_GD")]
    by_order = {}
    for _, row in rows.iterrows():
        identifier = _copilot_id(row["order_id"])
        if identifier is None:
            continue
        by_order.setdefault(identifier.casefold(), (identifier, row["order_amount"]))
    if not by_order:
        return "Hệ thống chưa tìm thấy đơn nào ở trạng thái THIEU_GD trong dữ liệu đối soát."

    details = [
        f"{identifier}: {_copilot_money(amount)}"
        for identifier, amount in by_order.values()
    ]
    total = 0.0
    for _, amount in by_order.values():
        value = _copilot_number(amount)
        if value is not None:
            total += value
    return (
        f"Hệ thống chưa tìm thấy giao dịch tương ứng trong dữ liệu cho "
        f"{len(by_order)} đơn: {'; '.join(details)}.\n"
        f"Tổng giá trị các đơn này (tách riêng với tiền giao dịch): {_vnd(total)}."
    )


def _copilot_review_summary(data: dict) -> str:
    from . import STATUS

    recon = _copilot_frame(data, "recon")
    txns = _copilot_frame(data, "txns")
    if recon is None:
        return "Không có bảng đối soát để tính số tiền cần rà soát."
    required_recon = {"txn_id", "status"}
    if not required_recon.issubset(recon.columns):
        missing = ", ".join(sorted(required_recon.difference(recon.columns)))
        return f"Không thể tính đầy đủ tổng rà soát: bảng đối soát thiếu cột {missing}."

    status_priority = ("TRUNG", "SAI_TIEN", "KHONG_RO_DON", "CAN_KIEM_TRA")
    statuses_by_id = {}
    for _, row in recon.iterrows():
        identifier = _copilot_id(row["txn_id"])
        status = _copilot_id(row["status"])
        if identifier and status in status_priority:
            statuses_by_id.setdefault(identifier.casefold(), set()).add(status)

    transaction_rows = _copilot_transaction_rows(txns)
    amounts_by_status = {status: [] for status in status_priority}
    for identifier, statuses in statuses_by_id.items():
        status = next(code for code in status_priority if code in statuses)
        row = transaction_rows.get(identifier)
        amount = (
            _copilot_number(row.get("amount"))
            if row is not None and "amount" in row
            else None
        )
        amounts_by_status[status].append(amount)

    classified_count = sum(len(values) for values in amounts_by_status.values())
    valid_amounts = [
        amount
        for values in amounts_by_status.values()
        for amount in values
        if amount is not None
    ]
    review_total = sum(valid_amounts)
    missing_txn_amounts = classified_count - len(valid_amounts)
    breakdown = []
    for status in status_priority:
        values = amounts_by_status[status]
        subtotal = sum(value for value in values if value is not None)
        breakdown.append(
            f"- {STATUS.get(status, status)} ({status}): {len(values)} giao dịch; "
            f"{_vnd(subtotal)}"
        )

    missing_orders = {}
    if {"order_id", "order_amount"}.issubset(recon.columns):
        missing_rows = recon[recon["status"].astype("string").fillna("").eq("THIEU_GD")]
        for _, row in missing_rows.iterrows():
            identifier = _copilot_id(row["order_id"])
            if identifier is not None:
                missing_orders.setdefault(identifier.casefold(), row["order_amount"])
    missing_total = 0.0
    for value in missing_orders.values():
        amount = _copilot_number(value)
        if amount is not None:
            missing_total += amount

    missing_note = (
        f" Có {missing_txn_amounts} giao dịch thiếu số tiền nên chưa được cộng."
        if missing_txn_amounts
        else ""
    )
    return (
        f"Tổng tiền giao dịch cần rà soát: {_vnd(review_total)} "
        f"({classified_count} mã giao dịch duy nhất).{missing_note}\n"
        "Phân loại theo trạng thái (mỗi txn_id chỉ tính một lần):\n"
        + "\n".join(breakdown)
        +         f"\n\nĐơn THIEU_GD: {len(missing_orders)} đơn; tổng giá trị "
        + (
            f"{_vnd(missing_total)} "
            if {"order_id", "order_amount"}.issubset(recon.columns)
            else "chưa thể tính do thiếu order_id/order_amount "
        )
        + "(không cộng vào tổng tiền giao dịch cần rà soát)."
    )


def _copilot_status_answer(status: str, data: dict) -> str:
    from . import STATUS

    recon = _copilot_frame(data, "recon")
    if recon is None or not {"txn_id", "status"}.issubset(recon.columns):
        return "Không có đủ cột đối soát để tra cứu trạng thái giao dịch."
    rows = recon[recon["status"].astype("string").fillna("").eq(status)]
    identifiers = _copilot_unique(rows["txn_id"])
    if not identifiers:
        return f"Không tìm thấy giao dịch ở trạng thái {STATUS.get(status, status)} ({status})."

    txns = _copilot_frame(data, "txns")
    transaction_rows = _copilot_transaction_rows(txns)
    details = []
    total = 0.0
    for identifier in identifiers:
        row = transaction_rows.get(identifier.casefold())
        amount = (
            _copilot_number(row.get("amount"))
            if row is not None and "amount" in row
            else None
        )
        if amount is not None:
            total += amount
        details.append(f"{identifier} ({_copilot_money(amount)})")
    return (
        f"Có {len(identifiers)} giao dịch ở trạng thái {STATUS.get(status, status)} "
        f"({status}): {'; '.join(details)}. Tổng tiền giao dịch theo mã duy nhất: {_vnd(total)}."
    )


def _copilot_anomaly_answer(data: dict, q: str) -> str:
    anomalies = _copilot_frame(data, "anomalies")
    if anomalies is None:
        return "Chưa có bảng anomalies để thống kê cảnh báo bất thường."
    required = {"txn_id", "is_anomaly"}
    if not required.issubset(anomalies.columns):
        missing = ", ".join(sorted(required.difference(anomalies.columns)))
        return f"Không thể thống kê bất thường: bảng anomalies thiếu cột {missing}."

    frame = anomalies.reset_index(drop=True).copy()
    frame["_flagged"] = frame["is_anomaly"].map(_copilot_truth)
    frame["_score"] = (
        pd.to_numeric(frame["anomaly_score"], errors="coerce")
        if "anomaly_score" in frame.columns
        else np.nan
    )
    flagged = frame[frame["_flagged"]]
    date_text = ""
    if "homnay" in q or "ngayhomnay" in q or "today" in q:
        txns = _copilot_frame(data, "txns")
        if txns is None or "txn_time" not in txns.columns:
            return "Không thể thống kê hôm nay: thiếu bảng giao dịch hoặc cột txn_time."
        today = pd.Timestamp.now().date()
        if "txn_id" in frame.columns and "txn_id" in txns.columns:
            time_by_id_occurrence = {}
            txn_occurrences = {}
            for _, row in txns.iterrows():
                identifier = _copilot_id(row["txn_id"])
                if identifier is None:
                    continue
                key = identifier.casefold()
                occurrence = txn_occurrences.get(key, 0)
                txn_occurrences[key] = occurrence + 1
                time_by_id_occurrence[(key, occurrence)] = pd.to_datetime(
                    row["txn_time"], errors="coerce", dayfirst=True, format="mixed"
                )
            anomaly_occurrences = {}
            matched_times = []
            for identifier in frame["txn_id"]:
                normalized = _copilot_id(identifier)
                if normalized is None:
                    matched_times.append(pd.NaT)
                    continue
                key = normalized.casefold()
                occurrence = anomaly_occurrences.get(key, 0)
                anomaly_occurrences[key] = occurrence + 1
                matched_times.append(
                    time_by_id_occurrence.get((key, occurrence), pd.NaT)
                )
            times = pd.Series(matched_times, index=frame.index)
        elif len(txns) == len(frame):
            times = pd.to_datetime(
                txns["txn_time"].reset_index(drop=True),
                errors="coerce",
                dayfirst=True,
                format="mixed",
            )
        else:
            return "Không thể ghép thời gian giao dịch với anomalies để thống kê hôm nay."
        frame["_txn_date"] = times.map(
            lambda value: pd.Timestamp(value).date() if pd.notna(value) else None
        )
        flagged = frame[frame["_flagged"] & frame["_txn_date"].eq(today)]
        date_text = f"Ngày thống kê: {today:%d/%m/%Y}. "

    if flagged.empty:
        return date_text + "Có 0 giao dịch bất thường."

    score_available = flagged["_score"].notna().any()
    if any(term in q for term in ("caonhat", "diemcao", "diemlonnhat", "max")):
        if not score_available:
            return date_text + f"Có {len(flagged)} cảnh báo nhưng thiếu điểm anomaly_score."
        top = flagged.sort_values("_score", ascending=False).iloc[0]
        return (
            date_text
            + f"Giao dịch có điểm bất thường cao nhất: {top.get('txn_id', 'không rõ mã')} "
            f"(điểm {top['_score']:.2f}). "
            + str(top.get("reasons", "") or "Không có lý do chi tiết.")
        )

    show_list = any(
        term in q
        for term in ("lietke", "danhsach", "cacgiaodich", "nhunggiaodich", "giaodichnao")
    )
    if show_list:
        sorted_rows = (
            flagged.sort_values("_score", ascending=False, na_position="last")
            if score_available
            else flagged
        )
        details = []
        for _, row in sorted_rows.iterrows():
            score = (
                f"điểm {row['_score']:.2f}"
                if pd.notna(row["_score"])
                else "chưa có điểm"
            )
            reason = str(row.get("reasons", "") or "không có lý do chi tiết")
            details.append(f"{row.get('txn_id', 'không rõ mã')} ({score}): {reason}")
        return date_text + f"Có {len(flagged)} giao dịch bất thường: " + "; ".join(details)

    return date_text + f"Có {len(flagged)} giao dịch bất thường."


def _copilot_order_answer(identifier: str, data: dict) -> str:
    from . import STATUS

    orders = _copilot_frame(data, "orders")
    recon = _copilot_frame(data, "recon")
    key = identifier.casefold()
    order_rows = (
        orders[orders["order_id"].map(lambda value: (_copilot_id(value) or "").casefold() == key)]
        if orders is not None and "order_id" in orders.columns
        else pd.DataFrame()
    )
    amount = (
        _copilot_money(order_rows.iloc[0]["amount"])
        if not order_rows.empty and "amount" in order_rows.columns
        else "chưa có dữ liệu"
    )
    recon_rows = (
        recon[recon["order_id"].map(lambda value: (_copilot_id(value) or "").casefold() == key)]
        if recon is not None and "order_id" in recon.columns
        else pd.DataFrame()
    )
    codes = _copilot_unique(recon_rows["status"]) if "status" in recon_rows.columns else []
    labels = ", ".join(f"{STATUS.get(code, code)} ({code})" for code in codes)
    return (
        f"Mã đơn {identifier}; số tiền đơn: {amount}; "
        f"trạng thái đối soát: {labels or 'chưa có kết quả'}."
    )


def copilot(question: str, data: dict) -> str:
    if not isinstance(question, str) or not question.strip():
        return "Hãy nhập câu hỏi. Ví dụ: tổng tiền cần rà soát, đơn thiếu giao dịch, hoặc giải thích mã TXN001."

    q = _key(question)
    orders = _copilot_frame(data, "orders")
    txns = _copilot_frame(data, "txns")
    recon = _copilot_frame(data, "recon")
    anomalies = _copilot_frame(data, "anomalies")

    txn_ids = []
    for frame in (txns, anomalies, recon):
        if frame is not None and "txn_id" in frame.columns:
            txn_ids.extend(frame["txn_id"].tolist())
    mentioned_txns = _copilot_ids_in_question(question, txn_ids)
    if mentioned_txns:
        return "\n\n".join(
            _copilot_explain_transaction(identifier, data)
            for identifier in mentioned_txns
        )

    missing_order_question = any(
        term in q
        for term in (
            "thieugd", "chuathanhtoan", "chuacogiaodich", "chuathay",
            "chuatim", "chuacotien", "donnaochua", "donhangnaochua",
            "chuachuyen", "chuatra", "chuanhan", "thieugiaodich",
        )
    )
    if missing_order_question:
        return _copilot_missing_orders(data)

    order_ids = []
    for frame, column in ((orders, "order_id"), (recon, "order_id")):
        if frame is not None and column in frame.columns:
            order_ids.extend(frame[column].tolist())
    mentioned_orders = _copilot_ids_in_question(question, order_ids)
    if mentioned_orders:
        return "\n".join(
            _copilot_order_answer(identifier, data) for identifier in mentioned_orders
        )

    code_candidates = _copilot_identifier_candidates(question)
    if code_candidates:
        order_question = any(term in q for term in ("madon", "donhang", "don", "order"))
        label = "mã đơn" if order_question else "mã giao dịch"
        return f"Không tìm thấy {label} {code_candidates[0]} trong dữ liệu được cung cấp."

    total_question = any(term in q for term in ("tong", "baonhieu", "giatri"))
    review_question = any(
        term in q
        for term in ("kiemtra", "rasoat", "saitien", "saisotien", "lech", "nghitrung", "khongrodon")
    )
    if total_question and review_question:
        return _copilot_review_summary(data)

    # Câu hỏi tổng quan: "Tổng quan hôm nay thế nào?", "Tình hình ra sao?", "Tóm tắt giúp mình"
    if any(term in q for term in ("tongquan", "tinhhinh", "tomtat", "baocao")):
        return _copilot_review_summary(data)

    # "bị trùng", "trùng không", "chuyển 2 lần"… (loại trừ "trung bình")
    if any(term in q for term in ("nghitrung", "giaodichtrung", "trunglap", "hailan", "2lan")) or (
            "trung" in q.replace("trungbinh", "")):
        return _copilot_status_answer("TRUNG", data)
    if any(term in q for term in ("saitien", "saisotien", "lech", "tienkhongkhop",
                                  "chuyenthieu", "chuyenthua", "thieutien", "thuatien")):
        return _copilot_status_answer("SAI_TIEN", data)
    if any(term in q for term in ("cankiemtra", "canrasoat")):
        return _copilot_status_answer("CAN_KIEM_TRA", data)

    anomaly_question = any(
        term in q for term in ("batthuong", "canhbao", "diembatthuong", "anomaly")
    )
    if anomaly_question:
        if any(term in q for term in ("taisao", "visao", "lydo")):
            return (
                "Để giải thích một giao dịch cụ thể, hãy cung cấp mã giao dịch, "
                "ví dụ: “Giải thích giao dịch TXN001”."
            )
        return _copilot_anomaly_answer(data, q)

    return (
        "Mình có thể trả lời dựa trên dữ liệu đang tải: số lượng/danh sách giao dịch bất thường "
        "(có thể hỏi hôm nay hoặc điểm cao nhất), đơn THIEU_GD, giải thích mã giao dịch, "
        "giao dịch TRUNG/SAI_TIEN và tổng tiền cần rà soát. "
        "Ví dụ: “Đơn nào chưa thấy chuyển khoản?”"
    )


# ---------------------------------------------------------------- dữ liệu demo
def make_sample(seed: int = 7, demo_date=None):
    """Create reproducible raw demo rows for one configurable calendar day."""
    rng = np.random.default_rng(seed)
    day = pd.Timestamp.now().normalize() if demo_date is None else pd.Timestamp(demo_date).normalize()

    def timestamp(value: str) -> str:
        return (day + pd.Timedelta(value)).strftime("%Y-%m-%d %H:%M:%S")

    matched_amount = int(rng.choice([120_000, 140_000, 160_000, 180_000, 220_000]))
    order_specs = [
        ("DH-MATCH", "09:00", matched_amount),
        ("DH-MISSING", "10:00", 180_000),
        ("DH-UNDER", "11:00", 200_000),
        ("DH-OVER", "12:00", 250_000),
        ("DH-DUP", "13:00", 90_000),
        ("DH-FALLBACK", "14:00", 140_000),
        ("DH-HIGH", "15:00", 5_000_000),
        ("DH-NIGHT", "03:00", 300_000),
    ]
    orders = [
        {
            "Mã đơn": order_id,
            "Thời gian đặt": timestamp(f"{clock}:00"),
            "Số tiền": amount,
            "Khách hàng": f"Khách {index + 1}",
        }
        for index, (order_id, clock, amount) in enumerate(order_specs)
    ]

    txn_specs = [
        ("GD-MATCH", "09:05", matched_amount, "Thanh toan DH-MATCH"),
        ("GD-UNDER", "11:04", 195_000, "Thanh toan DH-UNDER"),
        ("GD-OVER", "12:06", 270_000, "Thanh toan DH-OVER"),
        ("GD-DUP-1", "13:04", 90_000, "Thanh toan DH-DUP"),
        ("GD-DUP-2", "13:06", 90_000, "Thanh toan DH-DUP"),
        ("GD-FALLBACK", "14:10", 140_000, "Chuyen khoan khong ghi ma don"),
        ("GD-HIGH", "15:08", 5_000_000, "Thanh toan DH-HIGH"),
        ("GD-NIGHT", "03:05", 300_000, "Thanh toan DH-NIGHT"),
        ("GD-UNKNOWN", "19:00", 75_000, "Chuyen khoan khong ro ma don"),
    ]
    txns = [
        {
            "Mã GD": txn_id,
            "Thời gian": timestamp(f"{clock}:00"),
            "Số tiền": amount,
            "Nội dung CK": content,
            "Người chuyển": "Khách demo",
        }
        for txn_id, clock, amount, content in txn_specs
    ]
    return pd.DataFrame(orders), pd.DataFrame(txns)
