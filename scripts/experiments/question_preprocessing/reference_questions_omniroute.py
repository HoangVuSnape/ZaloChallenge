"""Generate unreviewed development references using OmniRoute, never at inference.

Run from the repository root:
  python -m scripts.experiments.question_preprocessing.reference_questions_omniroute \
    --mode sequential --fallback --limit 50

Configuration files (same directory as this script):
  models_omniroute.json — ordered model fallback list for OmniRoute
  system_prompt.txt     — full system prompt sent to the model

The pinned train dataset is mandatory. The model cannot consult source evidence.
"""

import argparse
import datetime as dt
import hashlib
import fcntl
import http.client
import json
import os
import re
import urllib.error
import urllib.request
import sys
import time
import uuid
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from typing import Any

from langchain_core.exceptions import OutputParserException
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from langsmith import tracing_context
from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parents[3]
TRAIN = ROOT / "data/raw/train/questions.jsonl"
OUTPUT = ROOT / "data/derived/reference_questions"
TRAIN_SHA256 = "b258ebd978a6d51b3b0b431b26926f958e56522beeb7da2984fea8333e21cec1"

DEFAULT_MODELS_FILE = Path(__file__).with_name("models_omniroute.json")
SYSTEM_PROMPT_FILE = Path(__file__).with_name("system_prompt.txt")
DEFAULT_BASE_URL = os.environ.get("OMNIROUTE_URL", "http://localhost:20128/v1")

PROMPT_TEXT = "Normalize this raw question (JSON string):\n{question}"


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


PROMPT = ChatPromptTemplate.from_messages([("human", PROMPT_TEXT)])
PARSER = PydanticOutputParser(pydantic_object=NormalizationProposal)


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
        start, end = item["start"], item["end"]
        if not (0 <= start < end <= len(raw_text)):
            m = re.search(r"['\"]([^'\"]+)['\"]", item.get("reason", ""))
            if m and m.group(1) in raw_text:
                idx = raw_text.find(m.group(1))
                item["start"] = idx
                item["end"] = idx + len(m.group(1))
                start, end = item["start"], item["end"]
        if not (0 <= start < end <= len(raw_text)):
            raise ValueError("unresolved offsets out of range")
        if not item.get("reason", "").strip():
            raise ValueError("unresolved reason cannot be empty")
    return {"proposed_text": text, "alternatives": alts, "unresolved": unresolved}


def parse_response(raw: bytes) -> tuple[str, str]:
    response = json.loads(raw, object_pairs_hook=unique_object)
    if "error" in response:
        error_val = response["error"]
        msg = error_val.get("message", "generation error") if isinstance(error_val, dict) else str(error_val)
        raise ValueError(f"OmniRoute provider error: {msg}")
    choices = response.get("choices")
    if not isinstance(choices, list) or len(choices) != 1:
        raise ValueError("OmniRoute response must contain exactly one choice")
    choice = choices[0]
    if choice.get("finish_reason") != "stop":
        raise ValueError(f"generation incomplete: finish_reason is {choice.get('finish_reason')!r}")
    message = choice.get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise ValueError("generation missing completed assistant message")
    model = response.get("model") or "omniroute/model"
    content = message.get("content")
    if not isinstance(content, str):
        raise ValueError("generation content must be a string")
    cleaned = content.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:].strip()
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:].strip()
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3].strip()
    return cleaned, model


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
        "version": 4, "agent": "LangChain/OmniRoute", "base_url": base_url,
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
    data = path.read_bytes()
    end = data.rfind(b"\n") + 1
    if end != len(data) and repair:
        with path.open("r+b") as stream:
            stream.truncate(end)
            stream.flush()
            os.fsync(stream.fileno())
    records = []
    for index, line in enumerate(data[:end].splitlines()):
        if index >= len(questions):
            raise ValueError("records exceed selected questions")
        record = json.loads(line, object_pairs_hook=unique_object)
        question = questions[index]
        if not isinstance(record, dict) or any(record.get(k) != v for k, v in question.items()):
            raise ValueError("committed record does not match source order or identity")
        validate_proposal({k: record[k] for k in ("proposed_text", "alternatives", "unresolved")},
                          question["raw_text"])
        generation = record["generation"]
        if (generation.get("agent") != "LangChain/OmniRoute" or generation.get("run_id") != run.name
                or generation.get("date") != metadata["date"]
                or not isinstance(generation.get("requested_model"), str) or not generation["requested_model"]
                or not isinstance(generation.get("model"), str) or not generation["model"]
                or record.get("review") != {"status": "unreviewed", "reviewer": None,
                                             "reviewed_at": None, "notes": None}
                or record.get("independent_review") is not None):
            raise ValueError("invalid committed record provenance")
        records.append(record)
    return records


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    selectors = parser.add_mutually_exclusive_group()
    selectors.add_argument("--model", help="one OmniRoute model ID (e.g. cx/gpt-5.6-luna-low)")
    selectors.add_argument("--models", nargs="+", help="ordered model fallback list")
    selectors.add_argument("--fallback", action="store_true",
                           help="use models_omniroute.json default fallback list: " + ", ".join(DEFAULT_MODELS))
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--resume", type=Path, metavar="RUN_DIR")
    actions.add_argument("--status", type=Path, metavar="RUN_DIR")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL,
                        help=f"OmniRoute v1 endpoint base URL (default: {DEFAULT_BASE_URL})")
    parser.add_argument("--mode", choices=("sequential", "business"))
    parser.add_argument("--businesses", nargs="+")
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument("--limit", type=int, help="Process the first N selected questions")
    subset.add_argument("--sample", type=int, help="Sample N selected questions reproducibly")
    parser.add_argument("--seed", type=int, help="Sample seed (default: 0)")
    parser.add_argument("--output-file", help="Comparison JSONL filename within the run directory")
    parser.add_argument("--batch", type=int, help="Stop after N new records in this invocation; continue later with --resume")
    args = parser.parse_args()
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
            generate(run, metadata, questions, records, args.batch)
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
    models = [args.model] if args.model else (args.models or (list(DEFAULT_MODELS) if args.fallback else None))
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
        metadata = {"agent": "LangChain/OmniRoute", "run_id": run_id,
                    "date": dt.datetime.now(dt.timezone.utc).isoformat(), "config": config,
                    "config_sha256": digest(encode_json(config)), "question_count": len(questions)}
        write_artifact(run / "system.txt", SYSTEM.encode("utf-8"))
        (run / "records.jsonl").touch(exist_ok=False)
        records: list[dict[str, Any]] = []
        update_progress(run, metadata, records)
        print(f"Run directory: {run}", flush=True)
        generate(run, metadata, questions, records, args.batch)


def generate(run: Path, metadata: dict[str, Any], questions: list[dict[str, str]],
             records: list[dict[str, Any]], batch: int | None = None) -> None:
    if len(records) == len(questions):
        print(f"{run}: complete {len(records)}/{len(questions)}")
        return
    base_url = metadata["config"].get("base_url", DEFAULT_BASE_URL).rstrip("/")
    endpoint = f"{base_url}/chat/completions"
    api_key = os.environ.get("OMNIROUTE_API_KEY", "")
    opener = urllib.request.build_opener(NoRedirect())
    start = len(records)
    for index in range(start, len(questions)):
        if batch is not None and index - start >= batch:
            print(f"{run}: paused {len(records)}/{len(questions)}; review, then --resume to continue")
            return
        question = questions[index]
        model_errors: dict[str, str] = {}
        for model in metadata["config"]["models"]:
            actual_model = ""

            def invoke_omniroute(prompt_value: Any) -> str:
                nonlocal actual_model
                prompt = prompt_value.to_messages()[0].content
                payload = {"model": model, "messages": [{"role": "system", "content": SYSTEM},
                           {"role": "user", "content": prompt}], "temperature": 0, "stream": False}
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                headers = {"Content-Type": "application/json"}
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"
                request = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
                try:
                    with opener.open(request, timeout=120) as response:
                        raw_response = response.read()
                except urllib.error.HTTPError as exc:
                    detail = ""
                    try:
                        err_body = exc.read()
                        err_json = json.loads(err_body.decode("utf-8"))
                        if isinstance(err_json, dict) and "error" in err_json:
                            err_info = err_json["error"]
                            detail = err_info.get("message") if isinstance(err_info, dict) else str(err_info)
                    except Exception:
                        pass
                    msg = f"HTTP {exc.code} - {detail}" if detail else f"HTTP {exc.code}"
                    if exc.code in (404, 408, 409, 425, 429) or 500 <= exc.code <= 599:
                        raise RetryableAttempt(msg) from exc
                    raise RuntimeError(f"OmniRoute returned {msg}") from exc
                except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead) as exc:
                    raise RetryableAttempt("network failure") from exc
                text, actual_model = parse_response(raw_response)
                return text

            pipeline = PROMPT | RunnableLambda(invoke_omniroute) | PARSER
            proposal: dict[str, Any] | None = None
            max_retries = 5
            for attempt in range(1, max_retries + 1):
                try:
                    with tracing_context(enabled=False):
                        parsed = pipeline.invoke({"question": json.dumps(question["raw_text"], ensure_ascii=False)})
                    proposal = validate_proposal(parsed.model_dump(), question["raw_text"])
                    break
                except (RetryableAttempt, ValueError, OutputParserException, UnicodeDecodeError) as exc:
                    reason = str(exc) if isinstance(exc, RetryableAttempt) else "invalid model response"
                    model_errors[model] = reason
                    if attempt < max_retries:
                        # Progressive backoff: 5s, 10s, 15s, 20s
                        wait_sec = attempt * 5
                        reset_match = re.search(r"reset after (\d+)s?", reason)
                        if reset_match:
                            wait_sec = max(wait_sec, int(reset_match.group(1)) + 2)
                        print(f"{run}: record {index + 1}, model {model} (attempt {attempt}/{max_retries}): {reason}; retrying in {wait_sec}s...", file=sys.stderr, flush=True)
                        time.sleep(wait_sec)
                    else:
                        print(f"{run}: record {index + 1}, model {model}: {reason}", file=sys.stderr, flush=True)
                except RuntimeError:
                    raise

            if proposal is None:
                continue

            record = {**question, **proposal,
                      "generation": {"agent": "LangChain/OmniRoute", "model": actual_model,
                                     "requested_model": model, "run_id": run.name, "date": metadata["date"]},
                      "review": {"status": "unreviewed", "reviewer": None, "reviewed_at": None, "notes": None},
                      "independent_review": None}
            with (run / "records.jsonl").open("ab") as stream:
                stream.write(encode_json(record))
                stream.flush()
                os.fsync(stream.fileno())
            records.append(record)
            update_progress(run, metadata, records)
            print(f"{run}: {len(records)}/{len(questions)}")
            break
        else:
            err_details = "\n".join(f"  - [{m}]: {r}" for m, r in model_errors.items())
            report = (
                f"\n[ERROR] All fallback models failed on question {index + 1}/{len(questions)} "
                f"(ID: {question['id']}).\n"
                f"[ERROR] Raw question: {question['raw_text']}\n"
                f"[ERROR] Provider failure details:\n{err_details}\n"
                f"[INFO] Progress saved: {len(records)}/{len(questions)} records written to {run / metadata['config']['output_file']}.\n"
                f"[INFO] To resume when ready, run:\n"
                f"  python -m scripts.experiments.question_preprocessing.reference_questions_omniroute --resume {run}\n"
            )
            print(report, file=sys.stderr, flush=True)
            raise RuntimeError(f"all models failed on record {index + 1}; resume to retry")
    print(f"{run}: complete {len(records)}/{len(questions)}")


class RetryableAttempt(Exception):
    """An attempt failed without advancing the committed source position."""


if __name__ == "__main__":
    try:
        main()
    except OutputParserException:
        print("[ERROR] Reference generation stopped: invalid model response; inspect run artifacts", file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, KeyError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"[ERROR] Reference generation stopped: {exc}", file=sys.stderr)
        sys.exit(1)
