"""Enforce dependency, offline and data-path rules on ``src/datamate``.

Rules live in ``docs/02_data_normalization/02_team_project_structure.md``. When a new
top-level package is added under ``src/datamate``, add it to ``ALLOWED`` and the doc in
the same change; this test fails for unknown packages on purpose.
"""
import ast
import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "datamate"

# package -> datamate packages it may import. ``runtime`` and root modules see everything.
ALLOWED: dict[str, set[str]] = {
    "contracts": set(),
    "values": {"contracts"},
    "question_preprocessing": {"contracts", "values"},
    "storage": {"contracts", "core"},
    "business_data": {"contracts", "values", "storage"},
    "linking": {"contracts", "values", "core", "semantic"},
    "engines": {"contracts"},
    "core": {"contracts"},
    "ingestion": {"contracts", "core"},
    "semantic": {"contracts", "core", "storage", "ingestion"},
    "testing": {"contracts", "core", "ingestion", "storage", "semantic"},
    "query": {"contracts", "core", "storage", "semantic", "linking"},
}
SEES_ALL = {"runtime"}

# Network or development-only clients must never be imported by inference code.
FORBIDDEN = {
    "langchain", "langchain_core", "langsmith", "langfuse", "openai",
    "requests", "httpx", "aiohttp", "urllib3", "scripts",
    "urllib.request", "http.client",
}


def _package_parts(path: Path) -> list[str]:
    return ["datamate", *path.relative_to(SRC).with_suffix("").parts[:-1]]


def _imports(path: Path) -> list[str]:
    """Absolute dotted names imported by ``path``, with relative imports resolved."""
    package = _package_parts(path)
    names: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - (node.level - 1)] if node.level else []
            module = [*base, *(node.module.split(".") if node.module else [])]
            if module == ["datamate"] or (node.level and not node.module):
                names.extend(".".join([*module, alias.name]) for alias in node.names)
            else:
                names.append(".".join(module))
    return names


def _owner(path: Path) -> str | None:
    parts = path.relative_to(SRC).parts
    return parts[0] if len(parts) > 1 else None


class ImportBoundaryTests(unittest.TestCase):
    def test_every_package_is_declared(self):
        packages = {p.name for p in SRC.iterdir() if p.is_dir() and not p.name.startswith("__")}
        unknown = packages - ALLOWED.keys() - SEES_ALL - {"resources"}
        self.assertFalse(unknown, f"declare in ALLOWED and the structure doc: {sorted(unknown)}")

    def test_packages_import_only_allowed_packages(self):
        violations = []
        for path in SRC.rglob("*.py"):
            owner = _owner(path)
            if owner is None or owner in SEES_ALL or owner not in ALLOWED:
                continue
            for name in _imports(path):
                parts = name.split(".")
                if parts[0] == "datamate" and len(parts) > 1:
                    target = parts[1]
                    if target != owner and target not in ALLOWED[owner]:
                        violations.append(f"{path.relative_to(SRC)}: {owner} -> {target}")
        self.assertFalse(violations, "\n".join(violations))

    def test_no_network_or_development_only_imports(self):
        violations = []
        for path in SRC.rglob("*.py"):
            for name in _imports(path):
                if any(name == bad or name.startswith(bad + ".") for bad in FORBIDDEN):
                    violations.append(f"{path.relative_to(SRC)}: {name}")
        self.assertFalse(violations, "\n".join(violations))

    def test_no_repo_local_data_paths_or_answer_files(self):
        """Inference reads only the mounted /data (never the repo's data/) and never answers.jsonl.

        Competition test data is mounted by the organizers; the train split also exposes
        ``answers.jsonl``, which inference must not read.
        """
        forbidden = re.compile(r"data/(raw|derived|labels|datazip|train|public_test|private_test)\b|answers\.jsonl")
        violations = []
        for path in SRC.rglob("*.py"):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                if forbidden.search(line):
                    violations.append(f"{path.relative_to(SRC)}:{number}: {line.strip()}")
        self.assertFalse(violations, "\n".join(violations))


if __name__ == "__main__":
    unittest.main()
