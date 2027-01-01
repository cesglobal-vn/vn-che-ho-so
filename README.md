# VN DocShield

**Che thông tin nhạy cảm trong hợp đồng, báo giá, dự toán ngay trên máy, trước khi AI đọc.** Dùng được với Claude Code, Codex và Antigravity.

AI nhận nội dung có mã như `[SO_TIEN_1]`, `[TEN_DON_VI_2]` và làm việc trên mã. File kết quả trên máy có đầy đủ số liệu thật.

> **Bản thử nghiệm 0.5.** Cần tự kiểm tra bằng hồ sơ giả lập trước khi dùng với hồ sơ thật. Không dùng cho hồ sơ thuộc diện mật. Tên riêng vẫn có thể sót, người duyệt cần đọc toàn bộ văn bản trước khi bấm Đồng ý.

## Cơ chế hoạt động

![Sơ đồ cơ chế hoạt động của VN DocShield](hinh/01_co-che.svg)

1. Người dùng khai báo một lần các thư mục chứa hồ sơ quan trọng. File giữ nguyên vị trí.
2. Hook tự chạy mỗi khi AI định mở file hoặc chạy lệnh, dù phiên làm việc được mở ở thư mục nào.
3. File thuộc thư mục được bảo vệ thì hook tạo bản đã che. Hồ sơ mới sẽ hiện cửa sổ duyệt; hồ sơ đã duyệt và không thay đổi nội dung thì không hỏi lại.
4. AI đọc bản đã che thay cho bản gốc.
5. AI soạn nội dung với mã, gọi công cụ lưu file. Công cụ ghép số thật và ghi vào thư mục `ket-qua`.

![Cửa sổ duyệt, chỗ tô vàng sẽ được thay bằng mã](hinh/02_cua-so-duyet.png)

*Cửa sổ duyệt với dữ liệu giả lập. Bấm một dòng bên phải để bật hoặc tắt; bôi đen phần còn sót rồi bấm "Che thêm phần bôi đen".*

### Hook và MCP

| Thành phần | Vai trò |
|---|---|
| Hook | Tự kiểm tra từng lần AI mở file, tìm kiếm, chạy lệnh. AI không cần nhớ và không tự tắt được trong lúc làm việc |
| MCP `che-ho-so` | Cung cấp công cụ đọc bản đã che, sửa Excel, lưu Word và Excel có số thật |

### Cách xử lý trên từng công cụ AI

| | Claude Code | Codex | Antigravity |
|---|---|---|---|
| Đọc file | Đổi sang bản đã che (PDF, ảnh, văn bản); Word, Excel đọc qua MCP | Chặn lệnh đọc, chỉ tới bản đã che | Đổi sang bản đã che |
| Lệnh, tìm kiếm, ghi vào thư mục bảo vệ | Chặn | Chặn | Chặn |
| Gọi file bằng `@` | Chặn từ câu lệnh | Chặn từ câu lệnh | Không dùng, xem mục Giới hạn |
| Việc cần làm sau khi cài | Mở phiên mới | Mở phiên mới, gõ `/hooks`, đồng ý tin cậy hook `che-ho-so` | Mở phiên mới |

Hook của Codex **không chạy** cho tới khi được tin cậy bằng `/hooks`. Sau mỗi lần hook thay đổi, Codex yêu cầu xác nhận lại.

## Cài đặt

Mở Claude Code, Codex hoặc Antigravity, dán câu sau và thay đường dẫn bằng thư mục hồ sơ của mình:

```text
Cài VN DocShield cho tôi theo mục "Hướng dẫn cho AI" trong README của https://github.com/andyluu98/vn-docshield. Thư mục cần bảo vệ: D:\Hop-dong
```

Yêu cầu: mạng Internet, khoảng 1 GB ổ đĩa trống, Claude Code từ 2.1.295 nếu dùng Claude Code. Không cần cài Python trước, không cần quyền quản trị, không cần card màn hình.

### Hướng dẫn cho AI

Người dùng nhờ cài thì làm đúng các bước sau, không tự viết cách cài khác.

1. Hỏi thư mục cần bảo vệ nếu người dùng chưa nêu. Không chọn cả ổ đĩa hoặc thư mục người dùng.
2. Bước cài sẽ thêm hook và MCP vào cài đặt chung của các công cụ AI có trên máy (`~/.claude`, `~/.codex`, `~/.gemini/config`). Báo cho người dùng và chờ đồng ý. File cũ được sao lưu vào `_backup` cạnh từng file.
3. Windows, chạy bằng PowerShell:

```powershell
irm https://raw.githubusercontent.com/andyluu98/vn-docshield/main/cai-dat.ps1 -OutFile "$HOME\cai-dat-vn-docshield.ps1"
```

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$HOME\cai-dat-vn-docshield.ps1" -BaoVe "D:\Hop-dong"
```

   Lệnh thứ hai tải khoảng 550 MB: chạy nền hoặc đặt thời gian chờ 10 phút. Máy yếu hoặc mạng chậm thì thêm `-KhongModel`.

4. macOS (chưa thử trên máy thật, báo trước cho người dùng):

```bash
curl -fsSL https://raw.githubusercontent.com/andyluu98/vn-docshield/main/cai-dat.sh -o ~/cai-dat-vn-docshield.sh && BAO_VE="$HOME/Documents/Hop-dong" sh ~/cai-dat-vn-docshield.sh
```

5. Đọc kết quả. Có dòng `[LỖI]`, `LỖI:` hoặc `CHƯA DÙNG ĐƯỢC` thì nói rõ là chưa dùng được, không tự sửa cài đặt khóa. Chỉ có dòng `[BỎ QUA]` thì vẫn dùng được, độ chính xác thấp hơn.
6. Nhắc người dùng mở **phiên mới**; dùng Codex thì gõ `/hooks` và đồng ý tin cậy. Không đọc hồ sơ trong phiên đang cài, vì phiên này chưa có khóa.

## Cách sử dụng

Mở phiên AI ở bất kỳ thư mục nào và nhắn như bình thường, không cần dấu `@`:

```text
Đọc hợp đồng Trúc Lâm trong D:\Hop-dong, soạn thư nhắc thanh toán, lưu Word
```

```text
Đọc dự toán tầng 3 trong D:\Hop-dong, thêm cột thành tiền bằng công thức, lưu Excel
```

Kiểm tra cửa sổ duyệt, bấm **Đồng ý**, rồi mở kết quả tại `D:\Hop-dong\ket-qua`. Nên thử lần đầu bằng một file giả lập và xác nhận AI chỉ thấy mã.

### Quản lý thư mục bảo vệ

Người dùng tự chạy các lệnh này trong PowerShell. Khi hook đã bật, AI không được phép chạy.

| Việc | Lệnh |
|---|---|
| Thêm thư mục | `& "$HOME\.che-ho-so\app\Scripts\che-ho-so.exe" them "D:\Ke-toan"` |
| Xem danh sách | `& "$HOME\.che-ho-so\app\Scripts\che-ho-so.exe" ds` |
| Thôi bảo vệ | `& "$HOME\.che-ho-so\app\Scripts\che-ho-so.exe" bo TM1` |
| Gắn hook | `& "$HOME\.che-ho-so\app\Scripts\che-ho-so.exe" gan-hook` |
| Gỡ hook | `& "$HOME\.che-ho-so\app\Scripts\che-ho-so.exe" go-hook` |

- Thêm `claude`, `codex` hoặc `antigravity` sau `gan-hook`, `go-hook` để chọn từng công cụ; thêm `--du-an "D:\du-an"` để chỉ gắn cho một dự án.
- Trên macOS, thay phần đầu bằng `~/.che-ho-so/app/bin/che-ho-so`.
- Cập nhật: chạy lại bộ cài. Hồ sơ, bảng mã và danh sách thư mục giữ nguyên.
- **Chạy `go-hook` trước khi xóa thư mục `.che-ho-so`.** Hook bị mất chương trình thì Claude Code sẽ chặn mọi thao tác.

### Chế độ khóa chặt cho hồ sơ nhạy cảm nhất

Bộ cài tạo sẵn thư mục `ho-so-an-toan` trong thư mục người dùng, dành cho Claude Code. Đặt hồ sơ vào `ho-so-goc`, mở phiên tại `ho-so-an-toan`. Trong thư mục này, AI không chạy được lệnh, không dùng được công cụ khác và không nhận file đính kèm.

| | Bảo vệ tự động | Khóa chặt |
|---|---|---|
| Vị trí hồ sơ | Giữ nguyên | Đặt vào `ho-so-an-toan\ho-so-goc` |
| Nơi mở phiên | Bất kỳ | Trong `ho-so-an-toan` |
| AI chạy lệnh | Được, trừ lệnh đụng tới thư mục bảo vệ | Không |
| Công cụ AI | Claude Code, Codex, Antigravity | Claude Code |
| Phù hợp | Công việc hằng ngày | Hồ sơ nhạy cảm nhất |

Tạo thêm thư mục khóa chặt: `& "$HOME\.che-ho-so\app\Scripts\che-ho-so.exe" cai "D:\du-an-khac"`

## Ghi nhớ lựa chọn của người dùng

Mỗi lần bấm **Đồng ý**, công cụ lưu lại lựa chọn trên máy và áp dụng cho các hồ sơ sau trong cùng thư mục bảo vệ. Hồ sơ cùng khách hàng, cùng dự án vì vậy được che chính xác hơn và người duyệt thao tác ít hơn.

| Người dùng đã làm | Ở hồ sơ sau |
|---|---|
| Đồng ý che "Công ty Sông Mây" | Tự đánh dấu che, dùng lại đúng mã cũ `[TEN_DON_VI_1]` |
| Bôi đen "Dự án Hải Âu" và bấm "Che thêm phần bôi đen" | Tự nhận ra và đánh dấu che |
| Bỏ chọn một mục không cần che | Không đánh dấu lại mục đó |
| Đã duyệt hồ sơ, nội dung không thay đổi | Mở thẳng bản đã che, không hỏi lại |

- Ghi nhớ theo **từng giá trị cụ thể**, không suy ra quy tắc mới. Tên khách hàng hoặc số tiền chưa từng gặp vẫn do quy tắc và mô hình tìm.
- Mỗi thư mục bảo vệ có bộ nhớ riêng. Lựa chọn ở `D:\Hop-dong` không áp dụng cho `D:\Ke-toan`.
- Hồ sơ mới vẫn hiện cửa sổ duyệt để người dùng kiểm tra.
- Cần đổi lựa chọn cũ thì bật, tắt hoặc bôi đen lại trong cửa sổ duyệt của hồ sơ mới. Lựa chọn mới nhất được áp dụng.
- Bộ nhớ nằm tại `~/.che-ho-so` trên máy, không gửi đi và không dùng để huấn luyện mô hình.

## Mô hình AI chạy trên máy

Việc nhận diện gồm ba lớp, đều chạy trên máy người dùng:

| Lớp | Nhiệm vụ | Thời điểm chạy |
|---|---|---|
| 1. Quy tắc | Tìm số tiền, tài khoản, mã số thuế, CCCD, điện thoại, email, số hợp đồng, tên đơn vị, địa chỉ theo mẫu | Mọi hồ sơ |
| 2. Bộ nhớ | Tìm lại các giá trị người dùng đã duyệt | Mọi hồ sơ |
| 3. Mô hình GLiNER PII | Gợi ý thêm tên người, đơn vị, dự án, địa chỉ mà quy tắc chưa thấy | Chỉ khi có hồ sơ mới |

Mô hình chỉ gợi ý, người dùng là người quyết định. Cửa sổ duyệt mở ngay với kết quả của lớp 1 và 2; gợi ý của mô hình được thêm sau, có chữ "(AI)". Chạy xong, mô hình tự thoát và trả lại RAM.

| Thông số | Giá trị |
|---|---|
| Mô hình | [blinzl/gliner_multi_pii-v1-q8w](https://huggingface.co/blinzl/gliner_multi_pii-v1-q8w), bản nén, giấy phép Apache-2.0 |
| Dung lượng tải | Khoảng 410 MB, tải một lần khi cài, có kiểm tra mã SHA-256 |
| Phần cứng | CPU, tối đa 4 luồng, không cần card màn hình |
| Tốc độ | Khoảng 0,65 giây cho mỗi 110 từ |
| RAM đỉnh | Khoảng 560 MB |
| Đọc file scan | Tesseract tiếng Việt, khoảng 12 MB |

Tốc độ và RAM đo trên máy phát triển ngày 30/12/2026, giới hạn 4 luồng CPU; chưa đo trên laptop cấu hình thấp. Không cài mô hình (`-KhongModel`) thì công cụ vẫn hoạt động bằng quy tắc và bộ nhớ, độ chính xác thấp hơn.

## Đọc được gì

| Loại | Ghi chú |
|---|---|
| Word `.docx` | Bảng có cột tiền thì che mọi số, trừ STT và khối lượng; bảng không có tiêu đề thì che hết số. Không đọc ảnh, ghi chú, số điều khoản đánh tự động; công cụ sẽ báo |
| Excel `.xlsx`, `.xlsm` | Sheet có chữ về tiền thì mọi số thành `#`, trừ số thứ tự. Sheet không có chữ về tiền thì hiện thêm số ở cột khối lượng, số lượng. Bỏ qua sheet ẩn |
| PDF có chữ | Số có dấu phân cách nghìn được che. Trong bảng giá, số có một hoặc hai chữ số có thể lộ; công cụ sẽ báo |
| `.doc`, `.xls` | Chưa đọc. Mở bằng Word, Excel rồi lưu thành `.docx`, `.xlsx` |
| PDF scan, ảnh `.jpg` `.png` `.tif` | Đọc chữ bằng Tesseract trên máy, xem mục dưới |
| `.txt`, `.md`, `.csv` | |

## Sửa Excel

`sua_excel` chỉ thay đúng những ô được yêu cầu trong bản sao; ảnh, biểu đồ, macro, ô gộp và các ô khác giữ nguyên. Có thể thêm sheet tổng hợp mới.

- Công thức được tính khi mở bằng Excel. AI không thấy kết quả, nên người dùng cần mở file kiểm tra.
- Từ chối: hàm gửi dữ liệu ra ngoài (`WEBSERVICE`, `HYPERLINK`...), liên kết file khác, công thức mảng, tiêu đề của bảng dạng Table, ô giữa vùng gộp.
- Chưa sửa được trên file Word gốc: `luu_word` tạo file mới.

## File scan

Ảnh được làm sạch (lọc mực đỏ của dấu mộc, chỉnh thẳng, phóng to) rồi đọc chữ ngay trên máy; ảnh không gửi đi. Cửa sổ duyệt hiện ảnh gốc bên cạnh chữ đọc được, từ máy đọc không chắc thì tô hồng. Quy tắc che cho scan rộng hơn, nên sẽ che dư nhiều hơn.

- **Số liệu đọc từ scan có thể sai.** Luôn đối chiếu số tiền, số tài khoản trong file kết quả với bản gốc.
- Chữ viết tay, bảng phức tạp, dấu mộc xanh hoặc đen đè lên chữ: kết quả kém.
- Ảnh nằm trong file Word chưa được đọc.
- Chữ đã đọc được lưu cùng chỗ với bảng mã để lần sau không phải đọc lại.

## Giới hạn

**Phần chặn tự động**

- Hook nhận diện lệnh theo đường dẫn và tên thư mục. Đoạn mã hoặc chương trình tự ghép đường dẫn khi chạy có thể vượt qua. Hồ sơ nhạy cảm nhất cần dùng chế độ khóa chặt.
- File đính kèm, ảnh dán vào khung chat đi thẳng tới AI, không qua hook. Antigravity không có bước kiểm tra câu lệnh, nên không gọi hồ sơ bằng `@`.
- Số liệu do người dùng tự gõ vào câu lệnh không được che ở chế độ tự động.
- Codex và Antigravity có thể bỏ qua hook nếu chương trình của hook không khởi động được. Sau khi cập nhật hoặc di chuyển bộ cài, cần thử lại bằng một file giả lập.
- Bản sao hồ sơ nằm ngoài thư mục bảo vệ không được che.

**Phần nhận diện**

- Quy tắc nhận diện không bắt được hết, nhất là tên riêng đứng một mình. Người duyệt cần đọc cả văn bản.
- Khối lượng, tỷ lệ trong văn bản và ngày tháng không được che.
- Thử ngày 31/12/2026 trên 6 hồ sơ giả lập, có model, không có người duyệt: sót 1 trên 112 số tiền, 8 trên 67 tên riêng, 1 trên 22 mã số. Một phần quy tắc đã được chỉnh sau khi xem lỗi trên chính bộ này, nên hồ sơ thật có thể sót nhiều hơn.
- Tên gọi trống như "gửi Nam", "Kiệt làm" hay bị sót nhất. Biên bản họp cần đọc kỹ nhất.
- Số kiểu "85,125" không rõ là hàng nghìn hay số lẻ thì công cụ báo lỗi, không tự đoán.
- Bảng đối chiếu mã và bản đã che nằm ở `~/.che-ho-so`. Bảng đối chiếu lưu dạng chữ thường, chưa mã hóa.

**Riêng chế độ khóa chặt**

- Tin nhắn có số tài khoản, số tiền, email, số hợp đồng hoặc `@file` bị chặn. Tên riêng chưa có trong bảng mã thì không bị chặn.
- File đính kèm bị chặn từ Claude Code 2.1.348. Bản cũ hơn không báo cho hook biết có đính kèm.

## Dành cho người phát triển

```powershell
uv sync --extra model
```

```powershell
uv run pytest
```

| File | Nội dung |
|---|---|
| `src/che_ho_so/tu_dong.py` | Hook tự động cho ba công cụ AI |
| `src/che_ho_so/gan.py` | Gắn, gỡ hook và MCP |
| `src/che_ho_so/khoa.py` | Hook của chế độ khóa chặt |
| `src/che_ho_so/nhan_dien.py` | Quy tắc nhận diện thông tin nhạy cảm |

## Tác giả

Andy Luu ([andyluu98](https://github.com/andyluu98)). Giấy phép MIT. Model GLiNER PII do urchade và blinzl phát hành, bộ đọc chữ tiếng Việt của dự án Tesseract; cả hai theo Apache-2.0, được tải riêng khi cài.
