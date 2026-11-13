"""Frozen train / valid / test splits of the train data, by question, stratified by answer ``type``.

``make_splits`` keeps every question of a shop in one part, so the rare types (``table`` 19, ``boolean``
23 questions in train) land in test by luck. Here each answer type gets its own quota in valid and test:

- default quota of a type: ``round(share * n)``, at least ``--min-per-type`` (so rare types are testable),
  and never so many that train keeps fewer than ``--min-train`` of that type;
- ``--test-quota table=8 boolean=8`` / ``--valid-quota ...`` set a type's count by hand;
- inside a type, questions are shuffled with the seed; test is taken first, then valid, the rest is train.

Trade-off: a shop's questions are spread over the three parts (its data is copied into each part that
asks about it). The real test has unseen shops, so this split scores a little too well where the model
or calibrator learns per shop; use the ``make_splits`` (by shop) split to measure that.

Locking, as in ``make_splits``: the question ids of each part are committed in
``splits/by_type/seed<N>.json`` (with the quotas used); once that file exists it is read, never drawn
again. Each part is written to ``data/derived/splits/by_type/seed<N>/<part>/`` with the layout
``predict.sh`` reads at ``/data``, read-only, with a ``SPLIT.json`` of sha256 checked on every rerun.

    python -m scripts.experiments.answer_path.make_type_splits --stats      # counts and quotas, writes nothing
    python -m scripts.experiments.answer_path.make_type_splits              # seeds 42 and 43
    python -m scripts.experiments.answer_path.make_type_splits --seeds 44 --test-quota table=6

Only train data (``answers.jsonl`` present) is read; public and private test never are.
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from scripts.experiments.answer_path.label_train_queries import _jsonl, split_dir
from scripts.experiments.answer_path.make_splits import (
    COPIED,
    MANIFEST_DIR,
    OUT_DIR,
    PARTS,
    _lock,
    _sha256,
    _unlock_and_remove,
    _write_jsonl,
)

TYPE_MANIFEST_DIR = MANIFEST_DIR / "by_type"
TYPE_OUT_DIR = OUT_DIR / "by_type"
SHARES = {"test": 0.15, "valid": 0.15}
MIN_PER_TYPE = 5
MIN_TRAIN = 5


def type_counts(answers: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    return dict(Counter(str(a["type"]) for a in answers).most_common())


def quotas(counts: Mapping[str, int], *, shares: Mapping[str, float] = SHARES, min_per_type: int = MIN_PER_TYPE,
           min_train: int = MIN_TRAIN, overrides: Mapping[str, Mapping[str, int]] | None = None,
           ) -> dict[str, dict[str, int]]:
    """``{part: {type: n}}`` for test and valid. Overrides win; defaults shrink (valid first) to keep
    ``min_train`` in train."""
    overrides = overrides or {}
    for part, by_type in overrides.items():
        for t in by_type:
            if t not in counts:
                raise SystemExit(f"--{part}-quota names type {t!r}, not in train ({sorted(counts)})")
    out: dict[str, dict[str, int]] = {"test": {}, "valid": {}}
    for t, n in counts.items():
        want = {p: overrides.get(p, {}).get(t, max(round(n * shares[p]), min_per_type)) for p in ("test", "valid")}
        for p in ("valid", "test"):                    # give back from valid first
            excess = want["test"] + want["valid"] - (n - min_train)
            if excess > 0 and t not in overrides.get(p, {}):
                want[p] = max(want[p] - excess, 0)
        if want["test"] + want["valid"] > n:
            raise SystemExit(f"type {t}: test {want['test']} + valid {want['valid']} > {n} questions")
        out["test"][t], out["valid"][t] = want["test"], want["valid"]
    return out


def draw(answers: Sequence[Mapping[str, Any]], plan: Mapping[str, Mapping[str, int]], seed: int,
         ) -> dict[str, list[str]]:
    """Question ids per part: each type's ids (sorted, then shuffled with ``seed``) cut by ``plan``."""
    by_type: dict[str, list[str]] = {}
    for a in answers:
        by_type.setdefault(str(a["type"]), []).append(str(a["id"]))
    rng = random.Random(seed)
    parts: dict[str, list[str]] = {p: [] for p in PARTS}
    for t in sorted(by_type):
        ids = sorted(by_type[t])
        rng.shuffle(ids)
        n_test, n_valid = plan["test"].get(t, 0), plan["valid"].get(t, 0)
        parts["test"] += ids[:n_test]
        parts["valid"] += ids[n_test:n_test + n_valid]
        parts["train"] += ids[n_test + n_valid:]
    return {p: sorted(v) for p, v in parts.items()}


def manifest_for(seed: int, source: Path, plan: Mapping[str, Mapping[str, int]],
                 params: Mapping[str, Any]) -> dict[str, Any]:
    """The committed manifest of ``seed``, drawn from ``source`` the first time; a locked manifest with
    other quotas stops the run (pick another seed instead of redrawing a locked one)."""
    path = TYPE_MANIFEST_DIR / f"seed{seed}.json"
    if path.exists():
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest["quotas"] != plan:
            raise SystemExit(f"{path} is locked with other quotas {manifest['quotas']}; use another --seeds value")
        return manifest
    answers = _jsonl(source / "answers.jsonl")
    manifest = {"seed": seed,
                "method": "by question, stratified by answer type; per-type quotas for test and valid, "
                          "the rest is train",
                "params": dict(params), "quotas": {p: dict(q) for p, q in plan.items()},
                "source_questions_sha256": _sha256(source / "questions.jsonl"),
                "source_answers_sha256": _sha256(source / "answers.jsonl"),
                "parts": draw(answers, plan, seed)}
    TYPE_MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    _ = path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return manifest


def materialise(manifest: Mapping[str, Any], source: Path, out: Path, *, force: bool = False) -> dict[str, Any]:
    """Write (or check) the three part folders of one seed; returns their summaries."""
    for name in ("questions", "answers"):
        if _sha256(source / f"{name}.jsonl") != manifest[f"source_{name}_sha256"]:
            raise SystemExit(f"{source}/{name}.jsonl differs from the one seed {manifest['seed']} was drawn from")
    questions = _jsonl(source / "questions.jsonl")
    answers = {a["id"]: a for a in _jsonl(source / "answers.jsonl")}
    ids = [i for part in PARTS for i in manifest["parts"][part]]
    if len(ids) != len(set(ids)) or set(ids) != {q["id"] for q in questions}:
        raise SystemExit(f"seed {manifest['seed']}: parts must cover every question exactly once")
    summaries: dict[str, Any] = {}
    for part in PARTS:
        folder = out / f"seed{manifest['seed']}" / part
        keep = set(manifest["parts"][part])
        qs = [q for q in questions if q["id"] in keep]          # source order
        shops = sorted({str(q["business_id"]) for q in qs})
        summary = {"seed": manifest["seed"], "part": part, "questions": len(qs),
                   "answer_types": dict(sorted(Counter(answers[q["id"]]["type"] for q in qs).items())),
                   "businesses": shops}
        record = folder / "SPLIT.json"
        if record.exists() and not force:
            old = json.loads(record.read_text(encoding="utf-8"))
            now = {"questions_sha256": _sha256(folder / "questions.jsonl"),
                   "answers_sha256": _sha256(folder / "answers.jsonl")}
            if old["questions"] != summary["questions"] or any(old[k] != v for k, v in now.items()):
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
        for biz in shops:
            _ = shutil.copytree(source / "data" / biz, folder / "data" / biz)
        summary |= {"questions_sha256": _sha256(folder / "questions.jsonl"),
                    "answers_sha256": _sha256(folder / "answers.jsonl")}
        _ = record.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _lock(folder)
        summaries[part] = summary
    return summaries


def _type_quota(text: str) -> tuple[str, int]:
    name, sep, n = text.partition("=")
    if not sep or not n.isdigit():
        raise argparse.ArgumentTypeError(f"expected TYPE=N, got {text!r}")
    return name, int(n)


def stats_table(counts: Mapping[str, int], plan: Mapping[str, Mapping[str, int]]) -> str:
    total = sum(counts.values())
    lines = [f"{'type':13} {'all':>5} {'share':>6} {'train':>6} {'valid':>6} {'test':>6}"]
    for t, n in counts.items():
        tv, vv = plan["test"][t], plan["valid"][t]
        lines.append(f"{t:13} {n:5} {n / total:6.1%} {n - tv - vv:6} {vv:6} {tv:6}")
    tt, vt = sum(plan["test"].values()), sum(plan["valid"].values())
    lines.append(f"{'total':13} {total:5} {'':6} {total - tt - vt:6} {vt:6} {tt:6}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> dict[int, Any]:
    parser = argparse.ArgumentParser(description="Frozen train/valid/test splits by question, stratified by type.")
    _ = parser.add_argument("--stats", action="store_true", help="print counts and quotas, write nothing")
    _ = parser.add_argument("--seeds", type=int, nargs="+", default=[42, 43])
    _ = parser.add_argument("--split", type=Path, default=None, help="train split folder (default: auto)")
    _ = parser.add_argument("--out", type=Path, default=TYPE_OUT_DIR)
    _ = parser.add_argument("--test-share", type=float, default=SHARES["test"])
    _ = parser.add_argument("--valid-share", type=float, default=SHARES["valid"])
    _ = parser.add_argument("--min-per-type", type=int, default=MIN_PER_TYPE)
    _ = parser.add_argument("--min-train", type=int, default=MIN_TRAIN)
    _ = parser.add_argument("--test-quota", type=_type_quota, nargs="*", default=[], metavar="TYPE=N")
    _ = parser.add_argument("--valid-quota", type=_type_quota, nargs="*", default=[], metavar="TYPE=N")
    _ = parser.add_argument("--force", action="store_true", help="rebuild part folders (id lists stay locked)")
    args = parser.parse_args(argv)

    source = split_dir(args.split)
    counts = type_counts(_jsonl(source / "answers.jsonl"))
    params = {"test_share": args.test_share, "valid_share": args.valid_share,
              "min_per_type": args.min_per_type, "min_train": args.min_train,
              "test_quota": dict(args.test_quota), "valid_quota": dict(args.valid_quota)}
    plan = quotas(counts, shares={"test": args.test_share, "valid": args.valid_share},
                  min_per_type=args.min_per_type, min_train=args.min_train,
                  overrides={"test": dict(args.test_quota), "valid": dict(args.valid_quota)})
    print(stats_table(counts, plan))
    if args.stats:
        return {}
    done: dict[int, Any] = {}
    for seed in args.seeds:
        done[seed] = materialise(manifest_for(seed, source, plan, params), source, args.out, force=args.force)
        for part, s in done[seed].items():
            print(f"seed {seed} {part:5}: {s['questions']:4} questions, {len(s['businesses']):2} shops, "
                  f"{s['answer_types']}")
    return done


if __name__ == "__main__":
    _ = main()
