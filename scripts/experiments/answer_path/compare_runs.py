"""Compare two eval_train runs question by question (development tool).

Both runs must hold the same question ids (``eval_train --ids <file>``), e.g. one reading ``question`` and
one reading ``normalized_question`` (``--normalized``). For every id it lines up the text each run read,
the metric query, the submitted answer, the reference, the points and ``failed_at``; the summary counts
who won each question.

    python -m scripts.experiments.answer_path.compare_runs <run A> <run B>

Writes ``compare.json`` and ``compare.md`` to ``data/derived/answer_path_eval/compare/<A>__vs__<B>/``.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from scripts.experiments.answer_path.label_train_queries import ROOT

OUT_DIR = ROOT / "data" / "derived" / "answer_path_eval" / "compare"


def load_run(run: Path) -> dict[str, dict[str, Any]]:
    traces = run / "traces"
    if not traces.is_dir():
        raise SystemExit(f"{run} has no traces/ (not an eval_train run folder?)")
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(traces.glob("*.json"))}


def _answer(sub: Mapping[str, Any] | None) -> str:
    if not sub:
        return "-"
    if "answer" not in sub:
        return str(sub.get("type"))
    return json.dumps(sub["answer"], ensure_ascii=False)


def _query(trace: Mapping[str, Any]) -> str | None:
    q = (trace.get("steps") or {}).get("metric_query")
    if not isinstance(q, Mapping):
        return None
    return json.dumps({k: v for k, v in q.items() if k != "reasoning"}, ensure_ascii=False, sort_keys=True)


def compare(a: Mapping[str, Mapping[str, Any]], b: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    if set(a) != set(b):
        only_a, only_b = sorted(set(a) - set(b)), sorted(set(b) - set(a))
        raise SystemExit(f"runs hold different ids: only A {only_a[:5]}, only B {only_b[:5]}")
    rows: list[dict[str, Any]] = []
    for qid in sorted(a):
        ta, tb = a[qid], b[qid]
        pa, pb = ta.get("points", 0), tb.get("points", 0)
        rows.append({
            "id": qid, "business_id": ta.get("business_id"), "type": (ta.get("reference") or {}).get("type"),
            "question_a": ta.get("question"), "question_b": tb.get("question"),
            "same_text": ta.get("question") == tb.get("question"),
            "query_a": _query(ta), "query_b": _query(tb), "same_query": _query(ta) == _query(tb),
            "answer_a": _answer(ta.get("submitted")), "answer_b": _answer(tb.get("submitted")),
            "reference": _answer(ta.get("reference")),
            "points_a": pa, "points_b": pb, "failed_at_a": ta.get("failed_at"), "failed_at_b": tb.get("failed_at"),
            "winner": "A" if pa > pb else "B" if pb > pa else "tie",
        })

    def side(key: str) -> dict[str, Any]:
        points = [r[f"points_{key}"] for r in rows]
        return {"score": sum(points), "correct": points.count(1), "wrong": points.count(-1),
                "abstain": points.count(0),
                "failed_at": dict(Counter(r[f"failed_at_{key}"] for r in rows).most_common())}

    summary = {"questions": len(rows), "A": side("a"), "B": side("b"),
               "winner": dict(Counter(r["winner"] for r in rows)),
               "same_text": sum(r["same_text"] for r in rows), "same_query": sum(r["same_query"] for r in rows),
               "by_type": {t: {"A": sum(r["points_a"] for r in rows if r["type"] == t),
                               "B": sum(r["points_b"] for r in rows if r["type"] == t),
                               "n": sum(r["type"] == t for r in rows)}
                           for t in sorted({str(r["type"]) for r in rows})}}
    return {"summary": summary, "rows": rows}


def _cell(text: Any, width: int = 80) -> str:
    s = str(text if text is not None else "-").replace("|", "\\|").replace("\n", " ")
    return s if len(s) <= width else s[: width - 1] + "…"


def markdown(result: Mapping[str, Any], name_a: str, name_b: str) -> str:
    s = result["summary"]
    out = [f"# {name_a} (A) vs {name_b} (B)", "",
           f"{s['questions']} questions; same text {s['same_text']}, same metric query {s['same_query']}.", "",
           "| | score | correct | wrong | abstain |", "|---|---|---|---|---|"]
    for k in ("A", "B"):
        out.append(f"| {k} | {s[k]['score']} | {s[k]['correct']} | {s[k]['wrong']} | {s[k]['abstain']} |")
    out += ["", f"Won: A {s['winner'].get('A', 0)}, B {s['winner'].get('B', 0)}, tie {s['winner'].get('tie', 0)}", "",
            "| type | n | A | B |", "|---|---|---|---|"]
    out += [f"| {t} | {v['n']} | {v['A']} | {v['B']} |" for t, v in s["by_type"].items()]
    out += ["", "| id | type | A text | B text | ref | A | B | A at | B at | query |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for r in result["rows"]:
        out.append(f"| {r['id']} | {r['type']} | {_cell(r['question_a'], 60)} | "
                   f"{'=' if r['same_text'] else _cell(r['question_b'], 60)} | {_cell(r['reference'], 30)} | "
                   f"{_cell(r['answer_a'], 30)} | {_cell(r['answer_b'], 30)} | {r['failed_at_a']} | "
                   f"{r['failed_at_b']} | {'same' if r['same_query'] else 'differs'} |")
    return "\n".join(out) + "\n"


def main(argv: Sequence[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description="Compare two eval_train runs question by question.")
    _ = parser.add_argument("run_a", type=Path)
    _ = parser.add_argument("run_b", type=Path)
    _ = parser.add_argument("--out", type=Path, default=OUT_DIR)
    args = parser.parse_args(argv)
    result = compare(load_run(args.run_a), load_run(args.run_b))
    folder = args.out / f"{args.run_a.name}__vs__{args.run_b.name}"
    folder.mkdir(parents=True, exist_ok=True)
    _ = (folder / "compare.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    text = markdown(result, args.run_a.name, args.run_b.name)
    _ = (folder / "compare.md").write_text(text, encoding="utf-8")
    print(text)
    print(f"-> {folder}")
    return folder


if __name__ == "__main__":
    _ = main()
