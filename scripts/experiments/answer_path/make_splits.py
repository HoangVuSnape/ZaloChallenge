"""Frozen train / valid / test splits of the train data, by shop (development tool).

Every question of a shop lands in the same part: few-shot already excludes the asked shop and the
private test has shops never seen, so a split by question would score too well. Shops are stratified by
size (the small 40-question shops and the large ~118-question ones) so each part holds both kinds.

Locking:
- the shop lists of each seed are committed in ``scripts/experiments/answer_path/splits/seed<N>.json``;
  once that file exists the split is read from it, never drawn again;
- each part is materialised as a complete split folder (``questions.jsonl``, ``answers.jsonl``,
  ``rulebook.md``, ``calendar.csv``, ``data/<business_id>/``), the layout ``predict.sh`` reads at
  ``/data``, under ``data/derived/splits/seed<N>/<part>/``; its files are made read-only;
- ``SPLIT.json`` in each part records the shops and the sha256 of its questions and answers; a rerun
  checks them and stops on any difference.

    python -m scripts.experiments.answer_path.make_splits                 # seeds 42 and 43
    python -m scripts.experiments.answer_path.make_splits --seeds 44      # another one

Only train data (``answers.jsonl`` present) is read; public and private test never are.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import stat
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from scripts.experiments.answer_path.label_train_queries import ROOT, _jsonl, split_dir

PARTS = ("train", "valid", "test")
SHARES = {"valid": 0.15, "test": 0.15}          # the rest is train
SMALL_SHOP = 60                                  # questions; at most this many = small stratum
MANIFEST_DIR = Path(__file__).resolve().parent / "splits"
OUT_DIR = ROOT / "data" / "derived" / "splits"
COPIED = ("rulebook.md", "calendar.csv")


def draw(counts: Mapping[str, int], seed: int) -> dict[str, list[str]]:
    """Shops per part: each size stratum is shuffled with ``seed`` and cut by ``SHARES`` (at least one shop
    per part when the stratum has three or more)."""
    parts: dict[str, list[str]] = {p: [] for p in PARTS}
    strata = {"small": sorted(b for b, n in counts.items() if n <= SMALL_SHOP),
              "large": sorted(b for b, n in counts.items() if n > SMALL_SHOP)}
    rng = random.Random(seed)
    for name in ("small", "large"):
        shops = strata[name]
        rng.shuffle(shops)
        start = 0
        for part in ("valid", "test"):
            n = round(len(shops) * SHARES[part])
            n = max(n, 1) if len(shops) >= 3 else n
            parts[part] += shops[start:start + n]
            start += n
        parts["train"] += shops[start:]
    return {p: sorted(v) for p, v in parts.items()}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_jsonl(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            _ = fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _lock(folder: Path) -> None:
    for path in folder.rglob("*"):
        if path.is_file():
            path.chmod(stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)


def _unlock_and_remove(folder: Path) -> None:
    def onexc(func: Any, path: str, _exc: BaseException) -> None:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        func(path)
    shutil.rmtree(folder, onexc=onexc)


def manifest_for(seed: int, source: Path) -> dict[str, Any]:
    """The committed manifest of ``seed``, created from ``source`` the first time."""
    path = MANIFEST_DIR / f"seed{seed}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    questions = _jsonl(source / "questions.jsonl")
    counts = Counter(str(q["business_id"]) for q in questions)
    manifest = {"seed": seed, "method": f"by shop, stratified small (<= {SMALL_SHOP} questions) / large, "
                                        f"valid {SHARES['valid']:.0%}, test {SHARES['test']:.0%} of each stratum",
                "source_questions_sha256": _sha256(source / "questions.jsonl"),
                "parts": draw(counts, seed)}
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    _ = path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def materialise(manifest: Mapping[str, Any], source: Path, out: Path, *, force: bool = False) -> dict[str, Any]:
    """Write (or check) the three part folders of one seed; returns their summaries."""
    if _sha256(source / "questions.jsonl") != manifest["source_questions_sha256"]:
        raise SystemExit(f"{source}/questions.jsonl differs from the one seed {manifest['seed']} was drawn from")
    questions = _jsonl(source / "questions.jsonl")
    answers = {a["id"]: a for a in _jsonl(source / "answers.jsonl")}
    shops = [s for part in PARTS for s in manifest["parts"][part]]
    if len(shops) != len(set(shops)) or set(shops) != {str(q["business_id"]) for q in questions}:
        raise SystemExit(f"seed {manifest['seed']}: parts must cover every shop exactly once")
    summaries: dict[str, Any] = {}
    for part in PARTS:
        folder = out / f"seed{manifest['seed']}" / part
        keep = set(manifest["parts"][part])
        qs = [q for q in questions if q["business_id"] in keep]
        summary = {"seed": manifest["seed"], "part": part, "businesses": sorted(keep), "questions": len(qs),
                   "answer_types": dict(sorted(Counter(answers[q["id"]]["type"] for q in qs).items()))}
        record = folder / "SPLIT.json"
        if record.exists() and not force:
            old = json.loads(record.read_text(encoding="utf-8"))
            now = {"questions_sha256": _sha256(folder / "questions.jsonl"),
                   "answers_sha256": _sha256(folder / "answers.jsonl")}
            if old["businesses"] != summary["businesses"] or any(old[k] != v for k, v in now.items()):
                raise SystemExit(f"{folder} does not match its SPLIT.json; rerun with --force to rebuild it")
            summaries[part] = old
            continue
        if folder.exists():
            _unlock_and_remove(folder)
        (folder / "data").mkdir(parents=True)
        _write_jsonl(folder / "questions.jsonl", qs)
        _write_jsonl(folder / "answers.jsonl", [answers[q["id"]] for q in qs])
        for name in COPIED:
            if (source / name).exists():
                _ = shutil.copy2(source / name, folder / name)
        for biz in sorted(keep):
            _ = shutil.copytree(source / "data" / biz, folder / "data" / biz)
        summary |= {"questions_sha256": _sha256(folder / "questions.jsonl"),
                    "answers_sha256": _sha256(folder / "answers.jsonl")}
        _ = record.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _lock(folder)
        summaries[part] = summary
    return summaries


def main(argv: Sequence[str] | None = None) -> dict[int, Any]:
    parser = argparse.ArgumentParser(description="Frozen train / valid / test splits of the train data, by shop.")
    _ = parser.add_argument("--seeds", type=int, nargs="+", default=[42, 43])
    _ = parser.add_argument("--split", type=Path, default=None, help="train split folder (default: auto)")
    _ = parser.add_argument("--out", type=Path, default=OUT_DIR)
    _ = parser.add_argument("--force", action="store_true", help="rebuild part folders (shop lists stay locked)")
    args = parser.parse_args(argv)
    source = split_dir(args.split)
    done: dict[int, Any] = {}
    for seed in args.seeds:
        done[seed] = materialise(manifest_for(seed, source), source, args.out, force=args.force)
        for part, s in done[seed].items():
            print(f"seed {seed} {part:5}: {len(s['businesses']):2} shops, {s['questions']:4} questions, "
                  f"{s['answer_types']}")
    return done


if __name__ == "__main__":
    _ = main()
