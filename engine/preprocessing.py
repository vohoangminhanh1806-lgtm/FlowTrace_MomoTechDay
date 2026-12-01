import pandas as pd
import re
import unicodedata


def remove_accents(text):
    """
    Bỏ dấu tiếng Việt và chuẩn hóa chữ đ.
    """
    text = str(text).replace("đ", "d").replace("Đ", "D")

    text = unicodedata.normalize("NFD", text)
    text = "".join(
        char for char in text
        if unicodedata.category(char) != "Mn"
    )

    return text


def normalize_column_names(df):
    """
    Chuẩn hóa tên cột về chữ thường,
    không dấu và dùng dấu gạch dưới.
    """

    df = df.copy()

    # Chuẩn hóa tên từng cột
    new_columns = []

    for column in df.columns:
        column = remove_accents(column)
        column = column.strip().lower()
        column = re.sub(r"[^a-z0-9]+", "_", column)
        column = column.strip("_")

        new_columns.append(column)

    df.columns = new_columns

    # Các tên cột tương đương
    aliases = {
        "order_id": [
            "ma_don",
            "ma_don_hang",
            "madonhang",
            "orderid"
        ],

        "transaction_id": [
            "ma_giao_dich",
            "magiaodich",
            "transactionid"
        ],

        "amount": [
            "so_tien",
            "tong_tien",
            "thanh_tien",
            "gia_tri"
        ],

        "created_at": [
            "ngay_tao",
            "thoi_gian_tao",
            "ngay_dat",
            "order_time"
        ],

        "transaction_time": [
            "ngay_giao_dich",
            "thoi_gian_giao_dich",
            "ngay_thanh_toan",
            "paid_at"
        ],

        "description": [
            "noi_dung",
            "ghi_chu",
            "noi_dung_chuyen_khoan",
            "content"
        ]
    }

    # Đổi các tên tương đương thành tên chuẩn
    rename_map = {}

    for standard_name, alternative_names in aliases.items():
        if standard_name in df.columns:
            continue
        for alternative in alternative_names:
            if alternative in df.columns:
                rename_map[alternative] = standard_name
                break

    df = df.rename(columns=rename_map)

    return df
def normalize_amount(series):
    """
    Chuẩn hóa số tiền về dạng số.

    Quy ước:
    - Đơn vị tiền là VND.
    - Dấu chấm và dấu phẩy được xem là
      dấu phân cách hàng nghìn.
    - Không giữ phần thập phân.
    """

    def convert_amount(value):

        if pd.isna(value):
            return pd.NA

        # Chuyển dữ liệu thành chuỗi
        value = str(value).strip()

        # Xử lý trường hợp chuỗi rỗng
        if value == "":
            return pd.NA

        # Loại bỏ ký hiệu tiền tệ và khoảng trắng
        value = value.replace("đ", "")
        value = value.replace("Đ", "")
        value = value.replace("₫", "")
        value = value.replace("VND", "")
        value = value.replace("vnd", "")
        value = value.replace(" ", "")

        # Loại bỏ dấu phân cách hàng nghìn
        value = value.replace(".", "")
        value = value.replace(",", "")

        # Kiểm tra dữ liệu có phải số hợp lệ không
        if not re.fullmatch(r"-?\d+", value):
            return pd.NA

        return int(value)

    return series.apply(convert_amount)
def normalize_datetime(series):
    """
    Chuyển dữ liệu ngày giờ về định dạng datetime.
    Giá trị không hợp lệ sẽ được đánh dấu NaT.
    """

    return pd.to_datetime(
        series,
        errors="coerce",
        dayfirst=True
    )
def preprocess_orders(df):
    """
    Tiền xử lý dữ liệu đơn hàng.
    """

    df = normalize_column_names(df)

    # Chuẩn hóa số tiền
    if "amount" in df.columns:
        df["amount"] = normalize_amount(df["amount"])

    # Chuẩn hóa thời gian tạo đơn
    if "created_at" in df.columns:
        df["created_at"] = normalize_datetime(
            df["created_at"]
        )

    return df


def preprocess_transactions(df):
    """
    Tiền xử lý dữ liệu giao dịch.
    """

    df = normalize_column_names(df)

    # Chuẩn hóa số tiền
    if "amount" in df.columns:
        df["amount"] = normalize_amount(df["amount"])

    # Chuẩn hóa thời gian giao dịch
    if "transaction_time" in df.columns:
        df["transaction_time"] = normalize_datetime(
            df["transaction_time"]
        )

    return df