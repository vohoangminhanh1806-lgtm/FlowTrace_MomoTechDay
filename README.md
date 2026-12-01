# MoMo FlowTrace AI

Ứng dụng web giúp cửa hàng nhỏ **đối soát đơn hàng với giao dịch chuyển khoản**, phát hiện sai lệch theo quy tắc (thiếu tiền, nghi trùng, sai số tiền, giao dịch chưa rõ đơn) và xem lý do/đề xuất kiểm tra. Copilot trả lời dựa trên dữ liệu đang tải; điểm bất thường không phải xác suất gian lận.

> Trạng thái: giao diện (Người 2) đã xong. Đọc file, chuẩn hóa và kiểm tra dữ liệu dùng code của Người 1. Đối soát, phát hiện bất thường và Copilot vẫn đang dùng **bản tạm** (`engine/_tam_thoi.py`), chờ Người 1 bổ sung vào `engine/core.py`.

---

## 1. Chạy trên máy

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Trình duyệt sẽ tự mở http://localhost:8501.

## 2. Đưa lên mạng (Streamlit Community Cloud, miễn phí)

1. Đưa toàn bộ thư mục này lên một repo GitHub. `app.py` phải nằm ở thư mục gốc của repo, hoặc bạn ghi đúng đường dẫn ở bước 3.
2. Vào https://share.streamlit.io, đăng nhập bằng GitHub, rồi bấm **Create app** → **Deploy a public app from GitHub**.
3. Chọn repo và nhánh `main`. Ô **Main file path** điền `app.py`. Có thể đặt **App URL** dễ nhớ, ví dụ `momo-flowtrace`.
4. Bấm **Deploy**. Sau khoảng 2–3 phút sẽ có link dạng `https://momo-flowtrace.streamlit.app`.
5. Mỗi lần push code mới lên `main`, app tự cập nhật.

Lưu ý: app miễn phí sẽ "ngủ" nếu vài ngày không ai mở. Trước giờ chấm, bạn mở link trước và bấm **"Yes, get this app back up"** nếu thấy nút này.

Nếu Người 1 dùng LLM cho Copilot: vào app → **Settings → Secrets** và thêm khóa, ví dụ `LLM_API_KEY = "..."`. **Không** đưa khóa lên GitHub.

---

## 3. Hướng dẫn sử dụng (dành cho ban giám khảo)

| Bước | Trang | Làm gì |
| --- | --- | --- |
| 1 | **Dữ liệu** | Bấm **Dùng dữ liệu mẫu**, hoặc tải đúng hai file: danh sách đơn hàng và sao kê giao dịch (Excel/CSV). Kiểm tra tên file đã chọn và cột bắt buộc trước khi phân tích. |
| 2 | **Tổng quan** | Xem số đơn khớp trên tổng số đơn, giá trị đơn chưa tìm thấy giao dịch, trạng thái và các kết quả cần rà soát. `THIEU_GD` chỉ có nghĩa là chưa tìm thấy trong dữ liệu đã tải. |
| 3 | **Đối soát** | Lọc theo trạng thái, tìm theo mã đơn/mã GD. **Bấm vào một dòng** để xem đơn và giao dịch, lý do, chênh lệch và hướng rà soát. |
| 4 | **Phân tích & Copilot** | Xem cảnh báo theo quy tắc, lý do và đề xuất. Copilot gợi ý câu hỏi phù hợp với trạng thái có trong dữ liệu và trả lời dựa trên pipeline hiện tại. |
| 5 | **Báo cáo** | Tải Excel gồm 4 sheet (`Tong_quan`, `Chi_tiet_doi_soat`, `Canh_bao`, `Du_lieu_goc`) hoặc CSV đối soát/cảnh báo. |

**Minh bạch dữ liệu:** thanh bên trái luôn ghi rõ đang dùng **dữ liệu mẫu (mô phỏng)** hay **dữ liệu người dùng tải lên** (kèm tên file). Báo cáo xuất ra cũng ghi nguồn dữ liệu.

**Định dạng file:**

| File | Cột bắt buộc | Cột tùy chọn |
| --- | --- | --- |
| Đơn hàng | Mã đơn, Thời gian đặt, Số tiền | Khách hàng, Ghi chú |
| Giao dịch | Mã GD, Thời gian, Số tiền, Nội dung CK | Người chuyển, Kênh |

Tên cột có thể viết tiếng Việt có dấu, không dấu hoặc tiếng Anh (`order_id`, `amount`...). Số tiền có thể có chữ "đ" hoặc dấu chấm, ví dụ `120.000đ`. Ngày có thể viết dạng `20/11/2026 14:05`.

**Dữ liệu demo** mô phỏng một ngày bán hàng (8 đơn, 9 giao dịch): có đơn chưa tìm thấy giao dịch, chuyển thiếu/thừa, hai giao dịch nghi trùng cùng tham chiếu một đơn, giao dịch có thể ghép thủ công theo số tiền/thời gian, giao dịch không rõ đơn, số tiền khác biệt lớn và giao dịch ngoài giờ. `TRUNG` là nghi trùng theo nội dung, không khẳng định cả hai lần thanh toán thành công. Tệp CSV demo lưu sẵn có cùng cấu trúc và tình huống; hàm tạo mẫu dùng ngày hệ thống mặc định.

---

## 4. Cấu trúc code

```
app.py                  điều hướng, thanh bên (nguồn dữ liệu)
views/
  overview.py           Tổng quan: chỉ số, biểu đồ, việc cần xử lý
  data.py               Dữ liệu: upload 2 file, dữ liệu mẫu, xem trước, cảnh báo chất lượng
  recon.py              Đối soát: bảng kết quả, bộ lọc, chi tiết từng dòng
  ai.py                  Phân tích cảnh báo theo quy tắc + AI Copilot
  report.py              Giao diện báo cáo và tải Excel / CSV
  report_export.py       Dựng bảng, định dạng và xuất workbook Excel
ui/
  state.py              lưu dữ liệu trong phiên, chạy pipeline (có cache)
  fmt.py                định dạng tiền, ngày, nhãn trạng thái
  theme.py              giao diện dùng chung, hero, KPI, biểu đồ và CSS
engine/                 ← PHẦN CỦA NGƯỜI 1
  __init__.py           HỢP ĐỒNG hàm giữa giao diện và thuật toán (đọc kỹ)
  data_loader.py        (Người 1) đọc CSV / Excel
  preprocessing.py      (Người 1) chuẩn hóa tên cột, số tiền, ngày giờ
  validation.py         (Người 1) kiểm tra dữ liệu, trả lỗi/cảnh báo
  core.py               cầu nối: dùng 3 file trên, đổi tên cột theo hợp đồng
  _tam_thoi.py          bản tạm cho các hàm core.py chưa có
data/
  sample_orders.csv, sample_transactions.csv   bộ mẫu nhỏ của nhóm (10 đơn)
.streamlit/config.toml  màu giao diện (hồng MoMo), giới hạn upload 20 MB
```

## 5. Bàn giao cho Người 1 (Python/AI)

1. Đọc `engine/__init__.py`: file này mô tả đủ tên hàm, tham số và **tên cột trả về** mà giao diện đang dùng.
2. `engine/core.py` đã có `read_table`, `normalize_orders`, `normalize_transactions` (dùng code của bạn). Viết thêm vào **chính file này** 4 hàm còn lại: `reconcile`, `detect_anomalies`, `copilot`, `make_sample`. Hàm nào có trong `core.py` thì app tự dùng bản của bạn; thanh bên trái ghi rõ hàm nào còn dùng bản tạm.
3. Trạng thái đối soát phải dùng đúng 6 mã: `KHOP`, `SAI_TIEN`, `THIEU_GD`, `TRUNG`, `KHONG_RO_DON`, `CAN_KIEM_TRA`.
4. Nếu cần thư viện mới (`rapidfuzz`, `scikit-learn`...), thêm vào `requirements.txt`.
5. Muốn biết code của bạn đã khớp với giao diện chưa, chạy `streamlit run app.py` rồi mở lần lượt 5 trang. Nếu hàm trả sai cột, trang sẽ hiện thông báo lỗi đỏ ghi rõ tên lỗi.

---

## 6. Kịch bản video demo (khoảng 2 phút 30 giây)

| Thời gian | Màn hình | Lời thoại gợi ý |
| --- | --- | --- |
| 0:00–0:15 | Trang Dữ liệu | "Cuối ngày, chủ quán phải dò từng giao dịch chuyển khoản với từng đơn. FlowTrace làm việc đó trong vài giây." |
| 0:15–0:35 | Tải 2 file mẫu → Phân tích | "Chỉ cần tải file đơn hàng và file sao kê. Hệ thống tự nhận diện cột và chuẩn hóa số tiền, ngày giờ." |
| 0:35–1:00 | Tổng quan | "60 đơn, 50 đơn khớp. 14 trường hợp cần xử lý. 289 nghìn đồng chưa thu, lệch 20 nghìn đồng." |
| 1:00–1:30 | Đối soát → lọc *Sai số tiền* → bấm 1 dòng | "Đơn DH1010 khách chuyển thiếu 5 nghìn. Đơn hàng và giao dịch nằm cạnh nhau, có lý do và độ tin cậy ghép cặp." |
| 1:30–1:55 | AI Analysis → Cảnh báo | "AI chấm điểm từng giao dịch. Khoản 4,8 triệu lúc 3 giờ sáng không gắn với đơn nào bị đánh dấu mức Cao, kèm lý do và việc nên làm." |
| 1:55–2:15 | AI Copilot → bấm *Giao dịch trùng* | "Chủ quán có thể hỏi bằng tiếng Việt, không cần biết Excel." |
| 2:15–2:30 | Báo cáo → Tải Excel | "Xuất báo cáo 4 sheet để lưu sổ hoặc gửi kế toán." |

Mẹo quay: dùng chế độ trình duyệt tiếng Việt để số tiền hiện dấu chấm, phóng to trang 110%, và tắt các tab khác.
