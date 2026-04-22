"""
Ứng dụng PyQt6 mẫu: hiển thị phiên bản và kiểm tra cập nhật qua manifest (local hoặc GitHub Releases).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import requests
from packaging.version import Version
from PyQt6.QtWidgets import QApplication, QLabel, QMessageBox, QWidget, QVBoxLayout

# --- Cấu hình phiên bản cục bộ (đổi khi phát hành, ví dụ Bước 3: 1.1) ---
APP_VERSION = "1.0"

# Nguồn kiểm tra: "local" (manifest trong repo + HTTP tải file) hoặc "github"
UPDATE_SOURCE = os.environ.get("UPDATE_SOURCE", "local").strip().lower()

# GitHub: đặt qua biến môi trường (không hardcode token trong mã nguồn)
GITHUB_OWNER = os.environ.get("GITHUB_OWNER", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "").strip()
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

# Base URL khi muốn lấy manifest qua HTTP thay vì đọc file (tùy chọn)
LOCAL_MANIFEST_URL = os.environ.get("LOCAL_MANIFEST_URL", "").strip()


def is_frozen_bundle() -> bool:
    """True khi chạy từ bản đóng gói (PyInstaller: frozen, Nuitka: __compiled__)."""
    if getattr(sys, "frozen", False):
        return True
    return "__compiled__" in globals()


def app_bundle_dir() -> Path:
    """Thư mục gốc phân phối: cạnh .exe (Nuitka/đóng gói) hoặc cạnh main.py (chạy nguồn)."""
    if is_frozen_bundle():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def local_manifest_path() -> Path:
    """Đường dẫn manifest cục bộ (cạnh app, thư mục local_server)."""
    return app_bundle_dir() / "local_server" / "manifest.json"


def resolve_updater_path(app_dir: Path) -> Path:
    """Dev: updater.py; bản đóng gói: updater.exe (Windows) hoặc updater trên Linux."""
    if not is_frozen_bundle():
        return app_dir / "updater.py"
    for name in ("updater.exe", "updater.bin", "updater"):
        p = app_dir / name
        if p.is_file():
            return p
    return app_dir / "updater.py"


def github_api_headers() -> dict[str, str]:
    """Header cho GitHub REST API."""
    h = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return h


def github_asset_headers() -> dict[str, str]:
    """Header khi GET trực tiếp browser_download_url (không dùng Accept API JSON)."""
    if GITHUB_TOKEN:
        return {"Authorization": f"Bearer {GITHUB_TOKEN}"}
    return {}


def fetch_manifest_from_github() -> dict:
    """
    Gọi GET /repos/{owner}/{repo}/releases/latest, tìm asset manifest.json, tải nội dung JSON.
    """
    if not GITHUB_OWNER or not GITHUB_REPO:
        raise RuntimeError("Thiếu GITHUB_OWNER hoặc GITHUB_REPO trong biến môi trường.")

    api = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
    r = requests.get(api, headers=github_api_headers(), timeout=30)
    r.raise_for_status()
    release = r.json()

    assets = release.get("assets") or []
    manifest_asset = next((a for a in assets if a.get("name") == "manifest.json"), None)
    if not manifest_asset:
        raise RuntimeError("Release không có asset tên manifest.json.")

    url = manifest_asset.get("browser_download_url")
    if not url:
        raise RuntimeError("Thiếu browser_download_url cho manifest.json.")

    # Tải nội dung manifest (repo private: cần GITHUB_TOKEN)
    mr = requests.get(url, headers=github_asset_headers(), timeout=30)
    mr.raise_for_status()
    return json.loads(mr.text)


def load_manifest_local() -> dict:
    """
    Bước 1: đọc manifest từ file local_server/manifest.json hoặc từ LOCAL_MANIFEST_URL.
    """
    if LOCAL_MANIFEST_URL:
        r = requests.get(LOCAL_MANIFEST_URL, timeout=15)
        r.raise_for_status()
        return json.loads(r.text)

    lm = local_manifest_path()
    if not lm.is_file():
        raise FileNotFoundError(
            f"Không thấy {lm}. "
            "Chạy `python -m http.server 8000` trong thư mục local_server và đặt URL file trong manifest, "
            "hoặc tạo file manifest.json tại đường dẫn trên."
        )
    return json.loads(lm.read_text(encoding="utf-8"))


def load_remote_manifest() -> dict:
    """Chọn nguồn manifest theo UPDATE_SOURCE."""
    if UPDATE_SOURCE == "github":
        return fetch_manifest_from_github()
    return load_manifest_local()


def write_manifest_temp(manifest: dict) -> Path:
    """Ghi manifest ra file tạm để updater.py đọc (tránh gọi lại API)."""
    fd, name = tempfile.mkstemp(prefix="manifest_", suffix=".json", text=True)
    os.close(fd)
    p = Path(name)
    p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def maybe_offer_update(app: QApplication, manifest: dict) -> None:
    """
    So sánh version trong manifest với APP_VERSION; nếu mới hơn thì hỏi và chạy updater.
    """
    remote_ver = manifest.get("version")
    if not remote_ver:
        return

    try:
        if Version(str(remote_ver)) <= Version(APP_VERSION):
            return
    except Exception:
        return

    reply = QMessageBox.question(
        None,
        "Có bản cập nhật",
        f"Phiên bản mới: {remote_ver} (hiện tại: {APP_VERSION}).\nBạn có muốn cập nhật không?",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.Yes,
    )
    if reply != QMessageBox.StandardButton.Yes:
        return

    app_dir = app_bundle_dir()
    main_entry = Path(sys.executable).resolve() if is_frozen_bundle() else Path(__file__).resolve()
    manifest_file = write_manifest_temp(manifest)

    updater_entry = resolve_updater_path(app_dir)
    env = os.environ.copy()
    if GITHUB_TOKEN:
        env["GITHUB_TOKEN"] = GITHUB_TOKEN

    # updater.py: python -m / python updater.py; bản Nuitka: chạy trực tiếp updater.exe
    if updater_entry.suffix.lower() == ".py":
        cmd = [
            sys.executable,
            str(updater_entry),
            "--app-dir",
            str(app_dir),
            "--main-script",
            str(main_entry),
            "--manifest",
            str(manifest_file),
        ]
    else:
        cmd = [
            str(updater_entry),
            "--app-dir",
            str(app_dir),
            "--main-script",
            str(main_entry),
            "--manifest",
            str(manifest_file),
        ]

    # Khởi chạy updater rồi thoát app để updater ghi đè file đang dùng
    subprocess.Popen(cmd, cwd=str(app_dir), env=env)
    sys.exit(0)


def main() -> None:
    app = QApplication(sys.argv)

    window = QWidget()
    window.setWindowTitle("Demo Auto-update")
    layout = QVBoxLayout(window)
    label = QLabel(f"Phiên bản {APP_VERSION}")
    layout.addWidget(label)
    window.resize(320, 120)
    window.show()

    # Kiểm tra cập nhật sau khi UI hiện (tránh treo trước khi có cửa sổ)
    try:
        manifest = load_remote_manifest()
        maybe_offer_update(app, manifest)
    except Exception as e:
        QMessageBox.warning(
            window,
            "Kiểm tra cập nhật",
            f"Không kiểm tra được cập nhật:\n{e}\n\n"
            "Local: chạy HTTP server trong local_server và kiểm tra manifest/URL.\n"
            "GitHub: đặt GITHUB_OWNER, GITHUB_REPO (và GITHUB_TOKEN nếu private).",
        )

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
