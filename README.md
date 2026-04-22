# demo-desktop-app-version-control

Demo ứng dụng **PyQt6** với cơ chế **auto-update** dựa trên **manifest** (SHA256 + URL) và **GitHub Releases** (hoặc máy chủ HTTP cục bộ để thử).

## Cài đặt

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Đóng gói bằng Nuitka (Windows)

1. Cài thêm công cụ build:

   ```bash
   pip install -r requirements-build.txt
   ```

2. Chạy script (PowerShell, từ repo):

   ```powershell
   .\scripts\build_nuitka.ps1
   ```

3. Kết quả: `build\main.dist\DemoApp.exe` cùng `updater.exe` và thư mục `local_server` (phục vụ chế độ `UPDATE_SOURCE=local`). Chạy `DemoApp.exe` trực tiếp trong `main.dist`.

**Ghi chú cập nhật khi đã đóng gói:** manifest trên GitHub nên khai báo `path` trỏ tới tên file thật trong thư mục phân phối (ví dụ `DemoApp.exe`), không phải `main.py`. SHA256 và URL phải khớp asset release. Luồng `main.py` / `updater.py` khi chạy nguồn vẫn như cũ.

## Bước 1 — Thử local (manifest + HTTP)

1. Mở một terminal, vào thư mục `local_server` và chạy máy chủ tĩnh (cổng 8000):

   ```bash
   cd local_server
   python -m http.server 8000
   ```

2. Terminal khác, từ **gốc repo** chạy app (mặc định `UPDATE_SOURCE=local`, đọc `local_server/manifest.json`):

   ```bash
   python main.py
   ```

3. Manifest mẫu khai báo phiên bản **1.1** trong khi `main.py` gốc đang là **1.0**. Chấp nhận cập nhật: `updater.py` tải `patch_main.py`, kiểm tra SHA256, ghi đè `main.py`, rồi mở lại app (nhãn **Phiên bản 1.1**).

**Lưu ý:** Nếu bạn sửa nội dung `local_server/patch_main.py`, hãy tính lại SHA256 và cập nhật trường `sha256` trong `local_server/manifest.json` (ví dụ: `python -c "import hashlib, pathlib; print(hashlib.sha256(pathlib.Path('local_server/patch_main.py').read_bytes()).hexdigest())"`).

**Tùy chọn:** Đặt `LOCAL_MANIFEST_URL` (URL tới `manifest.json`) thay vì đọc file cố định, ví dụ: `set LOCAL_MANIFEST_URL=http://127.0.0.1:8000/manifest.json`.

## Bước 2 — GitHub Releases thật

1. Đặt biến môi trường:

   - `UPDATE_SOURCE=github`
   - `GITHUB_OWNER` — tên user hoặc tổ chức GitHub
   - `GITHUB_REPO` — tên repo
   - `GITHUB_TOKEN` — **chỉ khi repo private** (không đưa token vào mã nguồn)

2. Tạo **Release** mới trên GitHub và đính kèm asset tên đúng **`manifest.json`**. Nội dung manifest giống cấu trúc mẫu: `version`, `files[]` với `path`, `sha256`, `url` (URL tải trực tiếp từ release, dạng `https://github.com/OWNER/REPO/releases/download/TAG/file`).

3. Luồng trong `main.py`: gọi API `GET /repos/{owner}/{repo}/releases/latest` → tìm asset `manifest.json` → tải JSON → so sánh phiên bản với `packaging.version`.

## Bước 3 — Đổi 1.0 → 1.1 trên GitHub và quan sát

1. Trên máy dev: sửa `APP_VERSION` trong `main.py` thành `1.1`, tính SHA256 cho các file cần phân phối, tạo `manifest.json` mới.
2. Tạo tag (ví dụ `v1.1`), **Draft a new release**, upload `manifest.json` và các file (ví dụ `main.py`) vào **Release assets**. Các `url` trong manifest phải trùng link download của từng asset.
3. Trên máy test: giữ bản **1.0** (clone cũ hoặc sao chép thư mục), đặt `UPDATE_SOURCE=github` và chạy `python main.py` — ứng dụng báo cập nhật và sau khi đồng ý sẽ lên **1.1**.

## Personal Access Token (repo private)

1. GitHub → **Settings** → **Developer settings** → **Personal access tokens** (Fine-grained hoặc Classic).
2. Fine-grained: chọn repo, quyền **Contents: Read-only** (và phạm vi phù hợp để đọc release/asset). Classic: tick **`repo`** cho private.
3. Tạo token, copy một lần; trên máy chạy app: `set GITHUB_TOKEN=ghp_...` (Windows) hoặc tương đương — **không commit** token.

Repo **public**: có thể gọi API `releases/latest` và tải asset công khai **không cần** token (hạn mức rate thấp hơn so với request có xác thực).

## Upload file vào Release Assets

- **Giao diện web:** Release → khu vực **Attach binaries** → kéo thả `manifest.json` và các file cần phân phối.
- **API / CI:** sau khi có release, dùng `upload_url` từ API release để `POST` từng file (xem [tài liệu GitHub: Upload a release asset](https://docs.github.com/en/rest/releases/assets#upload-a-release-asset)).

## Cấu trúc chính

| File | Mô tả |
|------|--------|
| `main.py` | UI PyQt6, kiểm tra manifest khi khởi động, `QMessageBox`, `subprocess` gọi `updater.py` |
| `updater.py` | Đợi 2 giây, tải file theo manifest, kiểm tra SHA256, ghi đè an toàn, chạy lại `main.py` |
| `local_server/manifest.json` | Manifest mẫu cho Bước 1 |
| `local_server/patch_main.py` | Payload thay thế `main.py` (phiên bản 1.1) |
| `requirements-build.txt` | Nuitka + phụ thuộc build |
| `scripts/build_nuitka.ps1` | Script đóng gói `DemoApp.exe` + `updater.exe` |
