import pandas as pd
from pathlib import Path


def read_data_file(file):
    """
    Đọc dữ liệu từ file CSV hoặc Excel (.xlsx).

    Tham số:
        file: Đường dẫn file hoặc file được tải lên từ Streamlit.

    Kết quả:
        Trả về dữ liệu dưới dạng pandas DataFrame.
    """

    # Lấy tên file để xác định định dạng
    file_name = getattr(file, "name", str(file))
    file_extension = Path(file_name).suffix.lower()

    # Đưa con trỏ file về đầu trước khi đọc
    def reset_file():
        if hasattr(file, "seek"):
            file.seek(0)

    # Trường hợp file CSV
    if file_extension == ".csv":
        encodings = ["utf-8-sig", "utf-8", "cp1258"]

        for encoding in encodings:
            try:
                reset_file()

                df = pd.read_csv(
                    file,
                    encoding=encoding,
                    sep=",",
                    engine="python"
                )

                if df.empty:
                    raise ValueError("File không có dữ liệu.")

                return df

            except UnicodeDecodeError:
                continue

            except pd.errors.EmptyDataError:
                raise ValueError("File CSV đang trống.")

            except pd.errors.ParserError as error:
                raise ValueError(
                    f"Không thể đọc cấu trúc file CSV: {error}"
                )

        raise ValueError(
            "Không đọc được bảng mã của file CSV. "
            "Hãy thử lưu file với mã hóa UTF-8."
        )

    # Trường hợp file Excel
    elif file_extension in [".xlsx", ".xlsm"]:
        try:
            reset_file()

            df = pd.read_excel(
                file,
                engine="openpyxl"
            )

            if df.empty:
                raise ValueError("File Excel không có dữ liệu.")

            return df

        except ValueError:
            raise

        except Exception as error:
            raise ValueError(
                f"Không thể đọc file Excel: {error}"
            )

    # Trường hợp định dạng không được hỗ trợ
    else:
        raise ValueError(
            "Định dạng file không được hỗ trợ. "
            "Vui lòng sử dụng CSV hoặc Excel (.xlsx, .xlsm)."
        )


