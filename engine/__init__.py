"""HỢP ĐỒNG GIỮA NGƯỜI 1 (Python/AI) VÀ NGƯỜI 2 (Web/UI).

Giao diện CHỈ gọi các hàm/hằng số dưới đây. Người 1 viết code thật trong `engine/core.py`
với đúng tên hàm, tham số và cột trả về như mô tả. Hàm nào đã có trong `engine/core.py` thì
ứng dụng dùng bản đó; hàm nào chưa có thì tạm lấy từ `engine/_tam_thoi.py`.

────────────────────────────────────────────────────────────────────────────
read_table(file) -> pd.DataFrame
    file: đường dẫn hoặc file upload của Streamlit (.csv, .xlsx, .xls)

normalize_orders(df) -> tuple[pd.DataFrame, list[str]]
    Trả về (bảng đơn hàng đã chuẩn hóa, danh sách cảnh báo dữ liệu).
    Cột bắt buộc:  order_id (str), order_time (datetime64), amount (int, VND)
    Cột tùy chọn:  customer (str), note (str)

normalize_transactions(df) -> tuple[pd.DataFrame, list[str]]
    Cột bắt buộc:  txn_id (str), txn_time (datetime64), amount (int, VND), content (str)
    Cột tùy chọn:  sender (str), channel (str)

reconcile(orders, txns) -> pd.DataFrame          — mỗi dòng là 1 kết quả đối soát
    record_id     str      mã dòng kết quả (duy nhất)
    order_id      str|None None nếu là giao dịch không gắn được đơn
    txn_id        str|None None nếu đơn chưa có giao dịch
    status        str      một trong các khóa của STATUS (bên dưới)
    reason        str      giải thích ngắn bằng tiếng Việt vì sao ra trạng thái này
    order_amount  float|NaN
    txn_amount    float|NaN
    amount_diff   float|NaN  txn_amount - order_amount
    order_time    datetime|NaT
    txn_time      datetime|NaT
    time_diff_min float|NaN  (txn_time - order_time) tính bằng phút
    match_score   float    0–100, độ tin cậy của việc ghép

detect_anomalies(txns, recon) -> pd.DataFrame    — mỗi dòng là 1 giao dịch
    txn_id         str
    anomaly_score  float   0–1, càng cao càng bất thường
    is_anomaly     bool
    reasons        str     các lý do, ngăn cách bằng "; "
    suggestion     str     đề xuất kiểm tra cho chủ cửa hàng

copilot(question, data) -> str
    data = {"orders", "txns", "recon", "anomalies"} (các DataFrame ở trên)

make_sample() -> tuple[pd.DataFrame, pd.DataFrame]
    Bộ dữ liệu demo (đơn hàng, giao dịch) dạng THÔ — như file người dùng tải lên.
────────────────────────────────────────────────────────────────────────────
"""
STATUS = {
    "KHOP": "Khớp",
    "SAI_TIEN": "Sai số tiền",
    "THIEU_GD": "Chưa có giao dịch",
    "TRUNG": "Giao dịch trùng",
    "KHONG_RO_DON": "Giao dịch không rõ đơn",
    "CAN_KIEM_TRA": "Cần kiểm tra",
}
STATUS_COLOR = {
    "KHOP": "#16a34a",
    "SAI_TIEN": "#dc2626",
    "THIEU_GD": "#f59e0b",
    "TRUNG": "#9333ea",
    "KHONG_RO_DON": "#64748b",
    "CAN_KIEM_TRA": "#0ea5e9",
}

# Lấy từng hàm từ engine/core.py (code của Người 1) nếu đã có, chưa có thì dùng bản tạm.
from . import _tam_thoi as _fallback  # noqa: E402

try:
    from . import core as _core
except ImportError:
    _core = None

FUNCTIONS = ("read_table", "normalize_orders", "normalize_transactions", "reconcile",
             "detect_anomalies", "copilot", "make_sample")
SOURCE = {}  # tên hàm → "core" | "tam_thoi"
for _name in FUNCTIONS:
    _fn = getattr(_core, _name, None) if _core else None
    SOURCE[_name] = "core" if _fn else "tam_thoi"
    globals()[_name] = _fn or getattr(_fallback, _name)

ENGINE_NAME = "core" if all(v == "core" for v in SOURCE.values()) else "tam_thoi"
