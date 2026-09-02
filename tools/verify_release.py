#!/usr/bin/env python3
"""Verify a ya-rk-structure-codex release ZIP, checksum, and manifest."""

from __future__ import annotations

import hashlib
import json
import re
import stat
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any


PROJECT_NAME = "ya-rk-structure-codex"
SCHEMA_VERSION = "release-manifest/1.0"
TAG_RE = re.compile(r"^v\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
MAX_ENTRIES = 1000
MAX_UNCOMPRESSED_BYTES = 25 * 1024 * 1024
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_PATH_LENGTH = 240
FORBIDDEN_PARTS = {
    ".git",
    "__pycache__",
    "browser-profile",
    "cookies",
    "exports",
    "private",
    "production-data",
    "reports",
    "screenshots",
}
FORBIDDEN_NAMES = {
    ".env",
    "credentials.json",
    "storage_state.json",
    "storage-state.json",
}
FORBIDDEN_SUFFIXES = {
    ".db",
    ".har",
    ".key",
    ".pem",
    ".p12",
    ".pfx",
    ".sqlite",
    ".sqlite3",
}
REQUIRED_FILES = {
    "README.md",
    "LICENSE",
    "SECURITY.md",
    "CHANGELOG.md",
    "skills.sh.json",
    "skills/ya-rk-structure-codex/SKILL.md",
    "skills/ya-rk-structure-codex/agents/openai.yaml",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def adjacent_paths(archive: Path) -> tuple[Path, Path]:
    return (
        archive.with_suffix(archive.suffix + ".sha256"),
        archive.with_suffix(".manifest.json"),
    )


def read_checksums(path: Path, errors: list[str]) -> dict[str, str]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        errors.append(f"cannot read checksum file: {exc}")
        return {}
    checksums: dict[str, str] = {}
    for line in lines:
        match = re.fullmatch(r"([0-9a-f]{64})  ([^/\\]+)", line)
        if not match:
            errors.append(f"invalid checksum line: {line!r}")
            continue
        digest, name = match.groups()
        if name in checksums:
            errors.append(f"duplicate checksum name: {name}")
        checksums[name] = digest
    return checksums


def load_manifest(path: Path, errors: list[str]) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"cannot read manifest: {exc}")
        return {}
    if not isinstance(value, dict):
        errors.append("manifest root must be an object")
        return {}
    return value


def safe_relative_path(name: str, prefix: str) -> str | None:
    if "\\" in name or not name.startswith(prefix):
        return None
    relative = name[len(prefix) :]
    path = PurePosixPath(relative)
    if not relative or path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        return None
    return relative


def inspect_zip(archive: Path, prefix: str, errors: list[str]) -> tuple[str, int, list[dict[str, Any]]]:
    files: list[dict[str, Any]] = []
    seen: set[str] = set()
    total_size = 0
    try:
        with zipfile.ZipFile(archive) as bundle:
            comment = bundle.comment.decode("ascii")
            infos = bundle.infolist()
            if len(infos) > MAX_ENTRIES:
                errors.append(f"archive has too many entries: {len(infos)}")
            for info in sorted(infos, key=lambda item: item.filename):
                if info.filename in seen:
                    errors.append(f"duplicate archive entry: {info.filename}")
                    continue
                seen.add(info.filename)
                if len(info.filename) > MAX_PATH_LENGTH:
                    errors.append(f"archive path is too long: {info.filename}")
                unix_mode = (info.external_attr >> 16) & 0xFFFF
                if stat.S_IFMT(unix_mode) == stat.S_IFLNK:
                    errors.append(f"symlink entry is forbidden: {info.filename}")
                if info.flag_bits & 0x1:
                    errors.append(f"encrypted entry is forbidden: {info.filename}")
                if info.is_dir():
                    if info.filename != prefix:
                        candidate = info.filename.rstrip("/")
                        if safe_relative_path(candidate, prefix) is None:
                            errors.append(f"unsafe or out-of-prefix directory: {info.filename}")
                    continue
                relative = safe_relative_path(info.filename, prefix)
                if relative is None:
                    errors.append(f"unsafe or out-of-prefix path: {info.filename}")
                    continue
                relative_path = PurePosixPath(relative)
                lower_parts = {part.lower() for part in relative_path.parts}
                if lower_parts & FORBIDDEN_PARTS:
                    errors.append(f"forbidden path in archive: {relative}")
                if relative_path.name.lower() in FORBIDDEN_NAMES:
                    errors.append(f"forbidden filename in archive: {relative}")
                if relative_path.suffix.lower() in FORBIDDEN_SUFFIXES:
                    errors.append(f"forbidden file type in archive: {relative}")
                if info.file_size > MAX_FILE_BYTES:
                    errors.append(f"archive file is too large: {relative}")
                total_size += info.file_size
                content = bundle.read(info)
                files.append(
                    {
                        "path": relative,
                        "size_bytes": len(content),
                        "sha256": hashlib.sha256(content).hexdigest(),
                    }
                )
            if total_size > MAX_UNCOMPRESSED_BYTES:
                errors.append(f"archive expands beyond {MAX_UNCOMPRESSED_BYTES} bytes")
    except (OSError, UnicodeDecodeError, zipfile.BadZipFile) as exc:
        errors.append(f"cannot inspect ZIP: {exc}")
        return "", 0, []
    return comment, len(infos), files


def verify_release_bundle(archive: Path) -> list[str]:
    errors: list[str] = []
    checksum, manifest_path = adjacent_paths(archive)
    if not archive.is_file():
        return [f"archive does not exist: {archive}"]
    checksums = read_checksums(checksum, errors)
    manifest = load_manifest(manifest_path, errors)

    expected_checksum_names = {archive.name, manifest_path.name}
    if set(checksums) != expected_checksum_names:
        errors.append(
            f"checksum file must list exactly: {sorted(expected_checksum_names)}"
        )
    for path in (archive, manifest_path):
        expected = checksums.get(path.name)
        if expected and path.is_file() and sha256_file(path) != expected:
            errors.append(f"checksum mismatch: {path.name}")

    if not manifest:
        return errors
    if manifest.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"manifest schema must be {SCHEMA_VERSION}")
    if manifest.get("project") != PROJECT_NAME:
        errors.append(f"manifest project must be {PROJECT_NAME}")
    tag = manifest.get("tag")
    commit = manifest.get("commit")
    if not isinstance(tag, str) or not TAG_RE.fullmatch(tag):
        errors.append("manifest tag is invalid")
        tag = "invalid"
    if not isinstance(commit, str) or not COMMIT_RE.fullmatch(commit):
        errors.append("manifest commit must be a lowercase 40-character Git SHA")
        commit = ""
    expected_archive_name = f"{PROJECT_NAME}-{tag}.zip"
    expected_prefix = f"{PROJECT_NAME}-{tag}/"
    if archive.name != expected_archive_name or manifest.get("archive") != archive.name:
        errors.append("archive filename does not match manifest project/tag")
    if manifest.get("archive_prefix") != expected_prefix:
        errors.append("manifest archive_prefix does not match project/tag")
    archive_digest = sha256_file(archive)
    if manifest.get("archive_sha256") != archive_digest:
        errors.append("manifest archive_sha256 does not match ZIP")
    if manifest.get("archive_size_bytes") != archive.stat().st_size:
        errors.append("manifest archive_size_bytes does not match ZIP")
    if manifest.get("skill_path") != f"skills/{PROJECT_NAME}":
        errors.append("manifest skill_path is invalid")

    embedded_commit, entry_count, files = inspect_zip(archive, expected_prefix, errors)
    if embedded_commit != commit:
        errors.append("ZIP embedded Git commit does not match manifest commit")
    if manifest.get("archive_entry_count") != entry_count:
        errors.append("manifest archive_entry_count does not match ZIP")
    if manifest.get("file_count") != len(files):
        errors.append("manifest file_count does not match ZIP")
    if manifest.get("files") != files:
        errors.append("manifest file inventory does not match ZIP")
    archive_paths = {item["path"] for item in files}
    if not REQUIRED_FILES.issubset(archive_paths):
        errors.append(f"archive is missing required files: {sorted(REQUIRED_FILES - archive_paths)}")
    if set(manifest.get("required_files", [])) != REQUIRED_FILES:
        errors.append("manifest required_files contract is incomplete")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: verify_release.py PATH_TO_RELEASE_ZIP", file=sys.stderr)
        return 2
    archive = Path(argv[1]).resolve()
    errors = verify_release_bundle(archive)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(f"Release bundle is valid: {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
