#!/usr/bin/env python3
"""Build a clean, inventory-backed source bundle for a GitHub Release."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path


PROJECT_NAME = "ya-rk-structure-codex"
TAG_RE = re.compile(r"^v\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
REQUIRED_ARCHIVE_FILES = (
    "README.md",
    "LICENSE",
    "SECURITY.md",
    "CHANGELOG.md",
    "skills.sh.json",
    "skills/ya-rk-structure-codex/SKILL.md",
    "skills/ya-rk-structure-codex/agents/openai.yaml",
)


def run(*args: str, cwd: Path) -> str:
    result = subprocess.run(
        args,
        cwd=cwd,
        check=True,
        text=True,
        capture_output=True,
    )
    return result.stdout.strip()


def fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def inspect_archive(archive: Path, prefix: str) -> tuple[str, int, list[dict[str, object]]]:
    """Return embedded commit, total entries, and a per-file inventory."""
    files: list[dict[str, object]] = []
    with zipfile.ZipFile(archive) as bundle:
        embedded_commit = bundle.comment.decode("ascii")
        infos = bundle.infolist()
        for info in sorted(infos, key=lambda item: item.filename):
            if info.is_dir():
                continue
            if not info.filename.startswith(prefix):
                raise ValueError(f"archive entry is outside prefix: {info.filename}")
            relative = info.filename[len(prefix) :]
            content = bundle.read(info)
            files.append(
                {
                    "path": relative,
                    "size_bytes": len(content),
                    "sha256": sha256_bytes(content),
                }
            )
    return embedded_commit, len(infos), files


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not TAG_RE.fullmatch(argv[1]):
        print("usage: package_release.py vX.Y.Z", file=sys.stderr)
        return 2

    tag = argv[1]
    root = Path(__file__).resolve().parents[1]

    try:
        run("git", "rev-parse", "--is-inside-work-tree", cwd=root)
        tag_commit = run(
            "git", "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}", cwd=root
        )
        head_commit = run("git", "rev-parse", "HEAD", cwd=root)
        status = run("git", "status", "--porcelain", "--untracked-files=all", cwd=root)
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() if exc.stderr else str(exc)
        return fail(f"git preflight failed: {detail}")

    if status:
        return fail("working tree must be clean before packaging")
    if tag_commit != head_commit:
        return fail(f"HEAD must point to {tag} before packaging")

    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    archive = dist / f"{PROJECT_NAME}-{tag}.zip"
    checksum = archive.with_suffix(archive.suffix + ".sha256")
    manifest = archive.with_suffix(".manifest.json")
    prefix = f"{PROJECT_NAME}-{tag}/"

    try:
        subprocess.run(
            [
                "git",
                "archive",
                "--format=zip",
                f"--prefix={prefix}",
                "-o",
                str(archive),
                tag,
            ],
            cwd=root,
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        return fail(f"git archive failed: {exc}")

    try:
        embedded_commit, entry_count, files = inspect_archive(archive, prefix)
    except (OSError, UnicodeDecodeError, ValueError, zipfile.BadZipFile) as exc:
        return fail(f"archive inspection failed: {exc}")
    if embedded_commit != head_commit:
        return fail("git archive commit comment does not match HEAD")
    available = {str(item["path"]) for item in files}
    missing = sorted(set(REQUIRED_ARCHIVE_FILES) - available)
    if missing:
        return fail(f"archive is missing required files: {missing}")

    digest = sha256_bytes(archive.read_bytes())
    manifest_payload = {
        "schema_version": "release-manifest/1.0",
        "project": PROJECT_NAME,
        "tag": tag,
        "commit": head_commit,
        "archive": archive.name,
        "archive_sha256": digest,
        "archive_size_bytes": archive.stat().st_size,
        "archive_prefix": prefix,
        "archive_entry_count": entry_count,
        "file_count": len(files),
        "skill_path": f"skills/{PROJECT_NAME}",
        "required_files": list(REQUIRED_ARCHIVE_FILES),
        "files": files,
        "build_method": "git archive from a clean tagged commit",
    }
    manifest.write_text(
        json.dumps(manifest_payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest_digest = sha256_bytes(manifest.read_bytes())
    checksum.write_text(
        f"{digest}  {archive.name}\n"
        f"{manifest_digest}  {manifest.name}\n",
        encoding="utf-8",
    )

    verifier = root / "tools" / "verify_release.py"
    verification = subprocess.run(
        [sys.executable, str(verifier), str(archive)],
        cwd=root,
        check=False,
        text=True,
        capture_output=True,
    )
    if verification.returncode != 0:
        detail = verification.stdout.strip() or verification.stderr.strip()
        return fail(f"release verification failed: {detail}")

    print(archive)
    print(checksum)
    print(manifest)
    print(digest)
    print(verification.stdout.strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
