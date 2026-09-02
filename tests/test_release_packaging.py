from __future__ import annotations

import hashlib
import importlib.util
import json
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


packager = load_module("release_packager", ROOT / "tools" / "package_release.py")
verifier = load_module("release_verifier", ROOT / "tools" / "verify_release.py")


class ReleasePackagingTests(unittest.TestCase):
    tag = "v9.9.9"
    commit = "a" * 40

    def build_bundle(
        self,
        root: Path,
        *,
        omit: set[str] | None = None,
        unsafe_path: bool = False,
        symlink: bool = False,
    ) -> Path:
        omit = omit or set()
        prefix = f"{packager.PROJECT_NAME}-{self.tag}/"
        archive = root / f"{packager.PROJECT_NAME}-{self.tag}.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            bundle.comment = self.commit.encode("ascii")
            for relative in packager.REQUIRED_ARCHIVE_FILES:
                if relative not in omit:
                    bundle.writestr(prefix + relative, f"synthetic {relative}\n")
            if unsafe_path:
                bundle.writestr(prefix + "../escape.txt", "synthetic\n")
            if symlink:
                info = zipfile.ZipInfo(prefix + "linked-file")
                info.create_system = 3
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                bundle.writestr(info, "README.md")

        embedded, entry_count, files = packager.inspect_archive(archive, prefix)
        self.assertEqual(self.commit, embedded)
        archive_digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        manifest = archive.with_suffix(".manifest.json")
        payload = {
            "schema_version": verifier.SCHEMA_VERSION,
            "project": packager.PROJECT_NAME,
            "tag": self.tag,
            "commit": self.commit,
            "archive": archive.name,
            "archive_sha256": archive_digest,
            "archive_size_bytes": archive.stat().st_size,
            "archive_prefix": prefix,
            "archive_entry_count": entry_count,
            "file_count": len(files),
            "skill_path": f"skills/{packager.PROJECT_NAME}",
            "required_files": list(packager.REQUIRED_ARCHIVE_FILES),
            "files": files,
            "build_method": "git archive from a clean tagged commit",
        }
        manifest.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        manifest_digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
        archive.with_suffix(".zip.sha256").write_text(
            f"{archive_digest}  {archive.name}\n"
            f"{manifest_digest}  {manifest.name}\n",
            encoding="utf-8",
        )
        return archive

    def test_valid_inventory_backed_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            archive = self.build_bundle(Path(temporary))
            errors = verifier.verify_release_bundle(archive)
        self.assertEqual([], errors)

    def test_tampered_archive_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            archive = self.build_bundle(Path(temporary))
            archive.write_bytes(archive.read_bytes() + b"tamper")
            errors = verifier.verify_release_bundle(archive)
        self.assertTrue(any("checksum mismatch" in item for item in errors))
        self.assertTrue(any("archive_sha256" in item for item in errors))

    def test_manifest_tampering_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            archive = self.build_bundle(Path(temporary))
            manifest = archive.with_suffix(".manifest.json")
            payload = json.loads(manifest.read_text(encoding="utf-8"))
            payload["commit"] = "b" * 40
            manifest.write_text(json.dumps(payload), encoding="utf-8")
            errors = verifier.verify_release_bundle(archive)
        self.assertTrue(any("checksum mismatch" in item for item in errors))
        self.assertTrue(any("embedded Git commit" in item for item in errors))

    def test_path_traversal_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            archive = self.build_bundle(Path(temporary), unsafe_path=True)
            errors = verifier.verify_release_bundle(archive)
        self.assertTrue(any("unsafe or out-of-prefix path" in item for item in errors))

    def test_symlink_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            archive = self.build_bundle(Path(temporary), symlink=True)
            errors = verifier.verify_release_bundle(archive)
        self.assertTrue(any("symlink entry is forbidden" in item for item in errors))

    def test_missing_required_file_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            archive = self.build_bundle(Path(temporary), omit={"README.md"})
            errors = verifier.verify_release_bundle(archive)
        self.assertTrue(any("missing required files" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
