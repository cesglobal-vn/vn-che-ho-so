# Che hồ sơ

> **Cảnh báo, 31/12/2026: chưa dùng cho file Excel và hồ sơ thật.** Bản 0.3 còn để lộ một phần đơn giá trong bảng và có trường hợp trả sai số trong Excel. Bản sửa đang được làm. Hiện chỉ nên thử với hồ sơ giả lập.

Để Claude Code làm việc với hợp đồng, biên bản, dự toán mà không nhận được số thật. Mọi bước che chạy trên máy.

> Bản thử nghiệm 0.3. Quy tắc vẫn có thể sót. Chưa dùng cho hồ sơ thật khi chưa tự kiểm tra; không dùng cho hồ sơ thuộc diện mật.

## Cách hoạt động

1. Người dùng nhắn: "Đọc hợp đồng Minh Họa, soạn thư nhắc thanh toán".
2. Claude gọi công cụ `doc_ho_so`. Công cụ đọc file trên máy và thay thông tin nhạy cảm bằng mã như `[SO_TIEN_1]`.
3. Hồ sơ mới sẽ hiện một cửa sổ để người dùng thêm, bớt chỗ che và bấm đồng ý. Hồ sơ đã duyệt thì không hỏi lại.
4. Claude làm việc trên mã, rồi gọi `luu_word` hoặc `luu_excel`. File trong `ket-qua` có số thật.

Phần khóa (hook `PreToolUse`) chặn Claude mở thẳng hồ sơ gốc, chạy Bash, PowerShell và dùng công cụ khác. Phần khóa bị hỏng thì Claude cũng bị chặn.

## Cài đặt

Mở Claude Code, dán câu sau:

```text
Cài công cụ che hồ sơ cho tôi theo mục "Hướng dẫn cho Claude" trong README của https://github.com/cesglobal-vn/vn-che-ho-so
```

Claude tải bộ cài, chạy và báo kết quả kiểm tra. Cần mạng, khoảng 1 GB ổ đĩa trống, Claude Code từ 2.1.295. Không cần cài Python trước, không cần quyền quản trị, không cần card màn hình.

### Bắt đầu dùng

1. Bỏ hồ sơ vào `ho-so-an-toan\ho-so-goc` trong thư mục người dùng.
2. Mở **phiên mới** trong Claude Code tại thư mục `ho-so-an-toan`. Đồng ý tin cậy thư mục và bật `che-ho-so`.
3. Nhắn: "Đọc hợp đồng ..., tóm tắt, lưu Word". Kiểm tra cửa sổ duyệt rồi bấm Đồng ý.
4. Mở kết quả trong thư mục `ket-qua`.

Phiên đang mở ở thư mục khác **không** được bảo vệ.

### Hướng dẫn cho Claude

Người dùng nhờ cài thì làm đúng các bước sau, không tự viết cách cài khác.

1. Windows, chạy bằng PowerShell:

```powershell
irm https://raw.githubusercontent.com/cesglobal-vn/vn-che-ho-so/main/cai-dat.ps1 -OutFile "$HOME\cai-dat-che-ho-so.ps1"
```

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$HOME\cai-dat-che-ho-so.ps1"
```

   Lệnh thứ hai tải khoảng 550 MB: chạy nền hoặc đặt thời gian chờ 10 phút. Người dùng muốn thư mục khác thì thêm `-DuAn "đường dẫn"`; máy yếu hoặc mạng chậm thì thêm `-KhongModel`.

2. macOS (chưa thử trên máy thật, báo trước cho người dùng):

```bash
curl -fsSL https://raw.githubusercontent.com/cesglobal-vn/vn-che-ho-so/main/cai-dat.sh -o ~/cai-dat-che-ho-so.sh && sh ~/cai-dat-che-ho-so.sh
```

3. Đọc phần kiểm tra ở cuối. Có dòng `[LỖI]` hoặc `CHƯA DÙNG ĐƯỢC` thì nói rõ là chưa dùng được, không tự sửa cài đặt khóa. Chỉ có dòng `[BỎ QUA]` thì vẫn dùng được, độ chính xác thấp hơn.
4. Nhắc người dùng mở phiên mới tại thư mục vừa tạo. Không đọc hồ sơ của họ trong phiên đang cài, vì phiên này chưa có khóa.

### Cập nhật, tạo thêm dự án

Cập nhật: chạy lại bộ cài, hồ sơ và bảng mã giữ nguyên. Tạo thêm thư mục dự án:

```powershell
& "$HOME\.che-ho-so\app\Scripts\che-ho-so.exe" cai "D:\du-an-khac"
```

## Model tìm thêm

Model [GLiNER PII bản nén](https://huggingface.co/blinzl/gliner_multi_pii-v1-q8w) (Apache-2.0) chạy trên CPU, chỉ khi gặp hồ sơ mới. Cửa sổ duyệt mở ngay với kết quả của quy tắc; gợi ý của model thêm vào sau, có chữ "(AI)". Model xong thì thoát và trả lại RAM.

Đo trên máy phát triển ngày 30/12/2026, giới hạn 4 luồng CPU: khoảng 0,65 giây cho mỗi 110 từ, RAM đỉnh khoảng 560 MB. Chưa đo trên laptop cấu hình thấp. Thiếu model thì công cụ vẫn chạy bằng quy tắc.

## Đọc được gì

| Loại | Ghi chú |
|---|---|
| Word `.docx` | Không đọc ảnh, hộp chữ, ghi chú; công cụ sẽ báo |
| Excel `.xlsx` | Bỏ qua sheet ẩn; số trong cột tiền và số từ 100.000 được che |
| PDF có chữ | |
| PDF scan, ảnh `.jpg` `.png` `.tif` | Đọc chữ bằng Tesseract trên máy, xem mục dưới |
| `.txt`, `.md`, `.csv` | |

## File scan

Ảnh được làm sạch (lọc mực đỏ của dấu mộc, chỉnh thẳng, phóng to) rồi đọc chữ ngay trên máy; ảnh không gửi đi. Cửa sổ duyệt hiện ảnh gốc bên cạnh chữ đọc được, từ máy đọc không chắc thì tô hồng. Quy tắc che cho scan rộng hơn, nên sẽ che dư nhiều hơn.

- **Số liệu đọc từ scan có thể sai.** Luôn đối chiếu số tiền, số tài khoản trong file kết quả với bản gốc.
- Chữ viết tay, bảng phức tạp, dấu mộc xanh hoặc đen đè lên chữ: kết quả kém.
- Ảnh nằm trong file Word chưa được đọc.
- Chữ đã đọc được lưu cùng chỗ với bảng mã để lần sau không phải đọc lại.

## Giới hạn

- Quy tắc nhận diện không bắt được hết, nhất là tên riêng đứng một mình. Người duyệt cần đọc cả văn bản.
- Tin nhắn có số tài khoản, số tiền, email, số hợp đồng hoặc `@file` bị chặn. Tên riêng chưa có trong bảng mã thì không bị chặn.
- File đính kèm bị chặn từ Claude Code 2.1.348. Bản cũ hơn không báo cho hook biết có đính kèm.
- Khối lượng, tỷ lệ và ngày tháng không được che.
- Bảng đối chiếu mã nằm ở `~/.che-ho-so`, lưu dạng chữ thường, chưa mã hóa.
- Phần khóa chỉ dành cho Claude Code. Chưa có cho Codex và Antigravity.

## Kiểm thử

```powershell
uv sync --extra model
```

```powershell
uv run pytest
```

`tests/test_goi_gui_di.py` chạy Claude Code thật với một máy chủ giả trên máy và kiểm tra từng gói gửi đi.

## Tác giả

CES AI Security, CES Global. Giấy phép MIT. Model GLiNER PII do urchade và blinzl phát hành, bộ đọc chữ tiếng Việt của dự án Tesseract; cả hai theo Apache-2.0, được tải riêng khi cài.
