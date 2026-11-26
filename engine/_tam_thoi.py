"""BẢN TẠM — chỉ để giao diện (Người 2) chạy và kiểm thử được trong lúc Người 1 làm bản thật.

Người 1: tạo `engine/core.py` với đúng các hàm trong `engine/__init__.py`.
Khi có core.py, ứng dụng tự dùng bản của bạn, file này không còn được dùng.
Logic ở đây cố ý đơn giản (luật cứng, chưa có RapidFuzz / Isolation Forest).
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


def _key(s) -> str:
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").replace("đ", "d")
    return re.sub(r"[^a-z0-9]", "", s)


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


# ---------------------------------------------------------------- đối soát (luật đơn giản)
def reconcile(orders: pd.DataFrame, txns: pd.DataFrame) -> pd.DataFrame:
    rows, used = [], set()
    tx = txns.assign(_c=txns["content"].map(_key))
    for _, o in orders.iterrows():
        k = _key(o["order_id"])
        hits = tx[tx["_c"].str.contains(k, regex=False)] if k else tx.iloc[0:0]
        hits = hits[~hits["txn_id"].isin(used)].sort_values("txn_time")
        if hits.empty:  # thử ghép theo số tiền + thời gian
            near = tx[(~tx["txn_id"].isin(used)) & (tx["amount"] == o["amount"]) &
                      ((tx["txn_time"] - o["order_time"]).abs() <= pd.Timedelta(minutes=30))]
            if len(near) == 1:
                t = near.iloc[0]
                used.add(t["txn_id"])
                rows.append(_row(o, t, "CAN_KIEM_TRA", "Nội dung chuyển khoản không có mã đơn; ghép theo số tiền và thời gian gần nhau.", 55))
            else:
                rows.append(_row(o, None, "THIEU_GD", "Không tìm thấy giao dịch có mã đơn trong nội dung chuyển khoản.", 0))
            continue
        for i, (_, t) in enumerate(hits.iterrows()):
            used.add(t["txn_id"])
            if i > 0:
                rows.append(_row(o, t, "TRUNG", f"Đơn {o['order_id']} đã có giao dịch khác; đây là lần thanh toán thứ {i + 1}.", 90))
            elif t["amount"] != o["amount"]:
                d = t["amount"] - o["amount"]
                rows.append(_row(o, t, "SAI_TIEN", f"Khách chuyển {'thừa' if d > 0 else 'thiếu'} {_vnd(abs(d))} so với đơn.", 80))
            else:
                rows.append(_row(o, t, "KHOP", "Mã đơn và số tiền khớp.", 100))
    for _, t in tx[~tx["txn_id"].isin(used)].iterrows():
        rows.append(_row(None, t, "KHONG_RO_DON", "Không tìm thấy đơn hàng tương ứng với giao dịch này.", 0))
    out = pd.DataFrame(rows)
    out.insert(0, "record_id", [f"R{i + 1:04d}" for i in range(len(out))])
    return out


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


# ---------------------------------------------------------------- bất thường (luật đơn giản)
def detect_anomalies(txns: pd.DataFrame, recon: pd.DataFrame) -> pd.DataFrame:
    amt = txns["amount"]
    z = (amt - amt.median()).abs() / (amt.std() or 1)
    status = recon.dropna(subset=["txn_id"]).set_index("txn_id")["status"]
    rows = []
    for i, t in txns.iterrows():
        reasons, score = [], 0.0
        if z[i] > 2.5:
            reasons.append(f"Số tiền {_vnd(t['amount'])} cao bất thường so với các giao dịch khác")
            score += 0.45
        h = t["txn_time"].hour if pd.notna(t["txn_time"]) else 12
        if h < 6:
            reasons.append(f"Giao dịch lúc {h} giờ sáng, ngoài giờ bán hàng")
            score += 0.25
        st = status.get(t["txn_id"])
        if st in ("TRUNG", "KHONG_RO_DON", "SAI_TIEN"):
            reasons.append(f"Trạng thái đối soát: {st}")
            score += 0.3
        rows.append({
            "txn_id": t["txn_id"], "anomaly_score": round(min(score, 1.0), 2), "is_anomaly": score >= 0.45,
            "reasons": "; ".join(reasons),
            "suggestion": "Đối chiếu sao kê ngân hàng và liên hệ khách" if reasons else "",
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- copilot (trả lời theo từ khóa)
def copilot(question: str, data: dict) -> str:
    q = _key(question)
    r = data["recon"]
    from . import STATUS
    counts = r["status"].value_counts()
    if "trung" in q:
        n = counts.get("TRUNG", 0)
        ids = ", ".join(r.loc[r.status == "TRUNG", "txn_id"].astype(str).head(5))
        return f"Có {n} giao dịch trùng." + (f" Ví dụ: {ids}." if n else "")
    if "saitien" in q or "lech" in q:
        s = r[r.status == "SAI_TIEN"]
        return f"Có {len(s)} đơn sai số tiền, tổng chênh lệch tuyệt đối {_vnd(s['amount_diff'].abs().sum())}."
    if "thieu" in q or "chuathanhtoan" in q or "chuaco" in q:
        s = r[r.status == "THIEU_GD"]
        return f"Có {len(s)} đơn chưa có giao dịch: {', '.join(s['order_id'].astype(str).head(8))}."
    if "batthuong" in q or "canhbao" in q:
        a = data["anomalies"]
        top = a[a.is_anomaly].sort_values("anomaly_score", ascending=False).head(3)
        return f"Có {int(a.is_anomaly.sum())} giao dịch bất thường. Cao nhất: " + "; ".join(
            f"{x.txn_id} ({x.reasons})" for x in top.itertuples()) if len(top) else "Không có giao dịch bất thường."
    if "tong" in q or "doanhthu" in q or "baonhieu" in q:
        return (f"Tổng {len(data['orders'])} đơn, {len(data['txns'])} giao dịch, "
                f"tổng tiền nhận {_vnd(data['txns']['amount'].sum())}. " +
                "Phân bố: " + ", ".join(f"{STATUS[k]} {v}" for k, v in counts.items()) + ".")
    return ("(Bản tạm) Mình trả lời được: tổng quan, giao dịch trùng, sai số tiền, đơn chưa thanh toán, "
            "giao dịch bất thường.")


# ---------------------------------------------------------------- dữ liệu demo
def make_sample(seed: int = 7):
    rng = np.random.default_rng(seed)
    base = pd.Timestamp("2026-11-20 08:00")
    orders, txns = [], []
    for i in range(60):
        oid = f"DH{1001 + i}"
        t = base + pd.Timedelta(minutes=int(rng.integers(0, 12 * 60)))
        amt = int(rng.choice([35, 45, 55, 65, 89, 120, 150, 199, 250])) * 1000
        orders.append({"Mã đơn": oid, "Thời gian đặt": t.strftime("%d/%m/%Y %H:%M"),
                       "Số tiền": f"{amt:,}đ".replace(",", "."), "Khách hàng": f"Khách {i + 1}"})
        if i in (5, 17, 33, 48):          # đơn chưa thanh toán
            continue
        pay = amt - 5000 if i in (9, 41) else amt + 10000 if i == 22 else amt  # sai tiền
        content = f"Thanh toan {oid}" if i not in (12, 27) else "chuyen khoan"  # thiếu mã đơn
        if i == 30:
            content = f"TT don {oid[:2]} {oid[2:]}"  # mã viết tách
        tt = t + pd.Timedelta(minutes=int(rng.integers(1, 15)))
        txns.append({"Mã GD": f"GD{9000 + len(txns)}", "Thời gian": tt.strftime("%d/%m/%Y %H:%M"),
                     "Số tiền": pay, "Nội dung CK": content, "Người chuyển": f"Khách {i + 1}"})
        if i in (14, 38):                 # chuyển 2 lần
            txns.append({"Mã GD": f"GD{9000 + len(txns)}", "Thời gian": (tt + pd.Timedelta(minutes=2)).strftime("%d/%m/%Y %H:%M"),
                         "Số tiền": pay, "Nội dung CK": content, "Người chuyển": f"Khách {i + 1}"})
    txns.append({"Mã GD": f"GD{9000 + len(txns)}", "Thời gian": "21/11/2026 03:12", "Số tiền": 4_800_000,
                 "Nội dung CK": "ck", "Người chuyển": "Không rõ"})
    txns.append({"Mã GD": f"GD{9000 + len(txns)}", "Thời gian": "20/11/2026 15:40", "Số tiền": 75_000,
                 "Nội dung CK": "tra no", "Người chuyển": "Anh Tuấn"})
    return pd.DataFrame(orders), pd.DataFrame(txns)
