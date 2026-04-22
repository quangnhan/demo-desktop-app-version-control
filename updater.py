"""
Script cập nhật chạy độc lập: đợi ứng dụng chính đóng, tải file theo manifest, kiểm tra SHA256, ghi đè an toàn, rồi mở lại main.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests

# Thời gian chờ (giây) để tiến trình chính nhả khóa file trên Windows
WAIT_SECONDS = 2


def sha256_file(path: Path) -> str:
    """Tính SHA256 hex của file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_to_temp(url: str, session: requests.Session) -> Path:
    """Tải URL vào file tạm, trả về đường dẫn file tạm."""
    fd, tmp = tempfile.mkstemp(prefix="upd_", suffix=".part")
    os.close(fd)
    tmp_path = Path(tmp)
    try:
        with session.get(url, stream=True, timeout=120) as r:
            r.raise_for_status()
            with tmp_path.open("wb") as out:
                for chunk in r.iter_content(chunk_size=1024 * 64):
                    if chunk:
                        out.write(chunk)
        return tmp_path
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def apply_manifest(app_dir: Path, manifest_path: Path, _main_script: Path) -> None:
    """Đọc manifest, tải từng file, verify SHA256, ghi đè vào app_dir."""
    raw = manifest_path.read_text(encoding="utf-8")
    data = json.loads(raw)
    files = data.get("files")
    if not isinstance(files, list):
        raise ValueError("manifest thiếu hoặc sai kiểu trường 'files'")

    session = requests.Session()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        session.headers["Authorization"] = f"Bearer {token}"

    for entry in files:
        rel = entry.get("path")
        expect_hash = (entry.get("sha256") or "").lower().strip()
        url = entry.get("url")
        if not rel or not expect_hash or not url:
            raise ValueError("Mỗi phần tử files cần path, sha256, url")

        dest = (app_dir / rel).resolve()
        try:
            dest.relative_to(app_dir.resolve())
        except ValueError as e:
            raise ValueError(f"Đường dẫn không an toàn: {rel}") from e

        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp_download = download_to_temp(url, session)
        try:
            got = sha256_file(tmp_download).lower()
            if got != expect_hash:
                raise RuntimeError(
                    f"SHA256 không khớp cho {rel}: mong đợi {expect_hash}, nhận {got}"
                )
            tmp_final = dest.with_suffix(dest.suffix + ".new")
            tmp_final.write_bytes(tmp_download.read_bytes())
            os.replace(tmp_final, dest)
        finally:
            tmp_download.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Cập nhật ứng dụng theo manifest JSON.")
    parser.add_argument("--app-dir", required=True, help="Thư mục gốc ứng dụng (ghi đè file tại đây)")
    parser.add_argument("--main-script", required=True, help="Đường dẫn main.py (hoặc entry) để chạy lại")
    parser.add_argument("--manifest", required=True, help="File manifest.json đã tải sẵn")
    args = parser.parse_args()

    app_dir = Path(args.app_dir).resolve()
    main_script = Path(args.main_script).resolve()
    manifest_path = Path(args.manifest).resolve()

    print("Updater: đợi tiến trình chính đóng hoàn toàn...", flush=True)
    time.sleep(WAIT_SECONDS)

    try:
        apply_manifest(app_dir, manifest_path, main_script)
    except Exception as e:
        print(f"Lỗi cập nhật: {e}", file=sys.stderr, flush=True)
        return 1

    print("Cập nhật xong, khởi động lại ứng dụng...", flush=True)
    # Ở bản Nuitka/PyInstaller, sys.executable là updater.exe — phải chạy đúng file main (.exe hoặc .py)
    if main_script.suffix.lower() == ".py":
        subprocess.Popen([sys.executable, str(main_script)], cwd=str(app_dir))
    else:
        subprocess.Popen([str(main_script)], cwd=str(app_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
