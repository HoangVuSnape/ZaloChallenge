"""Run the invariant gate (ADR 0003, gold-cleaning 05) on local splits; optionally rewrite the baseline.

Development-only. Usage (from the repo root)::

    python -m scripts.experiments.business_data.invariant_gate                  # report
    python -m scripts.experiments.business_data.invariant_gate --update-baseline

Report: ``data/derived/invariant_gate/<run>/gate.json``. Baseline (counts only, no data):
``tests/fixtures/invariant_gate_baseline.json``; ``tests/test_invariant_gate.py`` fails when a
count rises above it. Lower the baseline whenever a fix lowers a count.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from datamate.semantic.gold import load_gold
from datamate.semantic.metadata import load_vocabulary
from datamate.testing.gate import gate_split, regressions

ROOT = Path(__file__).resolve().parents[3]
BASELINE = ROOT / "tests" / "fixtures" / "invariant_gate_baseline.json"


def split_dirs() -> list[Path]:
    found = []
    for split in ("train", "public_test"):
        for cand in (ROOT / "data" / "raw" / split / "data", ROOT / "data" / split / split / "data",
                     ROOT / "data" / split / "data"):
            if cand.is_dir():
                found.append(cand)
                break
    return found


def main() -> None:
    ap = argparse.ArgumentParser()
    _ = ap.add_argument("--update-baseline", action="store_true")
    _ = ap.add_argument("--run", default=dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    args = ap.parse_args()
    vocab = load_vocabulary()
    gold = load_gold(vocab)
    results = [r for d in split_dirs() for r in gate_split(d, vocab, gold)]
    out = ROOT / "data" / "derived" / "invariant_gate" / args.run
    out.mkdir(parents=True, exist_ok=True)
    _ = (out / "gate.json").write_text(json.dumps([r.to_dict() for r in results], ensure_ascii=False, indent=1,
                                                  default=str), encoding="utf-8")
    for r in results:
        bad = {k: v for k, v in r.counts.items() if v}
        print(r.sme, bad or "ok", {k: r.detail.get(k) for k in ("gold_lines", "expected_lines")} if bad else "")
    baseline = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else {}
    print("regressions vs baseline:", regressions(results, baseline) or "none")
    if args.update_baseline:
        data = {r.sme: {k: v for k, v in r.counts.items() if v} for r in results}
        _ = BASELINE.write_text(json.dumps({k: v for k, v in data.items() if v}, indent=1, sort_keys=True) + "\n",
                                encoding="utf-8")
        print("wrote", BASELINE)
    print("wrote", out)


if __name__ == "__main__":
    main()
