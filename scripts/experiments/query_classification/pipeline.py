"""Pipeline runner for batch query classification over test or train splits.

Supports offline rule-based execution, remote LLM APIs (OpenAI, OpenRouter, vLLM / ngrok),
or hybrid execution with auto-resume and comprehensive summary statistics.

Usage:
    # 1. Rule-based offline fast path on public_test (takes ~1 second, zero cost)
    uv run python -m scripts.experiments.query_classification.pipeline --mode rule

    # 2. LLM API mode on public_test (with API key in .env or OPENAI_API_KEY)
    uv run python -m scripts.experiments.query_classification.pipeline --mode api \\
        --model gpt-4o-mini --concurrency 8

    # 3. Custom endpoint (e.g. teammate hosting vLLM Qwen on Kaggle via ngrok)
    uv run python -m scripts.experiments.query_classification.pipeline --mode api \\
        --endpoint https://xxxx.ngrok-free.app/v1 --model qwen3-8b --api-key-env VLLM_API_KEY
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import logging
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from scripts.experiments.query_classification.llm_classifier import (
    LLMClassifier,
    LLMSettings,
    resolve_api_key,
)
from scripts.experiments.query_classification.rule_classifier import RuleClassifier
from scripts.experiments.query_classification.taxonomy import (
    AnswerType,
    ClassificationResult,
)

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PUBLIC_INPUT = ROOT / "data" / "public_test" / "public_test" / "questions.jsonl"
FALLBACK_PUBLIC_INPUT = ROOT / "data" / "raw" / "public_test" / "questions.jsonl"
TRAIN_INPUT = ROOT / "data" / "train" / "train" / "questions.jsonl"
DEFAULT_OUT_BASE = ROOT / "data" / "derived" / "query_classification"

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s [%(name)s]: %(message)s",
    datefmt="%H:%M:%S",
)
_log = logging.getLogger("scripts.query_classification.pipeline")


def find_default_input() -> Path:
    """Find available input questions file prioritizing public test."""
    if DEFAULT_PUBLIC_INPUT.is_file():
        return DEFAULT_PUBLIC_INPUT
    if FALLBACK_PUBLIC_INPUT.is_file():
        return FALLBACK_PUBLIC_INPUT
    if TRAIN_INPUT.is_file():
        return TRAIN_INPUT
    raise FileNotFoundError("Could not find any questions.jsonl under data/")


def load_existing_results(out_file: Path) -> dict[str, ClassificationResult]:
    """Load already classified records if resuming a run."""
    done: dict[str, ClassificationResult] = {}
    if not out_file.is_file():
        return done
    with out_file.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                q_id = row.get("id")
                if q_id:
                    done[q_id] = row
            except Exception:
                continue
    return done


def write_summary_report(
    summary_path: Path,
    report_md_path: Path,
    stats: dict[str, Any],
    results: list[dict[str, Any]],
) -> None:
    """Writes detailed machine-readable JSON and human-readable Markdown report."""
    summary_path.write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")

    total = stats.get("total_questions", 0)
    type_counts = stats.get("answer_type_distribution", {})
    domain_counts = stats.get("data_domain_distribution", {})
    intent_counts = stats.get("operation_intent_distribution", {})
    grain_counts = stats.get("temporal_grain_distribution", {})

    lines = [
        "# Báo cáo Phân loại Query Test — Zalo AI Challenge 2026 DataMate",
        "",
        f"- **Thời gian chạy:** {stats.get('timestamp_utc')}",
        f"- **Input file:** `{stats.get('input_file')}`",
        f"- **Tổng số câu hỏi:** `{total:,}`",
        f"- **Chế độ phân loại:** `{stats.get('mode')}` (Nguồn: `{stats.get('classifier_source')}`)",
        f"- **Thời gian thực thi:** `{stats.get('elapsed_seconds', 0):.2f} s` ({stats.get('speed_qps', 0):.1f} questions/sec)",
        "",
        "## 1. Phân bổ Loại đáp án (Expected Answer Types)",
        "",
        "| Answer Type | Số lượng | Tỷ lệ (%) | Mẫu đáp án chuẩn (Evaluation.md) |",
        "|---|---|---|---|",
    ]

    for at, cnt in type_counts.items():
        pct = (cnt / total * 100) if total else 0.0
        skeleton_sample = next(
            (r["predicted_answer_skeleton"] for r in results if r["expected_answer_type"] == at),
            "-",
        )
        lines.append(f"| `{at}` | {cnt} | {pct:.1f}% | `{skeleton_sample}` |")

    lines.extend([
        "",
        "## 2. Phân bổ Miền dữ liệu (Data Domains)",
        "",
        "| Domain | Ý nghĩa | Số lượng | Tỷ lệ (%) |",
        "|---|---|---|---|",
    ])

    domain_meaning = {
        "sales": "Bán hàng, doanh thu, đơn hàng, mặt hàng",
        "inventory": "Tồn kho, xuất nhập tồn, kho",
        "debt": "Công nợ khách hàng, trả góp, thu nợ",
        "purchase_cost": "Nhập hàng, nhà cung cấp, giá vốn",
        "customer": "Khách hàng, số lượng khách, quay lại",
        "employee": "Nhân viên, thợ, hoa hồng, ca làm",
        "pricing_discount": "Chính sách giá, chiết khấu, voucher",
        "cashflow": "Thu chi, sổ quỹ",
        "general": "Tổng quan chung",
    }

    for dm, cnt in domain_counts.items():
        pct = (cnt / total * 100) if total else 0.0
        desc = domain_meaning.get(dm, "-")
        lines.append(f"| `{dm}` | {desc} | {cnt} | {pct:.1f}% |")

    lines.extend([
        "",
        "## 3. Phân bổ Ý định truy vấn (Operation Intent)",
        "",
        "| Intent | Số lượng | Tỷ lệ (%) |",
        "|---|---|---|",
    ])

    for it, cnt in intent_counts.items():
        pct = (cnt / total * 100) if total else 0.0
        lines.append(f"| `{it}` | {cnt} | {pct:.1f}% |")

    lines.extend([
        "",
        "## 4. Đặc điểm Thời gian & Rủi ro",
        "",
        f"- **Số câu dùng thời gian tương đối (phụ thuộc `as_of_date`):** `{stats.get('relative_time_count', 0)}` ({stats.get('relative_time_count', 0)/total*100:.1f}%)",
        f"- **Số câu nghi ngờ không trả lời được (`unanswerable` per §7):** `{stats.get('unanswerable_risk_count', 0)}`",
        f"- **Điểm rủi ro trung bình:** `{stats.get('mean_risk_score', 0):.2f}` / 1.00",
        "",
        "### Phân bổ độ chi tiết thời gian (Temporal Grain)",
        "",
        "| Grain | Số lượng | Tỷ lệ (%) |",
        "|---|---|---|",
    ])

    for gr, cnt in grain_counts.items():
        pct = (cnt / total * 100) if total else 0.0
        lines.append(f"| `{gr}` | {cnt} | {pct:.1f}% |")

    report_md_path.write_text("\n".join(lines), encoding="utf-8")


def run_pipeline(
    input_path: Path,
    output_dir: Path,
    mode: str = "rule",
    endpoint: str = "https://api.openai.com/v1",
    model: str = "gpt-4o-mini",
    api_key_override: str | None = None,
    api_key_env: str | None = None,
    concurrency: int = 4,
    limit: int | None = None,
    resume: bool = True,
    verbose: bool = False,
) -> Path:
    """Executes the query classification pipeline."""
    output_dir.mkdir(parents=True, exist_ok=True)
    out_jsonl = output_dir / "classified_questions.jsonl"
    summary_json = output_dir / "summary.json"
    report_md = output_dir / "report.md"

    _log.info("Loading questions from: %s", input_path)
    questions = []
    with input_path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                questions.append(json.loads(line))

    if limit is not None and limit > 0:
        questions = questions[:limit]
        _log.info("Limited to first %d questions", limit)

    total_input = len(questions)
    _log.info("Total questions to process: %d", total_input)

    # Resume handling
    existing_done = load_existing_results(out_jsonl) if resume else {}
    if existing_done:
        _log.info("Resuming: Found %d already processed questions. Skipping them.", len(existing_done))

    # Initialize LLM Classifier if needed
    llm_clf: LLMClassifier | None = None
    if mode in ("api", "hybrid"):
        api_key = resolve_api_key(api_key_override, api_key_env, ROOT)
        if not api_key and "localhost" not in endpoint and "127.0.0.1" not in endpoint:
            _log.warning(
                "No API key found in env or .env! Using mode='rule' fallback unless mock server."
            )
        settings = LLMSettings(
            endpoint=endpoint,
            model=model,
            api_key=api_key,
            timeout_s=60.0,
            retries=3,
            temperature=0.0,
        )
        llm_clf = LLMClassifier(settings)
        _log.info("Initialized LLMClassifier with endpoint=%s, model=%s", endpoint, model)

    def process_one(row: dict[str, Any]) -> dict[str, Any]:
        q_id = row["id"]
        b_id = row.get("business_id", "")
        q_text = row["question"]
        as_of = row.get("as_of_date", "")

        if q_id in existing_done:
            return existing_done[q_id]

        if mode == "rule":
            res = RuleClassifier.classify(q_id, b_id, q_text, as_of)
        elif mode == "api" and llm_clf:
            res = llm_clf.classify(q_id, b_id, q_text, as_of)
        elif mode == "hybrid" and llm_clf:
            # Rule classifier first
            rule_res = RuleClassifier.classify(q_id, b_id, q_text, as_of)
            if rule_res.confidence >= 0.85 and rule_res.risk_score < 0.35:
                res = rule_res
            else:
                # Delegate uncertain or ambiguous questions to LLM
                res = llm_clf.classify(q_id, b_id, q_text, as_of)
        else:
            res = RuleClassifier.classify(q_id, b_id, q_text, as_of)

        return res.to_dict()

    started_time = time.perf_counter()
    results: list[dict[str, Any]] = list(existing_done.values())
    unprocessed = [q for q in questions if q["id"] not in existing_done]

    # Open output in append mode for streaming persistence
    with out_jsonl.open("a" if resume else "w", encoding="utf-8") as out_fh:
        if concurrency <= 1 or mode == "rule":
            for idx, q_row in enumerate(unprocessed):
                rec = process_one(q_row)
                results.append(rec)
                out_fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out_fh.flush()

                if verbose or (idx + 1) % 100 == 0 or (idx + 1) == len(unprocessed):
                    _log.info(
                        "Processed [%d/%d] (%s -> type=%s, domain=%s)",
                        len(results),
                        total_input,
                        rec["id"],
                        rec["expected_answer_type"],
                        rec["data_domain"],
                    )
        else:
            # Parallel worker pool for fast API throughput
            _log.info("Dispatching %d questions across %d threads...", len(unprocessed), concurrency)
            with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
                future_to_qid = {executor.submit(process_one, q): q["id"] for q in unprocessed}
                for idx, future in enumerate(concurrent.futures.as_completed(future_to_qid)):
                    rec = future.result()
                    results.append(rec)
                    out_fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    out_fh.flush()

                    if verbose or (idx + 1) % 50 == 0 or (idx + 1) == len(unprocessed):
                        _log.info(
                            "Completed [%d/%d] (%s -> type=%s)",
                            len(results),
                            total_input,
                            rec["id"],
                            rec["expected_answer_type"],
                        )

    elapsed_s = time.perf_counter() - started_time
    speed = len(results) / elapsed_s if elapsed_s > 0 else 0

    # Aggregate Statistics
    type_counter = Counter(r["expected_answer_type"] for r in results)
    domain_counter = Counter(r["data_domain"] for r in results)
    intent_counter = Counter(r["operation_intent"] for r in results)
    grain_counter = Counter(r["temporal_grain"] for r in results)
    relative_count = sum(1 for r in results if r.get("is_relative_time"))
    unanswerable_count = sum(1 for r in results if r.get("is_likely_unanswerable"))
    mean_risk = sum(r.get("risk_score", 0.0) for r in results) / len(results) if results else 0.0

    stats = {
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "input_file": str(input_path),
        "output_file": str(out_jsonl),
        "total_questions": len(results),
        "mode": mode,
        "classifier_source": f"api:{model}" if mode == "api" else mode,
        "elapsed_seconds": round(elapsed_s, 2),
        "speed_qps": round(speed, 2),
        "answer_type_distribution": dict(type_counter.most_common()),
        "data_domain_distribution": dict(domain_counter.most_common()),
        "operation_intent_distribution": dict(intent_counter.most_common()),
        "temporal_grain_distribution": dict(grain_counter.most_common()),
        "relative_time_count": relative_count,
        "unanswerable_risk_count": unanswerable_count,
        "mean_risk_score": round(mean_risk, 3),
    }

    write_summary_report(summary_json, report_md, stats, results)
    _log.info("Classification pipeline completed successfully!")
    _log.info("Results saved to: %s", out_jsonl)
    _log.info("Summary report saved to: %s", report_md)

    return out_jsonl


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Classify test questions into answer types, data domains, and skeletons for DataMate."
    )
    parser.add_argument("--input", "-i", type=Path, default=None, help="Input questions.jsonl path")
    parser.add_argument("--output-dir", "-o", type=Path, default=None, help="Output directory")
    parser.add_argument(
        "--mode", "-m", choices=["rule", "api", "hybrid"], default="rule",
        help="Classification mode: rule (offline), api (LLM API), hybrid (rule + LLM for low confidence)"
    )
    parser.add_argument("--endpoint", default="https://api.openai.com/v1", help="OpenAI-compatible API endpoint")
    parser.add_argument("--model", default="gpt-4o-mini", help="Model name (e.g. gpt-4o-mini, qwen3-8b, claude-3.5-haiku)")
    parser.add_argument("--api-key", default=None, help="Direct API key override")
    parser.add_argument("--api-key-env", default=None, help="Environment variable name for API key")
    parser.add_argument("--concurrency", "-c", type=int, default=4, help="Parallel API request threads")
    parser.add_argument("--limit", "-n", type=int, default=None, help="Limit number of questions to process")
    parser.add_argument("--no-resume", action="store_true", help="Do not resume from existing output")
    parser.add_argument("--verbose", "-v", action="store_true", help="Print each question result")

    args = parser.parse_args()

    input_file = args.input or find_default_input()
    if not input_file.is_file():
        _log.error("Input file not found: %s", input_file)
        sys.exit(1)

    if args.output_dir:
        out_dir = args.output_dir
    else:
        timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        split_tag = "public_test" if "public_test" in str(input_file).lower() else "train"
        out_dir = DEFAULT_OUT_BASE / f"{timestamp}_{split_tag}_{args.mode}"

    run_pipeline(
        input_path=input_file,
        output_dir=out_dir,
        mode=args.mode,
        endpoint=args.endpoint,
        model=args.model,
        api_key_override=args.api_key,
        api_key_env=args.api_key_env,
        concurrency=args.concurrency,
        limit=args.limit,
        resume=not args.no_resume,
        verbose=args.verbose,
    )


if __name__ == "__main__":
    main()
