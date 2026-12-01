# MoMo FlowTrace AI

Ứng dụng web giúp cửa hàng nhỏ **đối soát đơn hàng với giao dịch chuyển khoản**, phát hiện sai lệch theo quy tắc (thiếu tiền, nghi trùng, sai số tiền, giao dịch chưa rõ đơn) và xem lý do/đề xuất kiểm tra. Copilot trả lời dựa trên dữ liệu đang tải; điểm bất thường không phải xác suất gian lận.

> Trạng thái: hoàn chỉnh. Đọc file, chuẩn hóa, kiểm tra dữ liệu, đối soát, chấm điểm cảnh báo theo quy tắc, Copilot và xuất báo cáo đều chạy trên dữ liệu thật người dùng tải lên.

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
  core.py               cầu nối: dùng các file trên, đổi tên cột theo hợp đồng giao diện
  logic.py              đối soát, chấm điểm cảnh báo theo quy tắc, Copilot, dữ liệu mô phỏng
data/
  sample_orders.csv, sample_transactions.csv   bộ mẫu nhỏ của nhóm (10 đơn)
.streamlit/config.toml  màu giao diện (hồng MoMo), giới hạn upload 20 MB
```

## 5. Kiểm thử

Chạy ở thư mục gốc của repo (cần cài `requirements.txt` trước):

```bash
python test_flowtrace.py    # đối soát: 6 nhóm kiểm tra trạng thái, dữ liệu thiếu/sai định dạng
python test_demo_data.py    # bộ dữ liệu mô phỏng khớp với data/demo_expected_results.json
python test_copilot.py      # Copilot: 9 nhóm câu hỏi, dữ liệu rỗng/thiếu cột
python test_report.py       # báo cáo Excel: sheet, định dạng, bộ lọc, màu trạng thái
```

Muốn thêm trạng thái hoặc đổi tên cột trả về, đọc `engine/__init__.py` trước: file này quy định tên hàm và tên cột mà giao diện đang dùng. Trạng thái đối soát dùng đúng 6 mã `KHOP`, `SAI_TIEN`, `THIEU_GD`, `TRUNG`, `KHONG_RO_DON`, `CAN_KIEM_TRA`.

---

## 6. Kịch bản video demo (khoảng 2 phút 30 giây)

Dùng **bộ dữ liệu mô phỏng** (8 đơn, 9 giao dịch) để số liệu trên màn hình khớp với lời thoại.

| Thời gian | Màn hình | Lời thoại gợi ý |
| --- | --- | --- |
| 0:00–0:15 | Trang Dữ liệu | "Cuối ngày, chủ quán phải dò từng giao dịch chuyển khoản với từng đơn. FlowTrace làm việc đó trong vài giây." |
| 0:15–0:35 | Bấm **Dùng dữ liệu mẫu** | "Chỉ cần tải file đơn hàng và sao kê. Hệ thống tự nhận diện cột, chuẩn hóa số tiền, ngày giờ và kiểm tra lỗi dữ liệu." |
| 0:35–1:00 | Tổng quan | "8 đơn, 9 giao dịch. Chỉ 3 đơn khớp hoàn toàn; 7 trường hợp cần rà soát. 180 nghìn đồng chưa thấy giao dịch, lệch 25 nghìn đồng do chuyển sai tiền." |
| 1:00–1:30 | Đối soát → bấm dòng **DH-UNDER** | "Khách chuyển thiếu 5 nghìn. Đơn và giao dịch nằm cạnh nhau, có lý do và độ tin cậy ghép cặp." Tiếp: bấm **DH-DUP** — "hai giao dịch cùng tham chiếu một đơn, hệ thống đánh dấu nghi trùng để kiểm tra sao kê." |
| 1:30–1:55 | Phân tích & Copilot → Phân tích cảnh báo | "Mỗi giao dịch được chấm điểm cảnh báo theo quy tắc: khoản 5 triệu khác biệt lớn, khoản lúc 3 giờ sáng ngoài giờ bán — kèm lý do và việc nên làm." |
| 1:55–2:15 | Tab AI Copilot → gõ *"Có giao dịch nào bị trùng không?"* | "Chủ quán hỏi bằng tiếng Việt; Copilot trả lời từ chính dữ liệu đã đối soát." |
| 2:15–2:30 | Báo cáo → Tải Excel | "Xuất báo cáo 4 sheet để lưu sổ hoặc gửi kế toán. FlowTrace hỗ trợ rà soát, không thay thế xác nhận của ngân hàng." |

Mẹo quay: dùng trình duyệt tiếng Việt để số tiền hiện dấu chấm, phóng to trang 110%, tắt các tab khác. Trước khi quay, mở link app trước vài phút để app "thức dậy".
