# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A PyQt6 desktop application demonstrating a secure, manifest-based auto-update system. The app supports two update sources: a local HTTP server (for development/testing) and GitHub Releases (for production).

## Development Setup

```bash
python -m venv .myenv
.myenv\Scripts\activate          # Windows
pip install -r requirements.txt
```

## Running the App

```bash
python main.py
```

App always fetches from GitHub Releases of `quangnhan/demo-desktop-app-version-control`. Set `GITHUB_TOKEN` env var only if the repo is private.

## Building Executables (Windows)

Requires Nuitka installed. Run from a PowerShell terminal:
```powershell
.\scripts\build_nuitka.ps1
```

Output: `build/main.dist/DemoApp.exe` and `build/main.dist/updater.exe`.

## Architecture

Two Python files handle the entire application:

**[main.py](main.py)** — PyQt6 GUI + update orchestrator
- Hardcoded `APP_VERSION` constant (bump this for each release)
- On startup, fetches manifest from either local file or GitHub Releases API
- Compares remote version against `APP_VERSION` using `packaging.version.Version`
- On user confirmation, writes manifest to a temp file, spawns `updater.py`/`updater.exe` as a subprocess, then exits immediately

**[updater.py](updater.py)** — standalone update executor (no UI)
- Receives paths as CLI arguments from main.py
- Sleeps 2 seconds (`WAIT_SECONDS`) to wait for main process to release file locks (Windows-specific concern)
- Downloads each file in the manifest to a `.part` temp file
- Verifies SHA256 checksum before committing
- Atomically replaces files using `os.replace()` (`.new` intermediate)
- Restarts `main.py`/`DemoApp.exe` after all files are applied

## Key Design Patterns

**Frozen/compiled detection** — `is_frozen_bundle()` checks `sys.frozen` (PyInstaller) or `__compiled__` (Nuitka) so the same code works as `.py` in dev and `.exe` when compiled.

**Updater entry point resolution** — looks for `updater.exe` (Windows compiled), `updater.bin`/`updater` (Linux compiled), then falls back to `updater.py`.

**Manifest format** (`local_server/manifest.json`):
```json
{
  "version": "1.1",
  "files": [
    {
      "path": "main.py",
      "sha256": "<hex>",
      "url": "http://127.0.0.1:8000/patch_main.py"
    }
  ]
}
```

## Configuration

`GITHUB_OWNER` và `GITHUB_REPO` được hardcode trong `main.py`. Repo public nên không cần token.

## To Release a New Version

1. Bump `APP_VERSION` in [main.py](main.py)
2. Update `local_server/manifest.json` with the new version, SHA256 hashes, and URLs
3. Place patched files in `local_server/` (or upload to GitHub Releases)
4. Build new executables with `build_nuitka.ps1`
