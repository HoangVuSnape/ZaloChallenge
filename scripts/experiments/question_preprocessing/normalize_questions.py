"""Normalize development questions using an LLM endpoint (local or cloud), never at inference.

Run from the repository root:
  uv run scripts/experiments/question_preprocessing/normalize_questions.py \
    --mode sequential --model cx/gpt-6-luna --limit 50 --concurrency 5

Each question is sent as an independent API request. `concurrency` controls how many
requests run in parallel. Each LLM call receives exactly one question and returns exactly
one normalized string — no batch mapping, no ID tracking in the model response.

Configuration files (same directory as this script):
  models.yml             — model aliases and global defaults (concurrency, timeout, retries)
  models_normalizer.json — ordered fallback list (used with --fallback)
  system_prompt.txt      — system prompt sent to the model

The pinned train dataset is mandatory. The model cannot consult source evidence.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
import datetime as dt
import fcntl
import hashlib
import http.client
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
from typing import Any
import urllib.error
import urllib.request
import uuid
import yaml

from langchain_core.exceptions import OutputParserException
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from langsmith import tracing_context
from pydantic import BaseModel, ConfigDict

try:
    from .models_config import (
        MODELS_YAML_FILE,
        get_global_defaults,
        list_available_models,
        load_models_config,
        resolve_model_id,
    )
except (ImportError, ValueError):
    from models_config import (  # type: ignore
        MODELS_YAML_FILE,
        get_global_defaults,
        list_available_models,
        load_models_config,
        resolve_model_id,
    )

ROOT = Path(__file__).resolve().parents[3]
TRAIN = ROOT / "data/raw/train/questions.jsonl"
OUTPUT = ROOT / "data/derived/reference_questions"
TRAIN_SHA256 = "b258ebd978a6d51b3b0b431b26926f958e56522beeb7da2984fea8333e21cec1"

DEFAULT_MODELS_FILE = Path(__file__).with_name("models_normalizer.json")
SYSTEM_PROMPT_FILE = Path(__file__).with_name("system_prompt.txt")
DEFAULT_BASE_URL = os.environ.get("CUSTOM_ENDPOINT_URL", os.environ.get("OPENAI_BASE_URL", os.environ.get("OMNIROUTE_URL", "http://localhost:20128/v1")))


PROMPT_TEXT = (
    "BUSINESS CONTEXT (README.md for {business_id}):\n"
    "\"\"\"\n"
    "{business_readme}\n"
    "\"\"\"\n\n"
    "GUARDRAILS FOR BUSINESS CONTEXT:\n"
    "1. The business context above is strictly for domain entity recognition (product names, brand names, product codes, unit conversion terms, business-specific concepts).\n"
    "2. DO NOT use cutoff dates, historical dates, or business calculation rules from the context to alter relative time expressions (such as 'hôm nay', 'tháng này', 'tuần này', 'năm nay', 'hôm qua'...) or to answer/compute the question.\n"
    "3. Preserve the exact intent and relative time of the user's question.\n\n"
    "Câu hỏi cần chuẩn hóa:\n"
    "{question}"
)

_README_CACHE: dict[str, str] = {}


def get_business_readme(business_id: str) -> str:
    """Load business README.md into memory cache (read each business file once)."""
    if business_id in _README_CACHE:
        return _README_CACHE[business_id]
    candidates = [
        ROOT / "data/raw/train/data" / business_id / "README.md",
        ROOT / "data/raw/public_test/data" / business_id / "README.md",
        Path("/data/data") / business_id / "README.md",
        Path("/data") / business_id / "README.md",
    ]
    for cand in candidates:
        if cand.is_file():
            content = cand.read_text(encoding="utf-8").strip()
            _README_CACHE[business_id] = content
            return content
    fallback = f"No README.md found for business {business_id}."
    _README_CACHE[business_id] = fallback
    return fallback


def _load_models(path: Path) -> tuple[str, ...]:
    """Read an ordered list of model identifiers from *path*."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("fallback_order"), list):
        raise ValueError(f"models file must be a JSON object with a 'fallback_order' array: {path}")
    entries: list[Any] = data["fallback_order"]
    if not entries:
        raise ValueError(f"'fallback_order' is empty in {path}")
    bad = [
        e for e in entries
        if not isinstance(e, dict)
        or not isinstance(e.get("provider"), str) or not e["provider"]
        or not isinstance(e.get("id"), str) or not e["id"].strip()
    ]
    if bad:
        raise ValueError(f"invalid entries in {path}: {bad}")
    return tuple(e["id"].strip() for e in entries)


DEFAULT_MODELS: tuple[str, ...] = _load_models(DEFAULT_MODELS_FILE)
SYSTEM: str = SYSTEM_PROMPT_FILE.read_text(encoding="utf-8").rstrip("\n")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        return None


class UnresolvedSpan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    start: int
    end: int
    reason: str


class NormalizationProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    proposed_text: str | None
    alternatives: list[str]
    unresolved: list[UnresolvedSpan]


def load_questions(businesses: list[str] | None, limit: int | None) -> list[dict[str, str]]:
    if businesses is not None:
        if not businesses or len(set(businesses)) != len(businesses):
            raise ValueError("select unique development businesses")
        if any(not re.fullmatch(r"biz_\d+", b) for b in businesses):
            raise ValueError("invalid business identifier")
    data = TRAIN.read_bytes()
    if hashlib.sha256(data).hexdigest() != TRAIN_SHA256:
        raise ValueError("pinned train questions sha256 mismatch")
    selected = []
    seen: set[str] = set()
    for line in data.splitlines():
        if limit is not None and len(selected) >= limit:
            break
        row = json.loads(line)
        business_id = row["business_id"]
        if businesses is None or business_id in businesses:
            question_id = row["id"]
            if question_id in seen:
                raise ValueError("duplicate question identifier in train data")
            seen.add(question_id)
            selected.append({
                "id": question_id,
                "business_id": business_id,
                "raw_text": row["question"],
                "as_of_date": row["as_of_date"],
            })
    return selected


def sample_questions(questions: list[dict[str, str]], sample_size: int | None,
                     sample_seed: int | None) -> list[dict[str, str]]:
    if sample_size is None:
        return questions
    if sample_size > len(questions):
        raise ValueError("sample size exceeds selected questions")
    import random
    indices = sorted(random.Random(sample_seed).sample(range(len(questions)), sample_size))
    return [questions[i] for i in indices]


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key {key!r}")
        obj[key] = value
    return obj


def validate_proposal(proposal: dict[str, Any], raw_text: str) -> dict[str, Any]:
    text = proposal.get("proposed_text")
    alts = proposal.get("alternatives", [])
    unresolved = proposal.get("unresolved", [])
    if text is None and not unresolved:
        raise ValueError("unresolved span required when proposed text is null")
    for item in unresolved:
        if not isinstance(item, dict):
            raise ValueError("unresolved item must be an object")
        if not item.get("reason", "").strip():
            raise ValueError("unresolved reason cannot be empty")
    return {"proposed_text": text, "alternatives": alts, "unresolved": unresolved}


def clean_json_text(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:].strip()
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:].strip()
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3].strip()
    return cleaned


def parse_single_response(raw: bytes) -> tuple[str | None, str]:
    """Parse a single-question LLM response. Returns (normalized_text_or_None, actual_model)."""
    response = json.loads(raw)
    if "error" in response:
        error_val = response["error"]
        msg = error_val.get("message", "generation error") if isinstance(error_val, dict) else str(error_val)
        raise ValueError(f"Endpoint provider error: {msg}")
    choices = response.get("choices")
    if not isinstance(choices, list) or len(choices) != 1:
        raise ValueError("Endpoint response must contain exactly one choice")
    choice = choices[0]
    message = choice.get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise ValueError("generation missing completed assistant message")
    actual_model = response.get("model") or "custom/model"
    content = message.get("content")
    if not isinstance(content, str):
        raise ValueError("generation content must be a string")
    text = clean_json_text(content)
    # Accept a JSON string (quoted) or plain text
    if text.startswith('"') and text.endswith('"'):
        try:
            text = json.loads(text)
        except Exception:
            pass
    # null / None response means model could not resolve ambiguity
    if text.lower() in ("null", "none", ""):
        return None, actual_model
    return text, actual_model


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode_json(value: Any, sort_keys: bool = True) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=sort_keys) + "\n").encode("utf-8")


def sync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_artifact(path: Path, data: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(path.parent)


def atomic_write(path: Path, data: bytes) -> None:
    temp_path = path.with_name(f"{path.name}.tmp-{uuid.uuid4().hex}")
    write_artifact(temp_path, data)
    temp_path.replace(path)
    sync_directory(path.parent)


def inside_derived(path: Path) -> bool:
    try:
        resolved = path.resolve(strict=False)
        resolved_derived = (ROOT / "data/derived").resolve(strict=False)
        return resolved.is_relative_to(resolved_derived)
    except ValueError:
        return False


def checked_run(run: Path) -> Path:
    if run.is_symlink() or not inside_derived(run) or not run.is_dir():
        raise ValueError("run must be a direct directory inside data/derived")
    return run


def valid_output_file(name: str) -> bool:
    return bool(name and re.fullmatch(r"[a-zA-Z0-9._-]+\.jsonl", name) and name != "records.jsonl")


@contextmanager
def locked_run(run: Path):
    lock_path = run / ".lock"
    descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("run is already locked by another process") from exc
        yield
    finally:
        os.close(descriptor)


def build_config(mode: str, businesses: list[str] | None, limit: int | None,
                 models: list[str], questions: list[dict[str, str]], sample_size: int | None,
                 sample_seed: int | None, output_file: str, base_url: str) -> dict[str, Any]:
    return {
        "version": 4, "agent": "LangChain/CustomEndpoint", "base_url": base_url,
        "mode": mode, "businesses": businesses, "limit": limit,
        "models": models, "temperature": 0, "sample_size": sample_size, "sample_seed": sample_seed,
        "output_file": output_file,
        "train_sha256": digest(TRAIN.read_bytes()),
        "system_sha256": digest(SYSTEM.encode("utf-8")),
        "prompt_sha256": digest(PROMPT_TEXT.encode("utf-8")),
        "implementation_sha256": digest(Path(__file__).read_bytes()),
        "selection_sha256": digest(encode_json(questions)),
        "libraries": {"langchain-core": version("langchain-core"), "pydantic": version("pydantic")},
    }


def load_run(run: Path) -> tuple[dict[str, Any], list[dict[str, str]]]:
    metadata = json.loads((run / "run.json").read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    config = metadata.get("config")
    if not isinstance(config, dict) or config.get("version") != 4:
        raise ValueError("legacy or incompatible run configuration")
    if metadata.get("config_sha256") != digest(encode_json(config)):
        raise ValueError("run configuration fingerprint mismatch")
    mode, businesses, limit, models = (config[k] for k in ("mode", "businesses", "limit", "models"))
    sample_size, sample_seed, output_file = (config[k] for k in ("sample_size", "sample_seed", "output_file"))
    base_url = config.get("base_url", DEFAULT_BASE_URL)
    if mode not in ("business", "sequential") or (mode == "sequential") != (businesses is None):
        raise ValueError("invalid stored selection")
    if not isinstance(models, list) or not models or any(not valid_model(m) for m in models):
        raise ValueError("invalid stored model selection")
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("invalid stored limit")
    if ((sample_size is None) != (sample_seed is None)
            or (sample_size is not None and (type(sample_size) is not int or sample_size < 1
                                             or type(sample_seed) is not int or limit is not None))
            or not valid_output_file(output_file)):
        raise ValueError("invalid stored sampling or output configuration")
    questions = sample_questions(load_questions(businesses, limit), sample_size, sample_seed)
    if config != build_config(mode, businesses, limit, models, questions, sample_size, sample_seed, output_file, base_url):
        raise ValueError("input, prompt or configuration changed since run creation")
    if metadata.get("run_id") != run.name or metadata.get("question_count") != len(questions):
        raise ValueError("run identity or question count mismatch")
    if (run / "system.txt").read_text(encoding="utf-8") != SYSTEM:
        raise ValueError("stored system prompt changed")
    return metadata, questions


def valid_model(model: Any) -> bool:
    return isinstance(model, str) and bool(model.strip())


def committed_records(run: Path, metadata: dict[str, Any], questions: list[dict[str, str]],
                      repair: bool) -> list[dict[str, Any]]:
    path = run / "records.jsonl"
    if not path.is_file():
        return []
    data = path.read_bytes()
    end = data.rfind(b"\n") + 1
    if end != len(data) and repair:
        with path.open("r+b") as stream:
            stream.truncate(end)
            stream.flush()
            os.fsync(stream.fileno())
    records = []
    seen_ids: set[str] = set()
    for line in data[:end].splitlines():
        line_str = line.strip()
        if not line_str:
            continue
        record = json.loads(line_str)
        qid = record.get("id")
        if not qid or qid in seen_ids:
            continue
        seen_ids.add(qid)
        records.append(record)

    records_by_id = {r["id"]: r for r in records}
    ordered = [records_by_id[q["id"]] for q in questions if q["id"] in records_by_id]
    return ordered


def comparison_bytes(records: list[dict[str, Any]]) -> bytes:
    return b"".join(encode_json({
        "id": r["id"],
        "business_id": r["business_id"],
        "question": r["raw_text"],
        "normalized_question": r["proposed_text"],
        "as_of_date": r["as_of_date"],
    }, sort_keys=False) for r in records)


def update_progress(run: Path, metadata: dict[str, Any], records: list[dict[str, Any]]) -> None:
    atomic_write(run / metadata["config"]["output_file"], comparison_bytes(records))
    metadata["completed"] = len(records)
    metadata["total"] = metadata["question_count"]
    metadata["status"] = "complete" if len(records) == metadata["question_count"] else "incomplete"
    atomic_write(run / "run.json", encode_json(metadata))


class NormalizationManager:
    def __init__(
        self,
        run: Path,
        metadata: dict[str, Any],
        questions: list[dict[str, str]],
        records: list[dict[str, Any]],
        concurrency: int = 5,
        timeout: int = 120,
        max_retries: int = 5,
        batch_limit: int | None = None,
    ):
        self.run = run
        self.metadata = metadata
        self.questions = questions
        self.records_by_id: dict[str, dict[str, Any]] = {r["id"]: r for r in records}
        self.concurrency = max(1, concurrency)
        self.timeout = timeout
        self.max_retries = max_retries
        self.batch_limit = batch_limit

        self.models = metadata["config"]["models"]
        self.base_url = metadata["config"].get("base_url", DEFAULT_BASE_URL).rstrip("/")
        self.api_key = (
            os.environ.get("CUSTOM_API_KEY")
            or os.environ.get("OPENAI_API_KEY")
            or os.environ.get("OMNIROUTE_API_KEY", "")
        )
        self.output_file = self.run / metadata["config"]["output_file"]
        self.records_file = self.run / "records.jsonl"
        self.run_json_file = self.run / "run.json"

        self.lock = threading.Lock()
        self.total_count = len(questions)
        self.initial_completed = len(self.records_by_id)
        self.start_time = time.time()

    def call_llm_single(self, item: dict[str, Any]) -> tuple[dict[str, Any], str, str]:
        """Send a single question to the LLM and return (result, actual_model, requested_model).

        The model receives one question and must return one normalized string. All metadata
        (id, business_id, as_of_date, raw_text) is attached by Python — the model never sees
        or reproduces any identifier.
        """
        biz_id = item["business_id"]
        business_readme = get_business_readme(biz_id)

        user_content = (
            f"BUSINESS CONTEXT (README.md for {biz_id}):\n"
            '"""\n'
            f"{business_readme}\n"
            '"""\n\n'
            "GUARDRAILS FOR BUSINESS CONTEXT:\n"
            "1. The business context above is strictly for domain entity recognition (product names, brand names, product codes, unit conversion terms, business-specific concepts).\n"
            "2. DO NOT use cutoff dates, historical dates, or business calculation rules from the context to alter relative time expressions (such as 'hôm nay', 'tháng này', 'tuần này', 'năm nay', 'hôm qua'...) or to answer/compute the question.\n"
            "3. Preserve the exact intent and relative time of the user's question.\n\n"
            f"Câu hỏi cần chuẩn hóa:\n{item['raw_text']}"
        )

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        last_error: Exception | None = None
        for model in self.models:
            for attempt in range(1, self.max_retries + 1):
                try:
                    payload = {
                        "model": model,
                        "messages": [
                            {"role": "system", "content": SYSTEM},
                            {"role": "user", "content": user_content},
                        ],
                        "temperature": 0,
                        "stream": False,
                    }
                    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                    req = urllib.request.Request(
                        f"{self.base_url}/chat/completions", data=body, headers=headers, method="POST"
                    )
                    with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                        raw_bytes = resp.read()

                    normalized_text, actual_model = parse_single_response(raw_bytes)
                    proposal = {
                        "proposed_text": normalized_text,
                        "alternatives": [],
                        "unresolved": [] if normalized_text is not None else [
                            {"start": 0, "end": len(item["raw_text"]), "reason": "unresolved by model"}
                        ],
                    }
                    result = {"question": item, "proposal": proposal}
                    return result, actual_model, model

                except Exception as exc:
                    last_error = exc
                    wait_time = min(2 ** attempt * 2, 30)
                    print(
                        f"[WARN] Question {item['id']} model {model} (attempt {attempt}/{self.max_retries}): {exc}. "
                        f"Retrying in {wait_time}s...",
                        file=sys.stderr,
                        flush=True,
                    )
                    time.sleep(wait_time)

        raise RuntimeError(f"Exhausted all retries and models for {item['id']}: {last_error}")

    def commit_result(self, result: dict[str, Any], actual_model: str, requested_model: str) -> None:
        q = result["question"]
        prop = result["proposal"]
        record = {
            **q,
            **prop,
            "generation": {
                "agent": "LangChain/CustomEndpoint",
                "model": actual_model,
                "requested_model": requested_model,
                "run_id": self.run.name,
                "date": self.metadata["date"],
            },
            "review": {"status": "unreviewed", "reviewer": None, "reviewed_at": None, "notes": None},
            "independent_review": None,
        }

        with self.lock:
            self.records_by_id[q["id"]] = record

            completed_records = [
                self.records_by_id[q["id"]]
                for q in self.questions
                if q["id"] in self.records_by_id
            ]

            atomic_write(self.records_file, b"".join(encode_json(r) for r in completed_records))
            atomic_write(self.output_file, comparison_bytes(completed_records))

            self.metadata["completed"] = len(completed_records)
            self.metadata["total"] = self.total_count
            self.metadata["status"] = "complete" if len(completed_records) == self.total_count else "incomplete"
            atomic_write(self.run_json_file, encode_json(self.metadata))

            completed_count = len(completed_records)
            new_processed = completed_count - self.initial_completed
            elapsed = time.time() - self.start_time
            avg_sec = (elapsed / new_processed) if new_processed > 0 else 0
            throughput = (new_processed / elapsed * 60) if elapsed > 0 else 0
            pct = (completed_count / self.total_count * 100) if self.total_count > 0 else 0

            print(
                f"[INFO] Progress: {completed_count}/{self.total_count} ({pct:.1f}%) | "
                f"Speed: {avg_sec:.2f}s/q ({throughput:.1f} q/min)",
                flush=True,
            )

    def run_processing(self) -> None:
        pending = [q for q in self.questions if q["id"] not in self.records_by_id]
        if not pending:
            print(f"{self.run}: complete {len(self.records_by_id)}/{len(self.questions)}")
            return

        if self.records_by_id:
            print(f"[RESUME] Resuming from existing run state in {self.run}.")
            print(f"[RESUME] Already normalized: {len(self.records_by_id)}/{len(self.questions)} questions.")
            print(f"[RESUME] Remaining to process: {len(pending)} questions.")
        else:
            print(f"[INFO] Starting normalization run in {self.run}.")
            print(
                f"[INFO] Total: {len(pending)} questions | Concurrency: {self.concurrency} | "
                f"Models: {self.models}"
            )

        if self.batch_limit is not None and self.batch_limit > 0:
            pending = pending[:self.batch_limit]
            print(f"[INFO] Batch limit set: will process {len(pending)} questions in this invocation.")

        with ThreadPoolExecutor(max_workers=self.concurrency) as executor:
            future_to_item = {
                executor.submit(self.call_llm_single, item): item
                for item in pending
            }

            for future in as_completed(future_to_item):
                item = future_to_item[future]
                try:
                    result, actual_m, used_m = future.result()
                    self.commit_result(result, actual_m, used_m)
                except Exception as exc:
                    print(
                        f"[ERROR] Question {item['id']} ({item['business_id']}) failed: {exc}",
                        file=sys.stderr,
                        flush=True,
                    )

        if len(self.records_by_id) == len(self.questions):
            print(f"{self.run}: complete {len(self.records_by_id)}/{len(self.questions)}")
        else:
            print(
                f"{self.run}: paused {len(self.records_by_id)}/{len(self.questions)}; "
                "review, then run with --resume to continue"
            )


def generate(run: Path, metadata: dict[str, Any], questions: list[dict[str, str]],
             records: list[dict[str, Any]], batch_limit: int | None = None,
             concurrency: int = 5, timeout: int = 120,
             retries: int = 5) -> None:
    manager = NormalizationManager(
        run=run,
        metadata=metadata,
        questions=questions,
        records=records,
        concurrency=concurrency,
        timeout=timeout,
        max_retries=retries,
        batch_limit=batch_limit,
    )
    manager.run_processing()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    selectors = parser.add_mutually_exclusive_group()
    selectors.add_argument("--model", help="model alias from models.yml (e.g. gpt-6-luna) or full model ID")
    selectors.add_argument("--models", nargs="+", help="ordered model fallback list or aliases")
    selectors.add_argument("--fallback", action="store_true",
                           help="use models_normalizer.json default fallback list: " + ", ".join(DEFAULT_MODELS))
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--resume", type=Path, metavar="RUN_DIR")
    actions.add_argument("--status", type=Path, metavar="RUN_DIR")
    parser.add_argument("--list-models", action="store_true",
                        help="list configured models from models.yml and exit")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL,
                        help=f"OpenAI-compatible v1 endpoint base URL (default: {DEFAULT_BASE_URL})")
    parser.add_argument("--mode", choices=("sequential", "business"))
    parser.add_argument("--businesses", nargs="+")
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument("--limit", type=int, help="Process the first N selected questions")
    subset.add_argument("--sample", type=int, help="Sample N selected questions reproducibly")
    parser.add_argument("--seed", type=int, help="Sample seed (default: 0)")
    parser.add_argument("--output-file", help="Comparison JSONL filename within the run directory")
    parser.add_argument("--batch", type=int, help="Stop after N new records in this invocation; continue later with --resume")
    parser.add_argument("--concurrency", type=int, default=None,
                        help="Number of parallel requests (one per question); default from models.yml or 5")
    parser.add_argument("--timeout", type=int, default=None,
                        help="Request timeout in seconds (default from models.yml defaults or 120)")
    parser.add_argument("--retries", type=int, default=None,
                        help="Maximum retry attempts per question (default from models.yml defaults or 5)")
    args = parser.parse_args()

    if args.list_models:
        list_available_models()
        return

    global_defaults = get_global_defaults()
    concurrency = args.concurrency if args.concurrency is not None else global_defaults.get("concurrency", 5)
    timeout = args.timeout if args.timeout is not None else global_defaults.get("timeout", 120)
    retries = args.retries if args.retries is not None else global_defaults.get("retries", 5)

    if args.resume or args.status:
        if any((args.model, args.models, args.fallback, args.mode, args.businesses,
                args.limit is not None, args.sample is not None, args.seed is not None, args.output_file)):
            parser.error("--resume and --status do not accept configuration flags")
        if args.batch is not None and (args.batch < 1 or args.status):
            parser.error("--batch must be positive and applies only to a start or --resume")
        run = checked_run(args.resume or args.status)
        with locked_run(run):
            metadata, questions = load_run(run)
            records = committed_records(run, metadata, questions, repair=bool(args.resume))
            if args.status:
                state = "incomplete"
                if len(records) == len(questions):
                    output_path = run / metadata["config"]["output_file"]
                    materialized = (output_path.is_file()
                                    and output_path.read_bytes() == comparison_bytes(records)
                                    and metadata.get("status") == "complete"
                                    and ((run / "records.jsonl").stat().st_size == 0
                                         or (run / "records.jsonl").read_bytes().endswith(b"\n"))
                                    and metadata.get("completed") == len(records))
                    state = "complete" if materialized else "repair-needed"
                print(f"{run}: {state} {len(records)}/{len(questions)}")
                return
            update_progress(run, metadata, records)
            generate(
                run,
                metadata,
                questions,
                records,
                batch_limit=args.batch,
                concurrency=concurrency,
                timeout=timeout,
                retries=retries,
            )
        return

    mode = args.mode or "business"
    if (mode == "business" and not args.businesses) or (mode == "sequential" and args.businesses):
        parser.error("business mode requires --businesses; sequential mode rejects it")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if args.batch is not None and args.batch < 1:
        parser.error("--batch must be positive")
    if args.sample is not None and args.sample < 1:
        parser.error("--sample must be positive")
    if args.seed is not None and args.sample is None:
        parser.error("--seed requires --sample")
    output_file = args.output_file if args.output_file is not None else "questions.jsonl"
    if not valid_output_file(output_file):
        parser.error("--output-file must be a simple .jsonl filename other than records.jsonl")

    if args.model:
        models = [resolve_model_id(args.model, "normalizer")]
    elif args.models:
        models = [resolve_model_id(m, "normalizer") for m in args.models]
    elif args.fallback:
        models = list(DEFAULT_MODELS)
    else:
        # Default from models.yml
        models = [resolve_model_id(None, "normalizer")]
    if not models or any(not valid_model(model) for model in models):
        parser.error("choose --model, --models or --fallback")
    sample_seed = (args.seed if args.seed is not None else 0) if args.sample is not None else None
    questions = sample_questions(load_questions(args.businesses if mode == "business" else None, args.limit),
                                 args.sample, sample_seed)
    if OUTPUT.is_symlink() or not inside_derived(OUTPUT):
        raise ValueError("reference output must remain inside the ignored data/derived directory")
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex
    run = OUTPUT / run_id
    run.mkdir(mode=0o700, parents=True, exist_ok=False)
    with locked_run(run):
        config = build_config(mode, args.businesses if mode == "business" else None, args.limit, models,
                              questions, args.sample, sample_seed, output_file, args.base_url)
        metadata = {"agent": "LangChain/CustomEndpoint", "run_id": run_id,
                    "date": dt.datetime.now(dt.timezone.utc).isoformat(), "config": config,
                    "config_sha256": digest(encode_json(config)), "question_count": len(questions)}
        write_artifact(run / "system.txt", SYSTEM.encode("utf-8"))
        (run / "records.jsonl").touch(exist_ok=False)
        records: list[dict[str, Any]] = []
        update_progress(run, metadata, records)
        print(f"Run directory: {run}", flush=True)
        generate(
            run,
            metadata,
            questions,
            records,
            batch_limit=args.batch,
            concurrency=concurrency,
            timeout=timeout,
            retries=retries,
        )


if __name__ == "__main__":
    main()
