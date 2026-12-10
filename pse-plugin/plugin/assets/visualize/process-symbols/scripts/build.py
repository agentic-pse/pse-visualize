#!/usr/bin/env python3
"""Compile a process-symbols figure to PDF on Linux, macOS, or Windows (standard library only).

Run from the project's root: python vendor/process-symbols/scripts/build.py figure.typ
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile


PINNED_VERSION = "0.15.1"
MINIMUM_VERSION = (0, 15)
FONTS = ("lmroman10-regular.otf", "latinmodern-math.otf")
DECK_FONTS = (
    "lmroman10-regular.otf",
    "lmsans10-regular.otf",
    "lmmono10-regular.otf",
    "latinmodern-math.otf",
)
# (sys.platform, machine) -> (release target, SHA-256 of its archive); keep in step with build.sh.
RELEASES = {
    ("linux", "x86_64"): ("x86_64-unknown-linux-musl",
                          "a6d077d0a95eed5a2eba715b2dae06be954f624ccbf85758a03f389ded33118c"),
    ("linux", "aarch64"): ("aarch64-unknown-linux-musl",
                           "5aa8d74a3d906e60ea12a66ac2f37f8eef1b14cbad7182a745e393a10c23dcee"),
    ("darwin", "aarch64"): ("aarch64-apple-darwin",
                            "48f62ed034aa3a7978309579ac6ca00045e2ef0da73114e8af27cfd8e74dc05a"),
    ("darwin", "x86_64"): ("x86_64-apple-darwin",
                           "7f9fdd9584866245de9a79e0add8f9236fae6f40a8a45e2c4771ccc14db4e0fa"),
    ("win32", "x86_64"): ("x86_64-pc-windows-msvc",
                          "19ce3551153c2fe7ee9fa2f95208310c8f4d3209fedb699e0333faf8913f6736"),
    ("win32", "aarch64"): ("aarch64-pc-windows-msvc",
                           "4ab28e1b71ec3184d38d580ab797f499b6770d952b6b19167be5cea5c2662e14"),
}


def pinned_path() -> Path:
    suffix = ".exe" if sys.platform == "win32" else ""
    return Path.home() / ".local/bin" / f"typst-{PINNED_VERSION}{suffix}"


def typst_version(executable: str) -> str | None:
    try:
        result = subprocess.run([executable, "--version"], capture_output=True, text=True,
                                errors="replace", timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    match = re.match(r"typst (\d+\.\d+\.\d+)", result.stdout or "")
    return match.group(1) if result.returncode == 0 and match else None


def compatible(version: str | None) -> bool:
    return version is not None and tuple(map(int, version.split(".")[:2])) >= MINIMUM_VERSION


def find_typst(pinned_only: bool = False) -> tuple[str, str] | None:
    """Return (executable, version): a compatible Typst on PATH first, then the pinned binary."""
    on_path = None if pinned_only else shutil.which("typst")
    if on_path and (version := typst_version(on_path)) and compatible(version):
        return on_path, version
    pinned = pinned_path()
    if pinned.is_file() and os.access(pinned, os.X_OK) and typst_version(str(pinned)) == PINNED_VERSION:
        return str(pinned), PINNED_VERSION
    return None


def download_pinned() -> str:
    """Download the pinned release, check its digest, and install only the Typst executable."""
    machine = platform.machine().lower()
    machine = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    if (sys.platform, machine) not in RELEASES:
        raise RuntimeError(f"no pinned Typst release for this platform; install Typst {PINNED_VERSION} yourself")
    target, digest = RELEASES[sys.platform, machine]
    windows = sys.platform == "win32"
    archive = f"typst-{target}.{'zip' if windows else 'tar.xz'}"
    url = f"https://github.com/typst/typst/releases/download/v{PINNED_VERSION}/{archive}"
    with urllib.request.urlopen(url, timeout=120) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError(f"SHA-256 mismatch for {archive}; nothing was installed")
    member = f"typst-{target}/typst{'.exe' if windows else ''}"
    if windows:
        with zipfile.ZipFile(io.BytesIO(data)) as bundle:
            binary = bundle.read(member)
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as bundle:
            binary = bundle.extractfile(member).read()
    destination = pinned_path()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as stage:
        staged = Path(stage) / destination.name
        staged.write_bytes(binary)
        staged.chmod(0o755)
        os.replace(staged, destination)
    return str(destination)


def font_directories(fonts: tuple[str, ...] = FONTS) -> list[str]:
    """Directories holding the requested Latin Modern fonts, as far as kpsewhich finds them all."""
    kpsewhich = shutil.which("kpsewhich")
    if not kpsewhich:
        return []
    found = []
    for font in fonts:
        result = subprocess.run([kpsewhich, font], capture_output=True, text=True, check=False)
        if result.returncode != 0 or not result.stdout.strip():
            return []
        found.append(str(Path(result.stdout.strip()).parent))
    return list(dict.fromkeys(found))


def install_hint() -> str:
    command = {"win32": "winget install --id Typst.Typst", "darwin": "brew install typst"}.get(
        sys.platform, "cargo install --locked typst-cli, or your package manager")
    return (f"No Typst {MINIMUM_VERSION[0]}.{MINIMUM_VERSION[1]} or newer found on PATH or at {pinned_path()}.\n"
            f"Install it ({command}),\n"
            f"or rerun with --download to fetch the digest-checked Typst {PINNED_VERSION}.")


def verify_pdf(pdf: Path) -> list[str]:
    """Check that a compiled PDF has embedded Latin Modern fonts, zero Type 3 fonts, and zero raster images."""
    errors: list[str] = []
    pdffonts = shutil.which("pdffonts")
    pdfimages = shutil.which("pdfimages")
    if not pdffonts:
        errors.append(f"{pdf}: missing required tool 'pdffonts'")
    if not pdfimages:
        errors.append(f"{pdf}: missing required tool 'pdfimages'")
    if errors:
        return errors

    font_run = subprocess.run([pdffonts, str(pdf)], capture_output=True, text=True, check=False)
    if font_run.returncode != 0:
        detail = (font_run.stderr or font_run.stdout).strip()
        return [f"{pdf}: pdffonts failed ({detail})"]
    font_rows = [line for line in font_run.stdout.splitlines()[2:] if line.strip()]
    if not font_rows:
        errors.append(f"{pdf}: pdffonts listed no fonts")
    for row in font_rows:
        parts = row.split()
        font_name = parts[0] if parts else ""
        if "Type 3" in row:
            errors.append(f"{pdf}: Type 3 font detected: {row}")
        if not re.search(r"(?:^|\+)(LMRoman|LatinModernMath)", font_name):
            errors.append(f"{pdf}: non-Latin-Modern font detected: {row}")
        if len(parts) < 6 or parts[-5] != "yes":
            errors.append(f"{pdf}: font is not embedded: {row}")

    image_run = subprocess.run([pdfimages, "-list", str(pdf)], capture_output=True, text=True, check=False)
    if image_run.returncode != 0:
        detail = (image_run.stderr or image_run.stdout).strip()
        return [*errors, f"{pdf}: pdfimages -list failed ({detail})"]
    image_rows = [line for line in image_run.stdout.splitlines()[2:] if line.strip()]
    for row in image_rows:
        errors.append(f"{pdf}: raster image or mask detected: {row}")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compile a .typ figure to a PDF beside it. Run from the project's root.",
        epilog=f"Set PSE_USE_PINNED_TYPST=1 to use Typst {PINNED_VERSION}, downloading it when absent.")
    parser.add_argument("source", type=Path, help=".typ file to compile")
    parser.add_argument("--font-path", action="append", default=[], metavar="DIR",
                        help="directory with Latin Modern Roman and Math (repeatable; added to kpsewhich results)")
    parser.add_argument("--download", action="store_true",
                        help=f"download Typst {PINNED_VERSION} if no usable Typst is found")
    parser.add_argument("--check", action="store_true",
                        help="verify embedded Latin Modern fonts, zero Type 3 fonts, and zero raster images with Poppler")
    args = parser.parse_args(argv)
    if args.source.suffix != ".typ" or not args.source.is_file():
        parser.error(f"not a .typ file: {args.source}")

    fonts = [*args.font_path, *font_directories()]
    if not fonts:
        print("Latin Modern Roman and Math are required. Install TeX Live, TinyTeX, or MiKTeX so kpsewhich "
              "finds them, or pass --font-path with their directory.", file=sys.stderr)
        return 1
    pinned_only = os.environ.get("PSE_USE_PINNED_TYPST") == "1"
    found = find_typst(pinned_only)
    if found:
        typst = found[0]
    elif args.download or pinned_only:
        try:
            typst = download_pinned()
        except (OSError, RuntimeError, tarfile.TarError, zipfile.BadZipFile, KeyError) as exc:
            print(f"Typst download failed: {exc}", file=sys.stderr)
            return 1
    else:
        print(install_hint(), file=sys.stderr)
        return 1

    pdf = args.source.with_suffix(".pdf")
    command = [typst, "compile", "--root", os.getcwd(), "--format", "pdf",
               "--ignore-system-fonts", "--ignore-embedded-fonts"]
    for directory in fonts:
        command += ["--font-path", directory]
    command += ["--", str(args.source), str(pdf)]
    returncode = subprocess.run(command, check=False).returncode
    if returncode != 0:
        return returncode
    if args.check:
        errors = verify_pdf(pdf)
        if errors:
            for message in errors:
                print(message, file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
