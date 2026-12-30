# Che hồ sơ

Để Claude Code làm việc với hợp đồng, biên bản, dự toán mà không nhận được số thật. Mọi bước che chạy trên máy.

> Bản thử nghiệm 0.1. Quy tắc vẫn có thể sót. Chưa dùng cho hồ sơ thật khi chưa tự kiểm tra; không dùng cho hồ sơ thuộc diện mật.

## Cách hoạt động

1. Người dùng nhắn: "Đọc hợp đồng Minh Họa, soạn thư nhắc thanh toán".
2. Claude gọi công cụ `doc_ho_so`. Công cụ đọc file trên máy và thay thông tin nhạy cảm bằng mã như `[SO_TIEN_1]`.
3. Hồ sơ mới sẽ hiện một cửa sổ để người dùng thêm, bớt chỗ che và bấm đồng ý. Hồ sơ đã duyệt thì không hỏi lại.
4. Claude làm việc trên mã, rồi gọi `luu_word` hoặc `luu_excel`. File trong `ket-qua` có số thật.

Phần khóa (hook `PreToolUse`) chặn Claude mở thẳng hồ sơ gốc, chạy Bash, PowerShell và dùng công cụ khác. Phần khóa bị hỏng thì Claude cũng bị chặn.

## Cài đặt

Cần [uv](https://docs.astral.sh/uv/) và Claude Code từ 2.1.295.

```powershell
uv sync
```

```powershell
uv run che-ho-so cai "D:\du-an-thu"
```

Muốn thêm model tìm tên riêng (tải khoảng 410 MB, không cần card màn hình):

```powershell
uv sync --extra model
```

```powershell
uv run che-ho-so tai-model
```

Lệnh `cai` tạo `ho-so-goc`, `ket-qua`, `lam-viec` và các file cài đặt. Bỏ hồ sơ vào `ho-so-goc`, mở thư mục bằng Claude Code, chấp nhận tin cậy thư mục và MCP `che-ho-so`.

## Model tìm thêm

Model [GLiNER PII bản nén](https://huggingface.co/blinzl/gliner_multi_pii-v1-q8w) (Apache-2.0) chạy trên CPU, chỉ khi gặp hồ sơ mới. Cửa sổ duyệt mở ngay với kết quả của quy tắc; gợi ý của model thêm vào sau, có chữ "(AI)". Model xong thì thoát và trả lại RAM.

Đo trên máy phát triển ngày 30/12/2026, giới hạn 4 luồng CPU: khoảng 0,65 giây cho mỗi 110 từ, RAM đỉnh khoảng 560 MB. Chưa đo trên laptop cấu hình thấp. Thiếu model thì công cụ vẫn chạy bằng quy tắc.

## Đọc được gì

| Loại | Ghi chú |
|---|---|
| Word `.docx` | Không đọc ảnh, hộp chữ, ghi chú; công cụ sẽ báo |
| Excel `.xlsx` | Bỏ qua sheet ẩn; số trong cột tiền và số từ 100.000 được che |
| PDF có chữ | Bản scan bị từ chối |
| `.txt`, `.md`, `.csv` | |

## Giới hạn

- Quy tắc nhận diện không bắt được hết, nhất là tên riêng đứng một mình. Người duyệt cần đọc cả văn bản.
- Tin nhắn có số tài khoản, số tiền, email, số hợp đồng hoặc `@file` bị chặn. Tên riêng chưa có trong bảng mã thì không bị chặn.
- File đính kèm bị chặn từ Claude Code 2.1.348. Bản cũ hơn không báo cho hook biết có đính kèm.
- Khối lượng, tỷ lệ và ngày tháng không được che.
- Bảng đối chiếu mã nằm ở `~/.che-ho-so`, lưu dạng chữ thường, chưa mã hóa.
- Phần khóa chỉ dành cho Claude Code. Chưa có cho Codex và Antigravity.

## Kiểm thử

```powershell
uv run pytest
```

`tests/test_goi_gui_di.py` chạy Claude Code thật với một máy chủ giả trên máy và kiểm tra từng gói gửi đi.
