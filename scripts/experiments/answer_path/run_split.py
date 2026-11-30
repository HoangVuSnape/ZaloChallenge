"""Run eval_train on one split and print the result (development tool).

Paths come from arguments, not from the script. Give either ``--split`` (a folder holding questions.jsonl and
answers.jsonl), or ``--root`` + ``--seed`` + ``--part`` to take ``<root>/seed<seed>/<part>``, the layout of
``data/derived/splits/by_type``. Give ``--root`` only once, e.g. through the ``DATAMATE_SPLITS`` variable, so
commands stay short.

    python -m scripts.experiments.answer_path.run_split --root data/derived/splits/by_type --seed 42 --part test \\
        --endpoint https://xxxx.ngrok-free.app/v1 --few-shot-pool <few_shot_pool.jsonl> --tag full-test

Runs ``eval_train`` with the given arguments, then prints the score and the questions that were not right
(from ``metrics.json`` and ``stage_report.json`` in the new run folder). ``--dry-run`` only prints the command.
Pass ``--normalized <questions.jsonl>`` to read normalized question text, as ``eval_train`` does.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

from scripts.experiments.answer_path.label_train_queries import ROOT

EVAL_DIR = ROOT / "data" / "derived" / "answer_path_eval"


def _split_dir(args: argparse.Namespace) -> Path:
    if args.split is not None:
        return args.split
    root = args.root or os.environ.get("DATAMATE_SPLITS")
    if not root or args.seed is None or not args.part:
        raise SystemExit("give --split, or --root (or DATAMATE_SPLITS) with --seed and --part")
    return Path(root) / f"seed{args.seed}" / args.part


def _command(args: argparse.Namespace, split: Path) -> list[str]:
    cmd = ["uv", "run", "python", "-m", "scripts.experiments.answer_path.eval_train", "--split", str(split)]
    if args.endpoint:
        cmd += ["--endpoint", args.endpoint]
    if args.few_shot_pool:
        cmd += ["--few-shot-pool", str(args.few_shot_pool)]
    if args.normalized:
        cmd += ["--normalized", str(args.normalized)]
    if args.ids:
        cmd += ["--ids", str(args.ids)]
    if args.tag:
        cmd += ["--tag", args.tag]
    return cmd + list(args.extra)


def _newest_run(before: set[str], tag: str) -> Path | None:
    runs = [p for p in EVAL_DIR.glob(f"*{tag}*") if p.is_dir() and p.name not in before]
    return max(runs, key=lambda p: p.name) if runs else None


def _report(run: Path) -> None:
    metrics_path = run / "metrics.json"
    if not metrics_path.exists():
        print(f"run folder {run} has no metrics.json: the run did not finish")
        return
    m = json.loads(metrics_path.read_text(encoding="utf-8"))["all"]
    print(f"\n{run.name}")
    print(f"  questions {m['questions']}  correct {m['correct']}  wrong {m['wrong']}  "
          f"abstain {m['abstain']}  PA {m['pa']}  answer_rate {m['answer_rate']}")
    stage = json.loads((run / "stage_report.json").read_text(encoding="utf-8"))
    failed: dict[str, Any] = stage["failed_at"]
    for where, entry in failed.items():
        if where == "ok" or not entry["ids"]:
            continue
        print(f"  {where} ({entry['count']}): {', '.join(entry['ids'])}")
    print(f"  folder: {run}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    _ = parser.add_argument("--split", type=Path, help="folder with questions.jsonl and answers.jsonl")
    _ = parser.add_argument("--root", type=Path, help="folder holding seed<N>/<part> (or env DATAMATE_SPLITS)")
    _ = parser.add_argument("--seed", type=int, default=42)
    _ = parser.add_argument("--part", help="train, valid or test")
    _ = parser.add_argument("--endpoint", default=os.environ.get("DATAMATE_ENDPOINT"),
                            help="OpenAI-compatible base URL (default: env DATAMATE_ENDPOINT, else local model)")
    _ = parser.add_argument("--few-shot-pool", type=Path)
    _ = parser.add_argument("--normalized", type=Path)
    _ = parser.add_argument("--ids", type=Path)
    _ = parser.add_argument("--tag", default="", help="suffix of the run folder name")
    _ = parser.add_argument("--dry-run", action="store_true", help="print the command, do not run it")
    _ = parser.add_argument("extra", nargs=argparse.REMAINDER, help="more eval_train arguments after --")
    args = parser.parse_args()
    if args.extra and args.extra[0] == "--":
        args.extra = args.extra[1:]

    split = _split_dir(args)
    if not (split / "questions.jsonl").exists():
        raise SystemExit(f"no questions.jsonl in {split}")
    cmd = _command(args, split)
    print(shlex.join(cmd))
    if args.dry_run:
        return

    before = {p.name for p in EVAL_DIR.glob("*") if p.is_dir()} if EVAL_DIR.exists() else set()
    code = subprocess.run(cmd, cwd=ROOT, check=False).returncode
    run = _newest_run(before, args.tag) if args.tag else None
    if run is None:
        run = max((p for p in EVAL_DIR.glob("*") if p.is_dir() and p.name not in before),
                  key=lambda p: p.name, default=None)
    if run is None:
        print(f"eval_train exited with {code}; no new run folder found", file=sys.stderr)
        raise SystemExit(code or 1)
    _report(run)
    raise SystemExit(code)


if __name__ == "__main__":
    main()
