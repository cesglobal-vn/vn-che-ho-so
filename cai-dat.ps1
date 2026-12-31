# Cài CES DocShield trên Windows cho Claude Code, Codex, Antigravity. Không cần quyền quản trị, không đụng Python có sẵn.
param(
  [string]$DuAn = (Join-Path $HOME 'ho-so-an-toan'),
  [string]$NoiCai = (Join-Path $HOME '.che-ho-so'),
  [string]$Nguon = 'https://github.com/cesglobal-vn/ces-docshield/archive/refs/heads/main.zip',
  [string]$BaoVe,
  [switch]$KhongModel
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONUTF8 = '1'
function Dung($loi) { Write-Host "LỖI: $loi" -ForegroundColor Red; exit 1 }

Write-Host '1/4. Kiểm tra uv (trình cài Python)...'
$uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
if (-not $uv) { $uv = Join-Path $HOME '.local\bin\uv.exe' }
if (-not (Test-Path $uv)) {
  powershell -NoProfile -ExecutionPolicy Bypass -Command 'irm https://astral.sh/uv/install.ps1 | iex'
  if (-not (Test-Path $uv)) { Dung 'Không cài được uv. Xem https://docs.astral.sh/uv/' }
}

Write-Host '2/4. Cài công cụ...'
# Đặt trong thư mục người dùng, không dùng AppData: Claude Desktop có thể giữ riêng những gì ghi vào AppData.
$env:UV_PYTHON_INSTALL_DIR = Join-Path $NoiCai 'python'
$app = Join-Path $NoiCai 'app'
$py = Join-Path $app 'Scripts\python.exe'
if (-not (Test-Path $py)) { & $uv venv -q --managed-python --python 3.12 $app; if ($LASTEXITCODE) { Dung 'Không tạo được môi trường Python.' } }
$goi = if ($KhongModel) { 'che-ho-so' } else { 'che-ho-so[model]' }
if (Test-Path $Nguon) { $Nguon = ([Uri](Resolve-Path $Nguon).Path).AbsoluteUri }
& $uv pip install -q --python $py --reinstall-package che-ho-so "$goi @ $Nguon"
if ($LASTEXITCODE) { Dung 'Không cài được công cụ. Kiểm tra mạng rồi chạy lại.' }

& $py -m che_ho_so.lenh tai-ocr
if ($LASTEXITCODE) { Write-Host 'Chưa tải được bộ đọc chữ. Chưa đọc được file scan, các loại khác vẫn dùng được.' -ForegroundColor Yellow }
if ($KhongModel) { Write-Host '3/4. Bỏ qua model, chỉ dùng quy tắc.' }
else {
  Write-Host '3/4. Tải model tìm tên riêng (khoảng 410 MB)...'
  & $py -m che_ho_so.lenh tai-model
  if ($LASTEXITCODE) { Write-Host 'Chưa tải được model. Công cụ vẫn dùng được bằng quy tắc; chạy lại lệnh cài để tải tiếp.' -ForegroundColor Yellow }
}

Write-Host '4/4. Tạo thư mục làm việc và kiểm tra...'
if (Test-Path (Join-Path $DuAn '.mcp.json')) { Write-Host "Giữ nguyên thư mục đã có: $DuAn" }
else { & $py -m che_ho_so.lenh cai $DuAn; if ($LASTEXITCODE) { Dung 'Không tạo được thư mục làm việc.' } }
& $py -m che_ho_so.lenh kiem-tra $DuAn
if ($LASTEXITCODE) { Dung 'Kiểm tra chưa đạt, chưa nên dùng.' }

if ($BaoVe) {
  Write-Host 'Bật bảo vệ tự động...'
  & $py -m che_ho_so.lenh them $BaoVe
  if ($LASTEXITCODE) { Dung 'Chưa bảo vệ được thư mục.' }
  & $py -m che_ho_so.lenh gan-hook
  if ($LASTEXITCODE) { Dung 'Chưa gắn được hook.' }
}
