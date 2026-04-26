# demo-desktop-app-version-control

Demo ứng dụng **PyQt6** với cơ chế **auto-update** dựa trên manifest (SHA256 + URL), hỗ trợ cả server local lẫn GitHub Releases.

## Cài đặt

```bash
python -m venv .myenv
.myenv\Scripts\activate
pip install -r requirements.txt
```

## Chạy app

```bash
python main.py
```

App kết nối GitHub Releases của repo này, so sánh version remote với `APP_VERSION` trong code. Nếu có bản mới hơn sẽ hỏi cập nhật.


## Tạo một bản cập nhật mới

1. Sửa `APP_VERSION` trong `main.py` lên version mới (ví dụ `1.1`).
2. Tính SHA256 cho từng file cần phân phối.
3. Tạo `manifest.json` theo cấu trúc:
   ```json
   {
     "version": "1.1",
     "files": [
       {
         "path": "main.py",
         "sha256": "<hash>",
         "url": "https://github.com/OWNER/REPO/releases/download/v1.1/main.py"
       }
     ]
   }
   ```
4. Tạo Release trên GitHub (tag `v1.1`), upload `manifest.json` và các file vào **Release assets**.

## Đóng gói exe (Windows)

Yêu cầu: cài [Nuitka](https://nuitka.net/) (`pip install nuitka`).

```powershell
.\scripts\build_nuitka.ps1
```

Kết quả: `build\main.dist\DemoApp.exe` + `build\main.dist\updater.exe`.

> Khi đóng gói, `path` trong manifest phải trỏ tới tên file thật trong thư mục phân phối (ví dụ `DemoApp.exe`), không phải `main.py`.

## Cấu trúc chính

| File | Mô tả |
|------|--------|
| `main.py` | UI PyQt6, so sánh version với manifest, gọi `updater` |
| `updater.py` | Tải file, kiểm tra SHA256, ghi đè an toàn, restart app |
| `scripts/build_nuitka.ps1` | Script đóng gói exe |
