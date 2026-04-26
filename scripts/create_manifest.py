"""
Tạo manifest.json để upload lên GitHub Release.

Usage:
    python scripts/create_manifest.py <version>

Ví dụ:
    python scripts/create_manifest.py 1.1

Cách hoạt động:
    - So sánh SHA256 của DemoApp.exe và updater.exe trong build\main.dist\ với manifest_latest.json
    - Chỉ đưa vào manifest những file thực sự thay đổi
    - Lưu lại manifest_latest.json để làm cơ sở so sánh cho lần release tiếp theo

Output:
    manifest.json         → upload lên GitHub Release cùng với file exe thay đổi
    manifest_latest.json  → lưu lại để dùng cho lần sau (commit file này vào git)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

GITHUB_OWNER  = "quangnhan"
GITHUB_REPO   = "demo-desktop-app-version-control"
BUILD_DIR     = Path("build/main.dist")
PREV_MANIFEST = Path("manifest_latest.json")
OUT_MANIFEST  = Path("manifest.json")

# Các file exe được track và patch qua updater
TRACKED_FILES = ["DemoApp.exe", "updater.exe"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def asset_url(version: str, filename: str) -> str:
    return f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases/download/v{version}/{filename}"


def read_app_version() -> str:
    main_py = Path(__file__).resolve().parent.parent / "main.py"
    for line in main_py.read_text(encoding="utf-8").splitlines():
        if line.startswith("APP_VERSION"):
            return line.split("=")[1].strip().strip('"').strip("'")
    raise RuntimeError("Không tìm thấy APP_VERSION trong main.py")


def main() -> None:
    parser = argparse.ArgumentParser(description="Tạo manifest.json cho GitHub Release")
    parser.add_argument("version", nargs="?", help="Version mới (mặc định: đọc từ APP_VERSION trong main.py)")
    args = parser.parse_args()

    version = args.version or read_app_version()
    print(f"Version: {version}")

    # Gán lại để dùng ở dưới
    args.version = version

    if not BUILD_DIR.exists():
        print(f"Lỗi: không tìm thấy {BUILD_DIR}. Hãy chạy build_nuitka.ps1 trước.", file=sys.stderr)
        sys.exit(1)

    # Load hash của bản release trước để so sánh
    prev_hashes: dict[str, str] = {}
    if PREV_MANIFEST.exists():
        prev = json.loads(PREV_MANIFEST.read_text(encoding="utf-8"))
        prev_hashes = {f["path"]: f["sha256"] for f in prev.get("files", [])}
        print(f"So sánh với version trước: {prev.get('version')}")
    else:
        print("Không tìm thấy manifest_latest.json → coi như release đầu tiên, đưa tất cả vào manifest.")

    changed_files = []
    all_files     = []

    for name in TRACKED_FILES:
        path = BUILD_DIR / name
        if not path.exists():
            print(f"  Bỏ qua (không tìm thấy): {name}")
            continue

        new_hash = sha256(path)
        all_files.append({"path": name, "sha256": new_hash})

        if prev_hashes.get(name) == new_hash:
            print(f"  Không đổi: {name}")
        else:
            changed_files.append({
                "path":   name,
                "sha256": new_hash,
                "url":    asset_url(args.version, name),
            })
            print(f"  Thay đổi: {name}  ({new_hash[:16]}...)")

    if not changed_files:
        print("\nKhông có file nào thay đổi. manifest.json không được tạo.")
        sys.exit(0)

    # Ghi manifest patch (chỉ file thay đổi) → upload lên GitHub Release
    manifest = {"version": version, "files": changed_files}
    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nĐã tạo {OUT_MANIFEST} → {len(changed_files)} file thay đổi")

    # Ghi manifest_latest (toàn bộ hash) → làm cơ sở so sánh cho lần sau
    latest = {"version": version, "files": all_files}
    PREV_MANIFEST.write_text(json.dumps(latest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Đã cập nhật {PREV_MANIFEST}")

    print(f"\nCác file cần upload lên GitHub Release v{version}:")
    print(f"  manifest.json")
    for f in changed_files:
        print(f"  {f['path']}")


if __name__ == "__main__":
    main()
