#!/usr/bin/env python3
"""Validate the public ya-rk-structure-codex package and repository hygiene."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path


SKILL_NAME = "ya-rk-structure-codex"
NAME_RE = re.compile(r"^[a-z0-9-]{1,64}$")
SECRET_PATTERNS = [
    re.compile(
        r"(?i)[\"']?(access[_-]?token|refresh[_-]?token|oauth[_-]?token|token|"
        r"api[_-]?key|client[_-]?secret|password|secret)[\"']?"
        r"\s*[:=]\s*[\"']?[A-Za-z0-9_./+~=-]{12,}"
    ),
    re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----"),
    re.compile(
        r"(?i)Authorization:\s*(?:Bearer|OAuth)\s+[A-Za-z0-9._~+/-]{12,}"
    ),
    re.compile(r"\b(?:y0_|ya29\.)[A-Za-z0-9._-]{16,}\b"),
    re.compile(r"\b(?:gh[oprsu]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
]
LOCAL_PATH_PATTERNS = [
    re.compile(r"/mnt/[a-z]/Users/", re.IGNORECASE),
    re.compile(r"/(?:home|Users)/[^/\s]+/", re.IGNORECASE),
    re.compile(r"[A-Za-z]:[\\/]Users[\\/][^\\/\s]+[\\/]", re.IGNORECASE),
    re.compile(r"\\\\[A-Za-z0-9._-]+\\[A-Za-z0-9.$_-]+"),
]
FORBIDDEN_PARTS = {
    "__pycache__",
    "browser-profile",
    "cookies",
    "exports",
    "private",
    "production-data",
    "reports",
    "screenshots",
}
TEXT_NAMES = {".gitignore", ".gitattributes", "LICENSE"}
TEXT_SUFFIXES = {
    ".cfg",
    ".env",
    ".ini",
    ".json",
    ".md",
    ".py",
    ".sh",
    ".toml",
    ".txt",
    ".yaml",
    ".yml",
}
FORBIDDEN_SUFFIXES = {
    ".db",
    ".docx",
    ".gif",
    ".har",
    ".jpeg",
    ".jpg",
    ".jsonl",
    ".key",
    ".ods",
    ".pdf",
    ".pem",
    ".png",
    ".sqlite",
    ".sqlite3",
    ".webp",
    ".xls",
    ".xlsx",
}
FORBIDDEN_FILE_PATTERNS = (
    re.compile(r"(?i)^storage[_-]?state.*\.json$"),
    re.compile(r"(?i)^cookies?(?:\..+)?$"),
)
REQUIRED_RESOURCES = {
    "agents/openai.yaml",
    "examples/blueprint.example.json",
    "examples/hypothesis-blueprint.example.json",
    "examples/experiment-result.example.json",
    "references/object-model.md",
    "references/campaign-layer.md",
    "references/group-layer.md",
    "references/responsive-ad-layer.md",
    "references/inheritance-and-effective-state.md",
    "references/assembly-workflow.md",
    "references/change-control.md",
    "references/hypothesis-model.md",
    "references/measurement-and-experiments.md",
    "references/experiment-results.md",
    "references/official-sources.md",
    "scripts/resolve_effective_settings.py",
    "scripts/validate_blueprint.py",
    "scripts/validate_hypothesis_blueprint.py",
    "scripts/score_hypotheses.py",
    "scripts/plan_binary_experiment.py",
    "scripts/analyze_experiment.py",
}
OFFICIAL_SOURCE_URLS = {
    "https://yandex.ru/support/direct/ru/llms.txt",
    "https://yandex.ru/dev/direct/doc/ru/llms.txt",
    "https://yandex.ru/support/direct-commander-new/ru/llms.txt",
    "https://yandex.ru/support/direct/ru/unified-performance-campaign/create-campaign",
    "https://yandex.ru/support/direct/ru/unified-performance-campaign/create-group",
    "https://yandex.ru/support/direct/ru/unified-performance-campaign/create-comb-ad",
    "https://yandex.ru/support/direct/ru/campaigns/experiments",
    "https://yandex.ru/support/direct/ru/efficiency/ad-groups",
    "https://yandex.ru/support/direct/ru/efficiency/reformulation",
    "https://yandex.ru/support/direct/ru/statistics/profit-and-value",
    "https://yandex.ru/dev/direct/doc/ru/campaigns/add-unified-campaign",
    "https://yandex.ru/dev/direct/doc/ru/adgroups/add",
    "https://yandex.ru/dev/direct/doc/ru/ads/add",
}


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must start with YAML frontmatter")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError("SKILL.md frontmatter is not closed")
    result: dict[str, str] = {}
    for raw_line in text[4:end].splitlines():
        if not raw_line.strip() or raw_line.startswith((" ", "\t")):
            continue
        if ":" not in raw_line:
            raise ValueError(f"invalid frontmatter line: {raw_line}")
        key, value = raw_line.split(":", 1)
        result[key.strip()] = value.strip().strip("\"'")
    return result


def validate_discovery_description(description: str) -> list[str]:
    lowered = description.lower()
    term_groups = {
        "Yandex Direct": ("yandex direct", "яндекс директ"),
        "campaign": ("campaign", "кампан"),
        "ad group": ("ad group", "ad-group", "group", "групп"),
        "responsive ad": (
            "responsive ad",
            "responsive-ad",
            "combinatorial",
            "комбинатор",
        ),
    }
    missing = [
        label
        for label, aliases in term_groups.items()
        if not any(alias in lowered for alias in aliases)
    ]
    if not missing:
        return []
    return [f"description missing discovery concepts: {', '.join(missing)}"]


def validate_skill(skill_dir: Path) -> list[str]:
    errors: list[str] = []
    skill_file = skill_dir / "SKILL.md"
    if not skill_file.is_file():
        return [f"missing {skill_file}"]
    text = skill_file.read_text(encoding="utf-8")
    try:
        metadata = parse_frontmatter(text)
    except ValueError as exc:
        return [str(exc)]

    if set(metadata) != {"name", "description"}:
        errors.append("SKILL.md frontmatter may contain only name and description")
    name = metadata.get("name", "")
    description = metadata.get("description", "")
    if not NAME_RE.fullmatch(name):
        errors.append("name must be 1-64 lowercase letters, digits, or hyphens")
    if name != skill_dir.name or name != SKILL_NAME:
        errors.append(f"frontmatter name must be {SKILL_NAME}")
    if not description or len(description) > 1024:
        errors.append("description is required and must be at most 1024 characters")
    else:
        errors.extend(validate_discovery_description(description))
    if len(text.splitlines()) > 500:
        errors.append("SKILL.md must stay under 500 lines")

    lowered_skill = text.lower()
    if "read-only" not in lowered_skill:
        errors.append("SKILL.md must state the read-only default")
    if "authoriz" not in lowered_skill and "разреш" not in lowered_skill:
        errors.append("SKILL.md must require authorization for live writes")

    for item in sorted(REQUIRED_RESOURCES):
        if not (skill_dir / item).is_file():
            errors.append(f"missing skill resource: {item}")

    for link in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
        if "://" in link or link.startswith("#"):
            continue
        target = (skill_dir / link).resolve()
        try:
            target.relative_to(skill_dir.resolve())
        except ValueError:
            errors.append(f"reference escapes skill directory: {link}")
            continue
        if not target.exists():
            errors.append(f"missing referenced file: {link}")

    openai_yaml = skill_dir / "agents" / "openai.yaml"
    if openai_yaml.is_file():
        yaml_text = openai_yaml.read_text(encoding="utf-8")
        if f"${SKILL_NAME}" not in yaml_text:
            errors.append(
                f"agents/openai.yaml default prompt must name ${SKILL_NAME}"
            )

    sources_path = skill_dir / "references" / "official-sources.md"
    if sources_path.is_file():
        sources_text = sources_path.read_text(encoding="utf-8")
        for url in sorted(OFFICIAL_SOURCE_URLS):
            if url not in sources_text:
                errors.append(f"official source map missing: {url}")

    example_path = skill_dir / "examples" / "blueprint.example.json"
    if example_path.is_file():
        try:
            example = json.loads(example_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"invalid blueprint example JSON: {exc}")
        else:
            if not isinstance(example, dict):
                errors.append("blueprint example must be a JSON object")

    hypothesis_path = skill_dir / "examples" / "hypothesis-blueprint.example.json"
    if hypothesis_path.is_file():
        try:
            hypothesis_example = json.loads(hypothesis_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"invalid hypothesis example JSON: {exc}")
        else:
            if not isinstance(hypothesis_example, dict):
                errors.append("hypothesis example must be a JSON object")
            elif hypothesis_example.get("schema_version") != "hypothesis-blueprint/1.0":
                errors.append("hypothesis example must use hypothesis-blueprint/1.0")
            elif hypothesis_example.get("execute") is not False:
                errors.append("hypothesis example must keep execute=false")

    experiment_path = skill_dir / "examples" / "experiment-result.example.json"
    if experiment_path.is_file():
        try:
            experiment_example = json.loads(experiment_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"invalid experiment result example JSON: {exc}")
        else:
            if not isinstance(experiment_example, dict):
                errors.append("experiment result example must be a JSON object")
            elif experiment_example.get("schema_version") != "experiment-result/1.0":
                errors.append("experiment example must use experiment-result/1.0")
            elif experiment_example.get("execute") is not False:
                errors.append("experiment example must keep execute=false")

    offline_scripts = sorted((skill_dir / "scripts").glob("*.py"))
    for script_path in offline_scripts:
        if not script_path.is_file():
            continue
        script_text = script_path.read_text(encoding="utf-8").lower()
        network_markers = (
            "import requests",
            "from requests",
            "urllib.request",
            "http.client",
            "import socket",
            "from socket",
            "playwright",
            "selenium",
        )
        for marker in network_markers:
            if marker in script_text:
                errors.append(
                    f"offline script must not use network tooling; "
                    f"found {marker} in {script_path.name}"
                )

    for path in skill_dir.rglob("*"):
        if path.is_dir() or "__pycache__" in path.parts:
            continue
        relative = path.relative_to(skill_dir)
        if path.name.lower() == "readme.md":
            errors.append("README.md must not be inside the skill directory")
        if any(part.lower() in FORBIDDEN_PARTS for part in relative.parts):
            errors.append(f"forbidden runtime path in skill: {relative}")
    return errors


def validate_skills_config(root: Path) -> list[str]:
    config_path = root / "skills.sh.json"
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"invalid skills.sh.json: {exc}"]
    groups = config.get("groupings")
    if not isinstance(groups, list) or not groups:
        return ["skills.sh.json must contain at least one grouping"]
    listed = [
        skill
        for group in groups
        if isinstance(group, dict)
        for skill in group.get("skills", [])
    ]
    if SKILL_NAME not in listed:
        return [f"skills.sh.json must list {SKILL_NAME}"]
    return []


def repository_files(root: Path) -> list[Path]:
    """Return tracked and unignored files so generated ignored caches do not mask CI risk."""
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
        check=False,
        capture_output=True,
    )
    if result.returncode == 0:
        return [root / item.decode("utf-8") for item in result.stdout.split(b"\0") if item]
    return [path for path in root.rglob("*") if path.is_file() and ".git" not in path.parts]


def validate_repository(root: Path) -> list[str]:
    errors = validate_skills_config(root)
    required_files = (
        "README.md",
        "LICENSE",
        "SECURITY.md",
        "CONTRIBUTING.md",
        "CHANGELOG.md",
        ".gitignore",
        ".gitattributes",
        ".github/workflows/validate.yml",
        "docs/research-basis.md",
        "tools/package_release.py",
        "tools/verify_release.py",
    )
    for required in required_files:
        if not (root / required).is_file():
            errors.append(f"missing repository file: {required}")

    for path in repository_files(root):
        relative = path.relative_to(root)
        if path.is_symlink():
            errors.append(f"symlinks are forbidden in the public package: {relative}")
            continue
        if any(part.lower() in FORBIDDEN_PARTS for part in relative.parts):
            errors.append(f"forbidden public path: {relative}")
        if any(pattern.fullmatch(path.name) for pattern in FORBIDDEN_FILE_PATTERNS):
            errors.append(f"forbidden sensitive filename: {relative}")
        suffix = path.suffix.lower()
        if suffix in FORBIDDEN_SUFFIXES:
            errors.append(f"forbidden public file type: {relative}")
            continue
        if path.name not in TEXT_NAMES and suffix not in TEXT_SUFFIXES:
            errors.append(f"unapproved public file type: {relative}")
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"non-UTF-8 text file: {relative}")
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(content):
                errors.append(f"possible secret in {relative}")
                break
        for pattern in LOCAL_PATH_PATTERNS:
            if pattern.search(content):
                errors.append(f"local absolute path in public file: {relative}")
                break
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: validate_skill.py PATH_TO_SKILL", file=sys.stderr)
        return 2
    skill_dir = Path(argv[1]).resolve()
    if not skill_dir.is_dir():
        print(f"ERROR: skill directory does not exist: {skill_dir}")
        return 1
    if len(skill_dir.parents) < 2:
        print("ERROR: skill directory must be inside a repository skills/ folder")
        return 1
    root = skill_dir.parents[1]
    errors = validate_skill(skill_dir) + validate_repository(root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(f"Skill and repository are valid: {skill_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
