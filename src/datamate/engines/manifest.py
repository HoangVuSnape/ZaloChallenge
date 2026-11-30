"""``models/manifest.toml``: the model catalogue and the role -> model switch (ADR 0002).

``verify_selection`` is the start-up check. Any violation stops the run with a clear error instead of
falling back to another model: the selected model exists, its weights sit under ``models/`` and hash
to the declared ``sha256``, it was released before the cutoff under an allowed licence, and the
selected models together stay within 15B parameters.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

RELEASE_CUTOFF = dt.date(2026, 10, 26)     # weights must be public before this date (README)
MAX_PARAMS_B = 15.0                        # summed over every model used at inference
ALLOWED_LICENCES = frozenset({"apache-2.0", "mit", "bsd-2-clause", "bsd-3-clause"})
STATUSES = frozenset({"candidate", "selected", "rejected"})
_FIELDS = ("name", "role", "status", "source", "revision", "release_date", "licence", "params_b", "path",
           "sha256", "notes")


class ManifestError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class ModelEntry:
    name: str
    role: str
    status: str
    source: str
    revision: str
    release_date: dt.date
    licence: str
    params_b: float
    path: str
    sha256: str
    notes: str = ""

    def record(self) -> dict[str, Any]:
        """What run.json and each log record carry so two models' results never mix."""
        return {"name": self.name, "role": self.role, "revision": self.revision, "params_b": self.params_b,
                "licence": self.licence, "source": self.source}


@dataclass(frozen=True, slots=True)
class Manifest:
    models: Mapping[str, ModelEntry]
    select: Mapping[str, str]          # role -> model name

    def selected(self, role: str) -> ModelEntry:
        if role not in self.select:
            raise ManifestError(f"[select] has no model for role {role!r}")
        name = self.select[role]
        if name not in self.models:
            raise ManifestError(f"[select] {role} = {name!r} is not a [[model]] of the manifest")
        entry = self.models[name]
        if entry.role != role:
            raise ManifestError(f"model {name!r} has role {entry.role!r}, selected for {role!r}")
        return entry


def _entry(raw: Mapping[str, Any], n: int) -> ModelEntry:
    where = f"[[model]] #{n}"
    missing = [f for f in _FIELDS if f not in raw]
    if missing:
        raise ManifestError(f"{where}: missing {missing}")
    if extra := set(raw) - set(_FIELDS):
        raise ManifestError(f"{where}: unknown fields {sorted(extra)}")
    try:
        release = raw["release_date"] if isinstance(raw["release_date"], dt.date) else \
            dt.date.fromisoformat(str(raw["release_date"]))
    except ValueError as err:
        raise ManifestError(f"{where}: release_date must be YYYY-MM-DD") from err
    params = raw["params_b"]
    if isinstance(params, bool) or not isinstance(params, int | float) or params <= 0:
        raise ManifestError(f"{where}: params_b must be a positive number")
    if raw["status"] not in STATUSES:
        raise ManifestError(f"{where}: status must be one of {sorted(STATUSES)}")
    return ModelEntry(str(raw["name"]), str(raw["role"]), str(raw["status"]), str(raw["source"]),
                      str(raw["revision"]), release, str(raw["licence"]).lower(), float(params), str(raw["path"]),
                      str(raw["sha256"]).lower(), str(raw["notes"]))


def load_manifest(path: Path) -> Manifest:
    if not path.exists():
        raise ManifestError(f"no model manifest at {path}")
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    models: dict[str, ModelEntry] = {}
    for n, raw in enumerate(data.get("model", []), 1):
        entry = _entry(raw, n)
        if entry.name in models:
            raise ManifestError(f"model name {entry.name!r} appears twice")
        models[entry.name] = entry
    select = {str(k): str(v) for k, v in dict(data.get("select", {})).items()}
    return Manifest(models, select)


def weights_sha256(folder: Path) -> str:
    """SHA-256 over every file under ``folder``: relative POSIX path and bytes, in sorted path-string order.

    Sorting by the POSIX string (not by ``Path``, whose order is case-insensitive on Windows) gives the
    same digest on a Windows dev machine and inside the Linux image.
    """
    digest = hashlib.sha256()
    files = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file()}
    for rel in sorted(files):
        file = files[rel]
        digest.update(rel.encode("utf-8") + b"\0")
        with file.open("rb") as fh:
            while chunk := fh.read(1 << 24):
                digest.update(chunk)
    return digest.hexdigest()


def verify_selection(manifest: Manifest, roles: list[str], models_dir: Path, *, check_hash: bool = True
                     ) -> dict[str, tuple[ModelEntry, Path]]:
    """Check the models selected for ``roles``; returns role -> (entry, weights folder)."""
    chosen: dict[str, tuple[ModelEntry, Path]] = {}
    root = models_dir.resolve()
    for role in roles:
        entry = manifest.selected(role)
        if entry.status == "rejected":
            raise ManifestError(f"{entry.name}: status is rejected")
        # check_hash=False is the dev harness on unpinned weights; predict.sh always checks.
        if check_hash and (not entry.revision or not entry.sha256):
            raise ManifestError(f"{entry.name}: revision and sha256 must be filled before it can run")
        if entry.release_date >= RELEASE_CUTOFF:
            raise ManifestError(f"{entry.name}: released {entry.release_date}, not before {RELEASE_CUTOFF}")
        if entry.licence not in ALLOWED_LICENCES:
            raise ManifestError(f"{entry.name}: licence {entry.licence!r} not in {sorted(ALLOWED_LICENCES)}")
        folder = (root / entry.path).resolve()
        if not folder.is_relative_to(root) or not folder.is_dir():
            raise ManifestError(f"{entry.name}: weights folder {entry.path!r} is not a folder under {root}")
        if check_hash and (actual := weights_sha256(folder)) != entry.sha256:
            raise ManifestError(f"{entry.name}: sha256 {actual} does not match the manifest")
        chosen[role] = (entry, folder)
    total = sum(e.params_b for e, _ in {e.name: (e, f) for e, f in chosen.values()}.values())
    if total > MAX_PARAMS_B:
        raise ManifestError(f"selected models sum to {total}B parameters, over {MAX_PARAMS_B}B")
    return chosen
