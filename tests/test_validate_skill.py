from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "tools" / "validate_skill.py"
SPEC = importlib.util.spec_from_file_location("repository_validator", MODULE_PATH)
assert SPEC and SPEC.loader
repository_validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(repository_validator)


class RepositoryHygieneTests(unittest.TestCase):
    def test_sensitive_text_binary_paths_and_symlinks_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            secret_value = "synthetic-value-with-24-characters"
            (root / "config.toml").write_text(
                'token = "' + secret_value + '"\n', encoding="utf-8"
            )
            (root / "notes.txt").write_text(
                "/" + "home/example/private/path\n", encoding="utf-8"
            )
            (root / "screen.png").write_bytes(b"not-a-real-image")
            (root / "storage_state.json").write_text("{}\n", encoding="utf-8")
            target = root / "target.md"
            target.write_text("synthetic\n", encoding="utf-8")
            (root / "linked.md").symlink_to(target)

            errors = repository_validator.validate_repository(root)

        self.assertTrue(any("possible secret in config.toml" in item for item in errors))
        self.assertTrue(any("local absolute path in public file: notes.txt" in item for item in errors))
        self.assertTrue(any("forbidden public file type: screen.png" in item for item in errors))
        self.assertTrue(any("forbidden sensitive filename: storage_state.json" in item for item in errors))
        self.assertTrue(any("symlinks are forbidden" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
