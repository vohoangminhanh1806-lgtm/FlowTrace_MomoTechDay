
import pandas as pd


def check_required_columns(df, required_columns):
    """
    Kiểm tra các cột bắt buộc có tồn tại không.
    """
    missing_columns = [
        col for col in required_columns
        if col not in df.columns
    ]

    return missing_columns


def check_missing_values(df, columns):
    """
    Kiểm tra dữ liệu bị thiếu trong các cột quan trọng.
    Trả về danh sách thông báo lỗi.
    """
    errors = []

    for col in columns:
        if col not in df.columns:
            continue

        # Kiểm tra ô trống hoặc giá trị NA
        missing_count = df[col].isna().sum()

        # Kiểm tra chuỗi rỗng
        if df[col].dtype == "object":
            blank_count = (
                df[col].astype("string").str.strip().eq("").sum()
            )
            missing_count += blank_count

        if missing_count > 0:
            errors.append(
                f"Cột '{col}' có {missing_count} giá trị bị thiếu."
            )

    return errors


def check_invalid_amount(df):
    """
    Kiểm tra số tiền không hợp lệ,
    bằng 0 hoặc nhỏ hơn 0.
    """
    errors = []

    if "amount" not in df.columns:
        return errors

    amount = pd.to_numeric(
        df["amount"],
        errors="coerce"
    )

    invalid_count = amount.isna().sum()

    if invalid_count > 0:
        errors.append(
            f"Có {invalid_count} dòng có số tiền không hợp lệ."
        )

    non_positive_count = (amount <= 0).sum()

    if non_positive_count > 0:
        errors.append(
            f"Có {non_positive_count} dòng có số tiền bằng 0 hoặc âm."
        )

    return errors


def check_invalid_datetime(df, time_column):
    """
    Kiểm tra ngày giờ bị thiếu hoặc không hợp lệ.
    """
    errors = []

    if time_column not in df.columns:
        return errors

    invalid_count = df[time_column].isna().sum()

    if invalid_count > 0:
        errors.append(
            f"Cột '{time_column}' có {invalid_count} "
            "giá trị ngày giờ bị thiếu hoặc không hợp lệ."
        )

    return errors


def check_duplicate_ids(df, id_column):
    """
    Kiểm tra mã định danh bị trùng.
    """
    errors = []

    if id_column not in df.columns:
        return errors

    duplicate_count = df[id_column].duplicated().sum()

    if duplicate_count > 0:
        errors.append(
            f"Có {duplicate_count} dòng bị trùng mã '{id_column}'."
        )

    return errors


def validate_orders(df):
    """
    Kiểm tra dữ liệu đơn hàng.
    """

    required_columns = [
        "order_id",
        "amount",
        "created_at",
        "description"
    ]

    result = {
        "is_valid": True,
        "errors": [],
        "warnings": []
    }

    if df is None or df.empty:
        result["errors"].append(
            "File đơn hàng không có dữ liệu."
        )
        result["is_valid"] = False
        return result

    # Kiểm tra cột bắt buộc
    missing_columns = check_required_columns(
        df, required_columns
    )

    if missing_columns:
        result["errors"].append(
            "Thiếu các cột bắt buộc: "
            + ", ".join(missing_columns)
        )
        result["is_valid"] = False
        return result

    # Kiểm tra giá trị bị thiếu
    result["errors"].extend(
        check_missing_values(
            df,
            ["order_id", "amount", "created_at"]
        )
    )

    # Kiểm tra số tiền
    result["errors"].extend(
        check_invalid_amount(df)
    )

    # Kiểm tra ngày giờ
    result["errors"].extend(
        check_invalid_datetime(df, "created_at")
    )

    # Kiểm tra mã đơn hàng trùng
    result["errors"].extend(
        check_duplicate_ids(df, "order_id")
    )

    result["is_valid"] = len(result["errors"]) == 0

    return result


def validate_transactions(df):
    """
    Kiểm tra dữ liệu giao dịch.
    """

    required_columns = [
        "transaction_id",
        "amount",
        "transaction_time",
        "description"
    ]

    result = {
        "is_valid": True,
        "errors": [],
        "warnings": []
    }

    if df is None or df.empty:
        result["errors"].append(
            "File giao dịch không có dữ liệu."
        )
        result["is_valid"] = False
        return result

    # Kiểm tra cột bắt buộc
    missing_columns = check_required_columns(
        df, required_columns
    )

    if missing_columns:
        result["errors"].append(
            "Thiếu các cột bắt buộc: "
            + ", ".join(missing_columns)
        )
        result["is_valid"] = False
        return result

    # Kiểm tra giá trị bị thiếu
    result["errors"].extend(
        check_missing_values(
            df,
            ["transaction_id", "amount", "transaction_time"]
        )
    )

    # Kiểm tra số tiền
    result["errors"].extend(
        check_invalid_amount(df)
    )

    # Kiểm tra ngày giờ
    result["errors"].extend(
        check_invalid_datetime(df, "transaction_time")
    )

    # Kiểm tra mã giao dịch trùng
    result["errors"].extend(
        check_duplicate_ids(df, "transaction_id")
    )

    result["is_valid"] = len(result["errors"]) == 0

    return result


def print_validation_result(result, title):
    """
    In kết quả kiểm tra dữ liệu ra Terminal.
    """

    print("\n" + "=" * 45)
    print(title)
    print("=" * 45)

    if result["is_valid"]:
        print("TRANG THAI: DU LIEU HOP LE")
    else:
        print("TRANG THAI: CO LOI DU LIEU")

    print("\nDANH SACH LOI:")

    if result["errors"]:
        for error in result["errors"]:
            print("- " + error)
    else:
        print("Khong co loi.")

    print("\nDANH SACH CANH BAO:")

    if result["warnings"]:
        for warning in result["warnings"]:
            print("- " + warning)
    else:
        print("Khong co canh bao.")

