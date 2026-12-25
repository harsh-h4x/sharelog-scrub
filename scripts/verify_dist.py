"""Verify this project's freshly built local artifacts without a registry."""
from __future__ import annotations

import argparse
import base64
import csv
from email.parser import BytesParser
from email.policy import default
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import tempfile
import tomllib
import venv
import zipfile


def safe_name(name: str) -> None:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError("unexpected archive path")


def verify_metadata(data: bytes, version: str) -> None:
    # Package metadata can use either CRLF or LF according to the platform.
    metadata = BytesParser(policy=default).parsebytes(data)
    if (metadata.get_all("Name") != ["sharelog-scrub"]
            or metadata.get_all("Version") != [version]):
        raise ValueError("package metadata mismatch")


def verify_wheel(path: Path, version: str) -> None:
    prefix = f"sharelog_scrub-{version}.dist-info/"
    record = prefix + "RECORD"
    with zipfile.ZipFile(path) as wheel:
        names = wheel.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate wheel member")
        for name in names:
            safe_name(name)
        required = {
            "sharelog_scrub/__init__.py", "sharelog_scrub/core.py",
            "sharelog_scrub/jsonl.py", "sharelog_scrub/cli.py",
            prefix + "METADATA", prefix + "WHEEL", prefix + "entry_points.txt", record,
        }
        if not required <= set(names):
            raise ValueError("wheel is missing expected files")
        verify_metadata(wheel.read(prefix + "METADATA"), version)
        rows = list(csv.reader(io.StringIO(wheel.read(record).decode("utf-8"))))
        if {row[0] for row in rows} != set(names) or len(rows) != len(names):
            raise ValueError("wheel RECORD coverage mismatch")
        for name, digest, size in rows:
            if name == record:
                if digest or size:
                    raise ValueError("unexpected RECORD self-hash")
                continue
            data = wheel.read(name)
            expected = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            if digest != "sha256=" + expected or size != str(len(data)):
                raise ValueError("wheel member checksum mismatch")


def verify_sdist(path: Path, version: str) -> None:
    prefix = f"sharelog_scrub-{version}/"
    with tarfile.open(path, "r:gz") as package:
        members = package.getmembers()
        names = {m.name for m in members}
        if len(names) != len(members):
            raise ValueError("duplicate sdist member")
        for member in members:
            safe_name(member.name)
            if not (member.isfile() or member.isdir()):
                raise ValueError("unexpected sdist member type")
        required = {
            "pyproject.toml", "README.md", "LICENSE", "SECURITY.md",
            "docs/JSONL.md", "src/sharelog_scrub/jsonl.py",
            "tests/test_jsonl.py", "examples/support.jsonl",
            "assets/demo-terminal.png", "assets/demo-transcript.txt",
        }
        if not {prefix + name for name in required} <= names:
            raise ValueError("sdist is missing expected files")
        pkg_info = package.extractfile(prefix + "PKG-INFO")
        if pkg_info is None:
            raise ValueError("missing sdist metadata")
        verify_metadata(pkg_info.read(), version)


def smoke_install(wheel: Path, version: str, source: Path) -> None:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        venv.EnvBuilder(with_pip=True).create(root / "venv")
        python = root / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        subprocess.run([str(python), "-m", "pip", "install", "--no-index", "--no-deps", str(wheel)],
                       cwd=root, check=True)
        actual = subprocess.check_output([str(python), "-m", "sharelog_scrub", "--version"],
                                         cwd=root, text=True).strip()
        if actual != version:
            raise ValueError("wheel CLI version mismatch")
        before = source.read_bytes()
        preview = subprocess.check_output([
            str(python), "-m", "sharelog_scrub", str(source), "--preview",
            "--format", "jsonl",
        ], cwd=root, text=True)
        if json.loads(preview)["total"] != 4 or before != source.read_bytes():
            raise ValueError("wheel preview verification failed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--smoke-install", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    with (root / "pyproject.toml").open("rb") as file:
        version = tomllib.load(file)["project"]["version"]
    dist = args.directory.resolve()
    wheel = dist / f"sharelog_scrub-{version}-py3-none-any.whl"
    sdist = dist / f"sharelog_scrub-{version}.tar.gz"
    verify_wheel(wheel, version)
    verify_sdist(sdist, version)
    for item in (wheel, sdist):
        print(f"{hashlib.sha256(item.read_bytes()).hexdigest()}  {item.name}")
    if args.smoke_install:
        smoke_install(wheel, version, root / "examples/support.jsonl")
        print("Clean installed-wheel synthetic preview: passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
