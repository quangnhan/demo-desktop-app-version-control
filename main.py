"""
Ứng dụng PyQt6 mẫu: hiển thị phiên bản và kiểm tra cập nhật qua GitHub Releases.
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

APP_VERSION = "1.2.0"
GITHUB_OWNER = "quangnhan"
GITHUB_REPO = "demo-desktop-app-version-control"


def _is_compiled() -> bool:
    return getattr(sys, "__compiled__", False)


def _app_dir() -> Path:
    return (
        Path(sys.argv[0]).resolve().parent
        if _is_compiled()
        else Path(__file__).resolve().parent
    )


def _main_script() -> Path:
    return Path(sys.argv[0]).resolve() if _is_compiled() else Path(__file__).resolve()


def fetch_manifest() -> dict:
    api = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
    r = requests.get(api, headers={"Accept": "application/vnd.github+json"}, timeout=30)
    r.raise_for_status()

    assets = r.json().get("assets") or []
    asset = next((a for a in assets if a["name"] == "manifest.json"), None)
    if not asset:
        raise RuntimeError("Release không có asset tên manifest.json.")

    mr = requests.get(asset["browser_download_url"], timeout=30)
    mr.raise_for_status()
    return json.loads(mr.text)


def write_manifest_temp(manifest: dict) -> Path:
    fd, name = tempfile.mkstemp(prefix="manifest_", suffix=".json", text=True)
    os.close(fd)
    p = Path(name)
    p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def maybe_offer_update(app: QApplication, manifest: dict) -> None:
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

    app_dir = _app_dir()
    main_script = _main_script()
    manifest_file = write_manifest_temp(manifest)

    # Dùng updater.exe nếu có (Nuitka build), fallback sang updater.py (dev)
    updater_exe = app_dir / "updater.exe"
    if updater_exe.exists():
        cmd = [str(updater_exe)]
    else:
        cmd = [sys.executable, str(app_dir / "updater.py")]

    subprocess.Popen(
        cmd
        + [
            "--app-dir",
            str(app_dir),
            "--main-script",
            str(main_script),
            "--manifest",
            str(manifest_file),
        ],
        cwd=str(app_dir),
    )
    sys.exit(0)


def main() -> None:
    app = QApplication(sys.argv)

    window = QWidget()
    window.setWindowTitle("Demo Auto-update")
    layout = QVBoxLayout(window)
    layout.addWidget(QLabel(f"Phiên bản {APP_VERSION}"))
    window.resize(320, 120)
    window.show()

    try:
        manifest = fetch_manifest()
        maybe_offer_update(app, manifest)
    except Exception as e:
        QMessageBox.warning(
            window, "Kiểm tra cập nhật", f"Không kiểm tra được cập nhật:\n{e}"
        )

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
