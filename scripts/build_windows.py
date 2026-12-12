"""Build Windows Portable (.exe) and Green (.zip) releases via PyInstaller."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from generate_icon import generate_icons

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
DIST_DIR = ROOT / "dist"
BUILD_DIR = ROOT / "build"
OUT_DIR = ROOT / "release-artifacts"

EXCLUDES = [
    "PySide6.QtWebEngine",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebChannel",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtCharts",
    "PySide6.QtPdf",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "tkinter",
    "unittest",
    "pytest",
]


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, cwd=ROOT, check=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build() -> None:
    for d in (DIST_DIR, BUILD_DIR, OUT_DIR):
        if d.exists():
            shutil.rmtree(d)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    ico_path, _ = generate_icons(ASSETS_DIR)
    sep = ";" if sys.platform.startswith("win") else ":"

    common_args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        f"--paths={ROOT}",
        f"--icon={ico_path}",
        f"--add-data={ROOT / 'docs'}{sep}docs",
        f"--add-data={ASSETS_DIR}{sep}assets",
    ]
    for mod in EXCLUDES:
        common_args.extend(["--exclude-module", mod])

    # 1. Portable Single-File .exe
    portable_name = "YingXia-Windows-x64-Portable"
    run([*common_args, "--onefile", "--name", portable_name, str(ROOT / "scripts" / "launcher.py")])
    portable_exe = DIST_DIR / f"{portable_name}.exe"
    assert portable_exe.is_file(), f"Missing built exe: {portable_exe}"

    # Smoke-test built Portable .exe
    print("Running Portable .exe --self-test ...")
    run([str(portable_exe), "--self-test"])

    final_exe = OUT_DIR / f"{portable_name}.exe"
    shutil.copy2(portable_exe, final_exe)

    # 2. Green Folder Build (.zip, zero %TEMP% extraction)
    green_name = "YingXia-Windows-x64-Green"
    run([*common_args, "--onedir", "--name", green_name, str(ROOT / "scripts" / "launcher.py")])
    green_dir = DIST_DIR / green_name
    assert green_dir.is_dir(), f"Missing green folder: {green_dir}"

    # Smoke-test Green .exe
    run([str(green_dir / f"{green_name}.exe"), "--self-test"])

    final_zip = OUT_DIR / f"{green_name}.zip"
    with zipfile.ZipFile(final_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for file_path in sorted(green_dir.rglob("*")):
            if file_path.is_file():
                zf.write(file_path, arcname=str(Path(green_name) / file_path.relative_to(green_dir)))

    # 3. SHA256SUMS.txt
    sums_lines = [
        f"{sha256_file(final_exe)}  {final_exe.name}",
        f"{sha256_file(final_zip)}  {final_zip.name}",
    ]
    (OUT_DIR / "SHA256SUMS.txt").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")
    print("Build artifacts ready:")
    for line in sums_lines:
        print(" ", line)


if __name__ == "__main__":
    build()
