"""Label train questions with metric queries that reproduce ``answers.jsonl`` (answer-path ticket 09).

Development tool, never inference. For each train question an API model proposes a few metric queries
(or an absence claim); each runs through ``datamate.query.execute_metric_query`` on the shop's gold, and
only proposals whose answer matches the reference under the ``Evaluation.md`` rules become labels.
Questions with no matching proposal are flagged with a suspected cause (catalog missing, linking
failed, gold suspect): the to-do list for the catalog and gold.

Only the train split is read: the split folder must contain ``answers.jsonl``. Questions of the
holdout businesses are labelled but marked ``holdout`` so few-shot pools (ticket 10) exclude them.

Run from the repo root (the key comes from ``OPENROUTER_API_KEY`` or ``.env``):

    python -m scripts.experiments.answer_path.label_train_queries --limit 20
    python -m scripts.experiments.answer_path.label_train_queries --reuse data/derived/answer_path_labels/<run>

``--reuse`` re-executes the stored proposals of an earlier run without calling the API, so labels can be
refreshed after the catalog or gold changes. Outputs go to ``data/derived/answer_path_labels/<run>/``.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import dataclasses
import datetime as dt
import hashlib
import json
import logging
import os
import re
import subprocess
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "data" / "derived" / "answer_path_labels"
SPLIT_DIRS = (ROOT / "data" / "raw" / "train", ROOT / "data" / "train" / "train")
RESOURCES = ROOT / "src" / "datamate" / "resources" / "semantic"
DEFAULT_MODEL = "anthropic/claude-sonnet-5-5"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Phase 1 evaluation holdout (docs/04_experiments/08_phase_1_evaluation_holdout.md), reused by decision
# for the answer path. That manifest is retired: the Phase 1 generator processed these questions and
# answer-path ticket 16 tuned the walk-in rule on biz_117 data, so this is not a fresh evaluation set.
HOLDOUT = ("biz_104", "biz_113", "biz_116", "biz_117", "biz_120", "biz_129")
HOLDOUT_NOTE = ("Phase 1 holdout reused; retired as fresh evaluation (Phase 1 generator saw all train "
                "questions; answer-path 16 used biz_117 data).")

FLAG_CATALOG, FLAG_LINK, FLAG_GOLD = "catalog_missing", "link_failed", "gold_suspect"
FLAG_PROPOSAL = "proposal_error"     # the API call failed: says nothing about the catalog
LINK_KINDS = frozenset({"entity_not_linked", "ambiguous_entity", "filter_unreachable"})


# ---------------------------------------------------------------------------------------------
# Evaluation.md matching
# ---------------------------------------------------------------------------------------------

_NON_WORD = re.compile(r"[^\w\s]|_")


def normalize_text(value: object) -> str:
    """Evaluation.md string rule: NFC, lowercase, non letter/digit/space -> space, collapse spaces."""
    text = unicodedata.normalize("NFC", str(value)).lower()
    return " ".join(_NON_WORD.sub(" ", text).split())


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _same_number(a: object, b: object) -> bool:
    x, y = _number(a), _number(b)
    return x is not None and y is not None and round(x, 2) == round(y, 2)


def _same_cell(a: object, b: object, aliases: Iterable[str] = ()) -> bool:
    if _number(b) is not None:
        return _same_number(a, b)
    if _number(a) is not None or a is None:
        return False
    return normalize_text(a) in {normalize_text(b), *(normalize_text(x) for x in aliases)}


def _same_table(a: object, b: Mapping[str, Any]) -> bool:
    if not isinstance(a, Mapping) or not isinstance(a.get("rows"), list) or not isinstance(a.get("columns"), list):
        return False
    cols_a = [normalize_text(c) for c in a["columns"]]
    cols_b = [normalize_text(c) for c in b.get("columns", [])]
    if len(cols_a) != len(cols_b):
        return False
    order = ([cols_a.index(c) for c in cols_b] if sorted(cols_a) == sorted(cols_b) else list(range(len(cols_b))))
    rows_a = [[r[i] for i in order] for r in a["rows"] if isinstance(r, list) and len(r) == len(cols_b)]
    rows_b = list(b.get("rows", []))
    if len(rows_a) != len(rows_b):
        return False
    unmatched = list(rows_a)
    for rb in rows_b:
        hit = next((ra for ra in unmatched if all(_same_cell(x, y) for x, y in zip(ra, rb, strict=True))), None)
        if hit is None:
            return False
        unmatched.remove(hit)
    return True


def answer_matches(answer: Mapping[str, Any], reference: Mapping[str, Any]) -> bool:
    """Whether ``answer`` (``{type, answer}``) scores correct against a reference of ``answers.jsonl``."""
    rtype = reference.get("type")
    if answer.get("type") != rtype or rtype == "abstain":
        return False
    if rtype == "unanswerable":
        return True
    got, want = answer.get("answer"), reference.get("answer")
    aliases = [a for a in reference.get("alias") or [] if isinstance(a, str)]
    match rtype:
        case "number" | "percent":
            return _same_number(got, want)
        case "string":
            return isinstance(got, str) and _same_cell(got, want, aliases)
        case "date" | "boolean":
            return got == want and type(got) is type(want)
        case "list":
            return (isinstance(got, list) and isinstance(want, list) and len(got) == len(want)
                    and all(_same_cell(x, y) for x, y in zip(got, want, strict=True)))
        case "table":
            return isinstance(want, Mapping) and _same_table(got, want)
        case _:
            return False


# ---------------------------------------------------------------------------------------------
# Proposals
# ---------------------------------------------------------------------------------------------

class FatalProposalError(RuntimeError):
    """The API refuses every call (bad key, no credit, forbidden model): stop the run."""


class Proposer(Protocol):
    model: str

    def propose(self, prompt: str) -> str:
        """Raw model text holding ``{"candidates": [...]}``."""
        ...


def api_key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY")
    env = ROOT / ".env"
    if not key and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("OPENROUTER_API_KEY="):
                key = line.split("=", 1)[1].strip().strip("\"'")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is not set (environment or .env)")
    return key


@dataclasses.dataclass
class OpenRouterProposer:
    model: str = DEFAULT_MODEL
    temperature: float = 0.0
    timeout_s: float = 120.0
    retries: int = 4

    def propose(self, prompt: str) -> str:
        payload = {"model": self.model, "temperature": self.temperature,
                   "response_format": {"type": "json_object"},
                   "messages": [{"role": "user", "content": prompt}]}
        body = json.dumps(payload).encode()
        for attempt in range(self.retries + 1):
            request = urllib.request.Request(OPENROUTER_URL, data=body, headers={
                "Authorization": f"Bearer {api_key()}", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                    data = json.loads(response.read())
                return str(data["choices"][0]["message"]["content"] or "")
            except urllib.error.HTTPError as err:
                if err.code in (401, 402, 403):
                    raise FatalProposalError(f"HTTP {err.code} {err.reason} for model {self.model}") from err
                if err.code != 429 and err.code < 500:
                    raise RuntimeError(f"HTTP {err.code} {err.reason}") from err
                if attempt == self.retries:
                    raise RuntimeError(f"OpenRouter failed after {attempt + 1} attempts: {err}") from err
                time.sleep(2 ** attempt)
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as err:
                if attempt == self.retries:
                    raise RuntimeError(f"OpenRouter failed after {attempt + 1} attempts: {err}") from err
                time.sleep(2 ** attempt)
        raise AssertionError("unreachable")


def build_prompt(question: str, as_of: dt.date, gold: Any, k: int) -> str:
    """Catalog, entity candidates, absent concepts and the output schema; asks for ``k`` candidates."""
    from datamate.query import answer_schema

    metrics = gold.catalogs.metrics
    available = gold.available_measures()
    dims = gold.available_dimensions()
    candidates = gold.entity_index().candidates(question)
    allowed = {d: sorted({c.value for c in candidates if c.dimension == d}) for d in dims}
    absent = gold.absent_concepts()
    measure_lines = [f"- {n} ({metrics.measures[n].answer.type}): {', '.join(metrics.measures[n].synonyms)}"
                     for n in available]
    dim_lines = [f"- {d}: {', '.join(allowed[d]) or '(không có giá trị khớp câu hỏi; vẫn group_by được)'}"
                 for d in dims]
    schema = answer_schema(available, allowed, absent)
    parts = [
        "Bạn gán nhãn câu hỏi về dữ liệu bán hàng của một cửa hàng thành metric query JSON.",
        f"Hôm nay (as_of_date): {as_of.isoformat()}. Thời gian tương đối tính theo ngày này.",
        "Measure có dữ liệu (tên (kiểu đáp án): cách gọi):", *measure_lines,
        "Dimension và giá trị entity tìm thấy trong câu hỏi (filter chỉ dùng các giá trị này):", *dim_lines,
        "Ý nghĩa output: value (một số), top_k/argmax/argmin (xếp hạng theo group_by), compare (hai kỳ hoặc "
        "hai thành viên: difference, pct_change, ratio, which_higher, is_higher), share_of_total (tỉ trọng "
        "của filter trên tổng), having_count (đếm thành viên đạt ngưỡng; as_share cho tỉ lệ), is_monotonic "
        "(tăng/giảm đều theo time_grain).",
    ]
    if absent:
        parts += ['Shop không ghi các khái niệm sau; câu cần chúng thì đề xuất {"reasoning": "...", '
                  '"output": "unanswerable", "needs": [...]}:', ", ".join(absent)]
    parts += [
        "Mỗi ứng viên phải khớp JSON schema sau:", json.dumps(schema, ensure_ascii=False),
        f"Trả về JSON {{\"candidates\": [...]}} với tối đa {k} ứng viên khác nhau, khả năng đúng cao nhất trước.",
        f"Câu hỏi: {question}",
    ]
    return "\n".join(parts)


def parse_candidates(text: str, k: int) -> list[Any]:
    try:
        decoded = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if match is None:
            return []
        try:
            decoded = json.loads(match.group(0))
        except json.JSONDecodeError:
            return []
    items = decoded.get("candidates") if isinstance(decoded, Mapping) else decoded
    return list(items)[:k] if isinstance(items, list) else []


# ---------------------------------------------------------------------------------------------
# Execution and labels
# ---------------------------------------------------------------------------------------------

def run_candidate(candidate: Any, gold: Any, as_of: dt.date, rulebook: str, calendar: Any) -> dict[str, Any]:
    """``{answer, kind, detail}``: the candidate's answer (``None`` on failure) and the failure kind."""
    from datamate.query import Executed, QueryError, check_absence, execute_metric_query, parse_absence_claim

    try:
        claim = parse_absence_claim(candidate, gold.absent_concepts())
    except QueryError as err:
        return {"answer": None, "kind": err.kind, "detail": err.detail}
    if claim is not None:
        result = check_absence(claim, gold)
    else:
        result = execute_metric_query(candidate, gold, as_of, rulebook, calendar)
    if isinstance(result, Executed):
        return {"answer": {"type": result.answer_type, "answer": result.value}, "kind": None, "detail": None}
    if result.data_absence:
        return {"answer": {"type": "unanswerable"}, "kind": result.kind, "detail": result.detail}
    return {"answer": None, "kind": result.kind, "detail": result.detail}


def flag_reason(outcomes: Sequence[Mapping[str, Any]], reference: Mapping[str, Any]) -> str:
    """Suspected cause when no proposal matched."""
    if any(o["answer"] is not None and o["answer"].get("type") == reference.get("type") for o in outcomes):
        return FLAG_GOLD
    if any(o["kind"] in LINK_KINDS for o in outcomes):
        return FLAG_LINK
    return FLAG_CATALOG


def label_question(question: Mapping[str, Any], reference: Mapping[str, Any], candidates: Sequence[Any],
                   run: Callable[[Any], dict[str, Any]]) -> dict[str, Any]:
    outcomes = [{"query": c, **run(c)} for c in candidates]
    for o in outcomes:
        o["match"] = o["answer"] is not None and answer_matches(o["answer"], reference)
    matched = [o["query"] for o in outcomes if o["match"]]
    record = {"id": question["id"], "business_id": question["business_id"],
              "holdout": question["business_id"] in HOLDOUT, "answer_type": reference.get("type"),
              "labels": matched, "outcomes": outcomes}
    if not matched:
        record["flag"] = flag_reason(outcomes, reference)
    return record


# ---------------------------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------------------------

def split_dir(path: Path | None) -> Path:
    for candidate in ([path] if path else SPLIT_DIRS):
        if candidate is not None and (candidate / "questions.jsonl").exists():
            if not (candidate / "answers.jsonl").exists():
                raise SystemExit(f"{candidate} has no answers.jsonl: only the train split may be labelled")
            return candidate
    raise SystemExit(f"no train split found in {[str(p) for p in SPLIT_DIRS]}")


def _jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _sha(paths: Iterable[Path]) -> str:
    digest = hashlib.sha256()
    for p in paths:
        digest.update(p.read_bytes())
    return digest.hexdigest()


def provenance(model: str, k: int, split: Path, reuse: Path | None) -> dict[str, Any]:
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                                check=False).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "src"], cwd=ROOT, capture_output=True,
                                    text=True, check=False).stdout.strip())
    except OSError:
        commit, dirty = "", True
    return {
        "tool": "scripts/experiments/answer_path/label_train_queries.py",
        "tool_sha256": _sha([Path(__file__)]),
        "created_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "model": model, "candidates_per_question": k, "temperature": 0.0,
        "reused_proposals_from": str(reuse) if reuse else None,
        "catalog_sha256": _sha([RESOURCES / "metrics.yaml", RESOURCES / "vocabulary.yaml", RESOURCES / "gold.yaml"]),
        "git_commit": commit, "src_dirty": dirty,
        "split": str(split.relative_to(ROOT)) if split.is_relative_to(ROOT) else str(split),
        "questions_sha256": _sha([split / "questions.jsonl"]),
        "holdout": list(HOLDOUT), "holdout_note": HOLDOUT_NOTE,
    }


def build_shop(split: Path, biz: str) -> Any:
    import duckdb

    from datamate.ingestion.census import WorkbookCensus
    from datamate.ingestion.readme_parser import load_readme
    from datamate.query import Catalogs, SmeGold
    from datamate.semantic.absence import data_evidence
    from datamate.semantic.binding import bind_sme, load_silver
    from datamate.semantic.gold_builder import build_gold
    from datamate.semantic.gold_cubes import build_cube_sales, build_master_cubes

    catalogs = Catalogs.load()
    assert catalogs.vocabulary is not None
    folder = split / "data" / biz
    tables = WorkbookCensus.ingest_sme(folder)
    con = duckdb.connect()
    loaded = load_silver(con, tables)
    readme = load_readme(folder)
    binding = bind_sme(con, tables, loaded, readme, catalogs.vocabulary, catalogs.gold)
    avail = build_gold(con, binding, catalogs.gold, catalogs.vocabulary)
    build_cube_sales(con, avail, catalogs.metrics)
    build_master_cubes(con, avail)
    return SmeGold(con, avail, catalogs, data_evidence(binding, readme, catalogs.vocabulary))


def summarize(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    def tally(key: str) -> dict[str, dict[str, int]]:
        out: dict[str, Counter[str]] = defaultdict(Counter)
        for r in records:
            out[str(r[key])]["labelled" if r["labels"] else "flagged"] += 1
        return {k: dict(v) for k, v in sorted(out.items())}

    return {"questions": len(records), "labelled": sum(bool(r["labels"]) for r in records),
            "flags": dict(Counter(r["flag"] for r in records if not r["labels"])),
            "by_business": tally("business_id"), "by_answer_type": tally("answer_type")}


def main(argv: Sequence[str] | None = None, proposer: Proposer | None = None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--split", type=Path, help="train split folder (default: data/raw/train)")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("-k", type=int, default=3, help="candidates per question")
    parser.add_argument("--business", nargs="*", help="only these businesses")
    parser.add_argument("--limit", type=int, help="first N questions (after --business)")
    parser.add_argument("--workers", type=int, default=4, help="parallel API calls")
    parser.add_argument("--reuse", type=Path, help="earlier run folder: re-execute its proposals, no API call")
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    args = parser.parse_args(argv)
    logging.disable(logging.CRITICAL)

    from datamate.query import Calendar

    split = split_dir(args.split)
    rulebook = (split / "rulebook.md").read_text(encoding="utf-8")
    calendar = Calendar.from_csv_text((split / "calendar.csv").read_text(encoding="utf-8"))
    refs = {a["id"]: a for a in _jsonl(split / "answers.jsonl")}
    questions = [q for q in _jsonl(split / "questions.jsonl")
                 if not args.business or q["business_id"] in args.business]
    questions = questions[: args.limit] if args.limit else questions

    stored: dict[str, dict[str, Any]] = {}
    model = args.model
    if args.reuse:
        stored = {p["id"]: p for p in _jsonl(args.reuse / "proposals.jsonl")}
        model = json.loads((args.reuse / "provenance.json").read_text(encoding="utf-8"))["model"]
    elif proposer is None:
        proposer = OpenRouterProposer(args.model)
    if proposer is not None:
        model = proposer.model

    run_dir = args.out / f"{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}"
    run_dir.mkdir(parents=True)
    (run_dir / "provenance.json").write_text(
        json.dumps(provenance(model, args.k, split, args.reuse), ensure_ascii=False, indent=2), encoding="utf-8")

    by_biz: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for q in questions:
        by_biz[q["business_id"]].append(q)
    records: list[dict[str, Any]] = []
    with (run_dir / "proposals.jsonl").open("w", encoding="utf-8") as prop_fh, \
         (run_dir / "results.jsonl").open("w", encoding="utf-8") as res_fh:
        for biz, items in sorted(by_biz.items()):
            started = time.perf_counter()
            gold = build_shop(split, biz)

            # Prompts read the shop's DuckDB connection, which is single-threaded: build them here, and
            # parallelise only the API calls.
            prompts = {q["id"]: build_prompt(q["question"], dt.date.fromisoformat(q["as_of_date"]), gold, args.k)
                       for q in items if q["id"] not in stored}

            def propose(q: Mapping[str, Any]) -> dict[str, Any]:
                if q["id"] in stored:
                    return stored[q["id"]]
                assert proposer is not None
                prompt = prompts[q["id"]]
                try:
                    text, error = proposer.propose(prompt), None
                except FatalProposalError:
                    raise
                except Exception as err:  # noqa: BLE001 - one failed call must not stop the run
                    text, error = "", f"{type(err).__name__}: {err}"
                return {"id": q["id"], "model": proposer.model, "prompt": prompt, "response": text, "error": error}

            with concurrent.futures.ThreadPoolExecutor(max(1, args.workers)) as pool:
                proposals = list(pool.map(propose, items))
            for q, proposal in zip(items, proposals, strict=True):
                prop_fh.write(json.dumps(proposal, ensure_ascii=False) + "\n")
                as_of = dt.date.fromisoformat(q["as_of_date"])
                record = label_question(
                    q, refs[q["id"]], parse_candidates(proposal["response"], args.k),
                    lambda c, as_of=as_of: run_candidate(c, gold, as_of, rulebook, calendar))
                record["proposal_error"] = proposal.get("error")
                if record["proposal_error"] and not record["labels"]:
                    record["flag"] = FLAG_PROPOSAL
                records.append(record)
                res_fh.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
            prop_fh.flush()
            res_fh.flush()
            done = sum(bool(r["labels"]) for r in records if r["business_id"] == biz)
            print(f"{biz}: {done}/{len(items)} labelled ({time.perf_counter() - started:.0f}s)", flush=True)

    with (run_dir / "labels.jsonl").open("w", encoding="utf-8") as fh:
        for r in records:
            if r["labels"]:
                fh.write(json.dumps({k: r[k] for k in ("id", "business_id", "holdout", "answer_type", "labels")},
                                    ensure_ascii=False) + "\n")
    with (run_dir / "flags.jsonl").open("w", encoding="utf-8") as fh:
        for r in records:
            if not r["labels"]:
                kinds = Counter(o["kind"] for o in r["outcomes"] if o["kind"])
                fh.write(json.dumps({"id": r["id"], "business_id": r["business_id"], "flag": r["flag"],
                                     "answer_type": r["answer_type"], "failure_kinds": dict(kinds),
                                     "proposal_error": r.get("proposal_error")}, ensure_ascii=False) + "\n")
    summary = summarize(records)
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("questions", "labelled", "flags")}, ensure_ascii=False))
    print(f"run: {run_dir}")
    return run_dir


if __name__ == "__main__":
    main()
