"""Pick a small, fixed set of question ids from a split for quick runs (development tool).

The same id file is passed to every compared run (``eval_train --ids``), so each run asks exactly the
same questions. Choice, deterministic for a seed:

- at most ``--max-shops`` shops, so only that many golds are built (~30 s each); shops are taken
  greedily by how many answer types they add, then by how many usable questions they have;
- inside those shops, answer types are visited round-robin, rarest first, so the set mixes types;
- with ``--normalized``, questions whose ``normalized_question`` differs from ``question`` come first
  (an identical text gives an identical greedy run, so it tells nothing about normalisation).

The id file is written once under ``scripts/experiments/answer_path/question_sets/`` and committed;
a rerun reads it back instead of picking again (``--force`` to pick anew).

The set is then materialised as split folders with the ``/data`` layout ``predict.sh`` and
``eval_train --split`` read, same ids in each, read-only, with a ``SPLIT.json`` of sha256 checked on rerun:

- ``data/derived/splits/question_sets/<name>/raw/``: ``question`` as in the source split;
- ``data/derived/splits/question_sets/<name>/normalized/`` (with ``--normalized``): ``question`` replaced
  by the ``normalized_question`` of the same id.

    python -m scripts.experiments.answer_path.pick_questions --split data/derived/splits/by_type/seed42/test \
        --normalized data/derived/reference_questions/<run>/questions.jsonl --n 20 --name smoke20
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from scripts.experiments.answer_path.label_train_queries import ROOT, _jsonl
from scripts.experiments.answer_path.make_splits import (
    COPIED,
    OUT_DIR,
    _lock,
    _sha256,
    _unlock_and_remove,
    _write_jsonl,
)

SETS_DIR = Path(__file__).resolve().parent / "question_sets"
SETS_OUT = OUT_DIR / "question_sets"


def read_id_file(path: Path) -> list[str]:
    lines = (line.split("#", 1)[0].strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line for line in lines if line]


def materialise(ids: Sequence[str], split: Path, folder: Path, *, texts: Mapping[str, str] | None = None,
                force: bool = False) -> dict[str, Any]:
    """One split folder holding exactly ``ids`` (split order); ``texts`` replaces ``question`` per id."""
    wanted = set(ids)
    questions = [dict(q) for q in _jsonl(split / "questions.jsonl") if q["id"] in wanted]
    if len(questions) != len(wanted):
        missing = wanted - {q["id"] for q in questions}
        raise SystemExit(f"{len(missing)} ids are not in {split}: {sorted(missing)[:5]}")
    if texts is not None:
        missing = [q["id"] for q in questions if not texts.get(q["id"])]
        if missing:
            raise SystemExit(f"{len(missing)} ids have no normalized_question: {missing[:5]}")
        for q in questions:
            q["question"] = texts[q["id"]]
    answers = {a["id"]: a for a in _jsonl(split / "answers.jsonl")}
    shops = sorted({str(q["business_id"]) for q in questions})
    summary: dict[str, Any] = {"questions": len(questions), "businesses": shops,
                               "question_text": "normalized_question" if texts is not None else "question",
                               "source_split": split.resolve().relative_to(ROOT).as_posix()
                               if split.resolve().is_relative_to(ROOT) else str(split)}
    record = folder / "SPLIT.json"
    if record.exists() and not force:
        old = json.loads(record.read_text(encoding="utf-8"))
        now = {"questions_sha256": _sha256(folder / "questions.jsonl"),
               "answers_sha256": _sha256(folder / "answers.jsonl")}
        if old["questions"] != summary["questions"] or any(old[k] != v for k, v in now.items()):
            raise SystemExit(f"{folder} does not match its SPLIT.json; rerun with --force to rebuild it")
        return old
    if folder.exists():
        _unlock_and_remove(folder)
    (folder / "data").mkdir(parents=True)
    _write_jsonl(folder / "questions.jsonl", questions)
    _write_jsonl(folder / "answers.jsonl", [answers[q["id"]] for q in questions])
    for name in COPIED:
        if (split / name).exists():
            _ = shutil.copy2(split / name, folder / name)
    for biz in shops:
        _ = shutil.copytree(split / "data" / biz, folder / "data" / biz)
    summary |= {"questions_sha256": _sha256(folder / "questions.jsonl"),
                "answers_sha256": _sha256(folder / "answers.jsonl")}
    _ = record.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _lock(folder)
    return summary


def pick(questions: Sequence[Mapping[str, Any]], types: Mapping[str, str], *, n: int, max_shops: int, seed: int,
         differs: Mapping[str, bool] | None = None) -> list[str]:
    differs = differs or {}

    def usable(q: Mapping[str, Any]) -> bool:
        return differs.get(q["id"], True) if differs else True

    by_shop: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for q in questions:
        by_shop[str(q["business_id"])].append(q)
    shops: list[str] = []
    covered: set[str] = set()
    while len(shops) < max_shops and len(shops) < len(by_shop):
        def gain(b: str) -> tuple[int, int]:
            good = [q for q in by_shop[b] if usable(q)]
            return len({types[q["id"]] for q in good} - covered), len(good)
        # max() keeps the first of equals, so ties go to the smallest shop id
        best = max((b for b in sorted(by_shop) if b not in shops), key=gain)
        shops.append(best)
        covered |= {types[q["id"]] for q in by_shop[best] if usable(q)}

    rng = random.Random(seed)
    queues: dict[str, list[str]] = defaultdict(list)
    pool = sorted((q for b in shops for q in by_shop[b]), key=lambda q: q["id"])
    rng.shuffle(pool)
    pool.sort(key=lambda q: not usable(q))          # stable: usable first, shuffled within
    for q in pool:
        queues[types[q["id"]]].append(str(q["id"]))
    totals: dict[str, int] = defaultdict(int)
    for t in types.values():
        totals[t] += 1
    order = sorted(queues, key=lambda t: (totals[t], t))   # rarest type first
    chosen: list[str] = []
    while len(chosen) < n and any(queues.values()):
        for t in order:
            if queues[t] and len(chosen) < n:
                chosen.append(queues[t].pop(0))
    return chosen


def main(argv: Sequence[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description="Pick a fixed set of question ids for quick compared runs.")
    _ = parser.add_argument("--split", type=Path, required=True, help="split folder with questions/answers.jsonl")
    _ = parser.add_argument("--normalized", type=Path, help="questions.jsonl with normalized_question per id")
    _ = parser.add_argument("--n", type=int, default=20)
    _ = parser.add_argument("--max-shops", type=int, default=3)
    _ = parser.add_argument("--seed", type=int, default=42)
    _ = parser.add_argument("--name", default="smoke20")
    _ = parser.add_argument("--out", type=Path, default=SETS_OUT)
    _ = parser.add_argument("--force", action="store_true", help="pick the ids again and rebuild the folders")
    args = parser.parse_args(argv)

    path = SETS_DIR / f"{args.name}.txt"
    questions = _jsonl(args.split / "questions.jsonl")
    types = {a["id"]: str(a["type"]) for a in _jsonl(args.split / "answers.jsonl")}
    norm = {r["id"]: r.get("normalized_question") for r in _jsonl(args.normalized)} if args.normalized else {}
    differs = {q["id"]: bool(norm.get(q["id"])) and norm[q["id"]] != q["question"] for q in questions} if norm else None
    if path.exists() and not args.force:
        ids = read_id_file(path)                       # locked: read back, never picked again
        print(f"{path} exists: using its {len(ids)} ids")
    else:
        ids = pick(questions, types, n=args.n, max_shops=args.max_shops, seed=args.seed, differs=differs)
        _write_id_file(path, ids, args, questions, types, differs)
    folder = args.out / args.name
    versions = {"raw": materialise(ids, args.split, folder / "raw", force=args.force)}
    if norm:
        texts = {i: str(norm[i]) for i in ids if norm.get(i)}
        versions["normalized"] = materialise(ids, args.split, folder / "normalized", texts=texts, force=args.force)
    for version, s in versions.items():
        print(f"{version:10}: {s['questions']} questions ({s['question_text']}), shops {s['businesses']} "
              f"-> {folder / version}")
    return folder


def _write_id_file(path: Path, ids: Sequence[str], args: argparse.Namespace,
                   questions: Sequence[Mapping[str, Any]], types: Mapping[str, str],
                   differs: Mapping[str, bool] | None) -> None:
    by_id = {q["id"]: q for q in questions}

    def rel(p: Path) -> str:
        p = p.resolve()
        return p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p)

    lines = [f"# {args.name}: {len(ids)} questions picked by pick_questions.py (seed {args.seed}, "
             f"max {args.max_shops} shops)",
             f"# split: {rel(args.split)} (questions sha256 "
             f"{hashlib.sha256((args.split / 'questions.jsonl').read_bytes()).hexdigest()[:16]})"]
    if args.normalized:
        lines.append(f"# normalized: {rel(args.normalized)}")
    lines.append("# id                 type          shop     normalized text differs")
    for i in ids:
        flag = "" if differs is None else ("yes" if differs[i] else "no")
        lines.append(f"{i:20} # {types[i]:13} {by_id[i]['business_id']:8} {flag}")
    path.parent.mkdir(parents=True, exist_ok=True)
    _ = path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"-> {path}")


if __name__ == "__main__":
    _ = main()
