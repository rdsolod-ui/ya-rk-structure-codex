#!/usr/bin/env python3
"""Build a clean tagged source ZIP and SHA-256 file for a GitHub Release."""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path


PROJECT_NAME = "ya-rk-structure-codex"
TAG_RE = re.compile(r"^v\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")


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

    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    checksum.write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
    print(archive)
    print(checksum)
    print(digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
