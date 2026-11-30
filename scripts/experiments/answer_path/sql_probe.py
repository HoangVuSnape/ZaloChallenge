"""Answer-path 39 spike: let an LLM write free DuckDB SQL over a shop's gold tables and score it on train.

Dev-only and online (an OpenAI-compatible endpoint, e.g. the OmniRouter ``free-stack`` combo). The result is an
upper bound for the free-SQL direction, not a submission path: the routed models break the 15B / offline rules.

  uv run python -m scripts.experiments.answer_path.sql_probe --per-group 40 --workers 4
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import datetime as dt
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from datamate.query import Catalogs
from datamate.runtime.shop import build_sme_gold
from scripts.experiments.answer_path.eval_train import score

TRAIN = Path("data/train/train")
LOGS = Path("data/derived/train_shards/merged/logs/question_logs.jsonl")
SUBMISSION = Path("data/derived/train_shards/merged_calibrated/submission.jsonl")
OUT = Path("data/derived/sql_probe")

TYPES = ("number", "percent", "string", "date", "boolean", "list", "table", "unanswerable")
SYSTEM = """Bạn là chuyên gia phân tích dữ liệu bán hàng. Trả lời câu hỏi tiếng Việt về một cửa hàng bằng MỘT câu SQL DuckDB
chạy trên các bảng gold dưới đây. Tuân thủ tuyệt đối rulebook (định nghĩa doanh thu, đơn huỷ, trả hàng, tuần, làm tròn...).
"Hôm nay" là ngày as_of_date. Chỉ dùng SELECT/WITH. Kết quả SQL phải chính là đáp án cuối, đã làm tròn đúng luật:
- number / percent / string / date / boolean: 1 dòng 1 cột (percent là số phần trăm, ví dụ 2.08 nghĩa là 2,08%; date dạng YYYY-MM-DD).
- list: 1 cột, mỗi dòng một phần tử, đúng thứ tự yêu cầu.
- table: các cột và dòng của bảng đáp án.
Nếu dữ liệu thật sự không có thông tin cần (rulebook §7), trả answer_type "unanswerable" và sql null.
Trả về đúng một JSON: {"answer_type": "...", "sql": "..."}"""


def load_env(path: Path = Path(".env")) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


# set from --base-url / --api-key-env in main(); OmniRouter by default
ENDPOINT: dict[str, str] = {"base_url": "", "api_key_env": "OMNIROUTER_API_KEY"}


def chat(messages: list[dict[str, str]], model: str, timeout: float = 90) -> dict[str, Any]:
    """One chat call: ``{content, model, reasoning, prompt_tokens, completion_tokens}``.

    ``model`` may list fallbacks, comma-separated (``antigravity/gpt-oss-120b-medium,free-stack``): a model that
    errors, rate-limits or exceeds ``timeout`` is skipped at once for the next one; only after every model failed
    in a round is there a short pause before the next round.
    """
    models = [m.strip() for m in model.split(",") if m.strip()]
    last: Exception | None = None
    for round_no in range(3):
        for name in models:
            # max_tokens counts against Groq's ~8k tokens/minute on free-stack; reasoning_effort keeps it short
            body = json.dumps({"model": name, "temperature": 0, "max_tokens": 1400, "reasoning_effort": "low",
                               "messages": messages}).encode()
            req = urllib.request.Request(ENDPOINT["base_url"].rstrip("/") + "/chat/completions", data=body,
                                         headers={"Authorization": f"Bearer {os.environ[ENDPOINT['api_key_env']]}",
                                                  "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.load(resp)
                msg = data["choices"][0]["message"]
                usage = data.get("usage") or {}
                return {"content": msg.get("content") or "", "model": data.get("model") or name,
                        "reasoning": msg.get("reasoning") or msg.get("reasoning_content"),
                        "prompt_tokens": usage.get("prompt_tokens"),
                        "completion_tokens": usage.get("completion_tokens")}
            except Exception as err:  # noqa: BLE001 - HTTP error, rate limit, timeout: try the next model now
                last = RuntimeError(f"{name}: {err}")
        time.sleep(10 * (round_no + 1))
    raise RuntimeError(f"endpoint failed: {last}")


def schema_text(con: Any) -> str:
    lines = []
    # cube_* views already apply the rulebook (status, returns, units); gold_* tables only add token cost
    tables = con.execute("select table_name from information_schema.tables "
                         "where table_name like 'cube_%' or table_name in ('gold_unit_conversion', 'calendar') order by 1").fetchall()
    for (name,) in tables:
        n = con.execute(f'select count(*) from "{name}"').fetchone()[0]
        if not n:
            continue
        cols = con.execute("select column_name, data_type from information_schema.columns "
                           f"where table_name = '{name}' order by ordinal_position").fetchall()
        parts = []
        for col, typ in cols:
            q = f'"{col}"'
            if typ == "VARCHAR":
                vals = [v for (v,) in con.execute(f"select distinct {q} from \"{name}\" where {q} is not null limit 3").fetchall()]
                if not vals:
                    continue
                parts.append(f"{col} VARCHAR e.g. {', '.join(repr(str(v)[:24]) for v in vals)}")
            elif typ in ("DATE", "TIMESTAMP"):
                lo, hi = con.execute(f'select min({q}), max({q}) from "{name}"').fetchone()
                if lo is None:
                    continue
                parts.append(f"{col} {typ} [{lo} .. {hi}]")
            else:
                parts.append(f"{col} {typ}")
        lines.append(f"TABLE {name} ({n} rows):\n  " + "\n  ".join(parts))
    return "\n".join(lines)


def parse_reply(text: str) -> dict[str, Any]:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in reply")
    obj = json.loads(m.group(0))
    if obj.get("answer_type") not in TYPES:
        raise ValueError(f"bad answer_type {obj.get('answer_type')!r}")
    return obj


def _scalar(v: Any) -> Any:
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()[:10]
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if hasattr(v, "__float__") and not isinstance(v, (int, float, bool, str)):
        f = float(v)
        return int(f) if f.is_integer() else f
    return v


def run_sql(con: Any, sql: str, answer_type: str) -> Any:
    stripped = sql.strip().rstrip(";")
    if not re.match(r"(?is)^\s*(select|with)\b", stripped) or ";" in stripped:
        raise ValueError("only one SELECT/WITH statement is allowed")
    cur = con.cursor()
    rel = cur.execute(stripped)
    cols = [d[0] for d in rel.description]
    rows = rel.fetchmany(200)
    if answer_type == "table":
        return {"columns": cols, "rows": [[_scalar(x) for x in r] for r in rows]}
    if answer_type == "list":
        return [_scalar(r[0]) for r in rows]
    if not rows:
        raise ValueError("query returned no rows")
    v = _scalar(rows[0][0])
    if answer_type == "boolean" and isinstance(v, (int, float)):
        v = bool(v)
    if answer_type == "percent" and isinstance(v, float):
        v = round(v, 2)
    return v


def solve(q: dict[str, Any], con: Any, schema: str, rulebook: str, model: str) -> dict[str, Any]:
    user = (f"RULEBOOK:\n{rulebook}\n\nSCHEMA (DuckDB):\n{schema}\n\n"
            f"as_of_date: {q['as_of_date']}\nCâu hỏi: {q['question']}")
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
    # prompt size by part (characters), so the tracer can split the token count
    chars = {"system": len(SYSTEM), "rulebook": len(rulebook), "schema": len(schema), "question": len(q["question"]) + 40}
    trace: list[dict[str, Any]] = []
    for turn in range(2):                      # one repair turn on a parse or SQL error
        t0 = time.time()
        call = chat(messages, model)
        reply = call["content"]
        step: dict[str, Any] = {"reply": reply, "routed_model": call["model"], "reasoning": call["reasoning"],
                                "prompt_tokens": call["prompt_tokens"], "completion_tokens": call["completion_tokens"],
                                "seconds": round(time.time() - t0, 1)}
        trace.append(step)
        try:
            obj = parse_reply(reply)
            step["sql"] = obj.get("sql")
            if obj["answer_type"] == "unanswerable":
                return {"sub": {"type": "unanswerable"}, "trace": trace, "chars": chars}
            value = run_sql(con, obj["sql"], obj["answer_type"])
            step["output"] = value
            return {"sub": {"type": obj["answer_type"], "answer": value}, "trace": trace, "sql": obj["sql"],
                    "chars": chars}
        except Exception as err:  # noqa: BLE001 - feed the error back once, then abstain
            step["error"] = f"{type(err).__name__}: {err}"[:500]
            messages += [{"role": "assistant", "content": reply},
                         {"role": "user", "content": f"Lỗi: {step['error']}\nSửa lại, trả đúng một JSON."}]
    return {"sub": {"type": "abstain"}, "trace": trace, "chars": chars}


def tracer_row(rec: dict[str, Any], base_url: str = "") -> dict[str, Any]:
    """A probe record in the ``question_logs.jsonl`` shape that ``scripts/tracer_web.py`` reads."""
    trace = rec.get("trace") or []
    first = trace[0] if trace else {}
    tokens = first.get("prompt_tokens") or 0
    chars = rec.get("chars") or {}
    total_chars = sum(chars.values()) or 1
    errors = [t["error"] for t in trace if t.get("error")]
    sub = rec.get("sub") or {"type": "abstain"}
    if rec.get("endpoint_error"):
        stage, reason = "model_call", f"model_error: {rec['endpoint_error']}"
    elif sub.get("type") == "abstain":
        stage, reason = "sql", errors[-1] if errors else "no answer"
    else:
        stage, reason = "answered", None
    return {
        "id": rec["id"], "business_id": rec.get("business_id"), "question": rec.get("question"),
        "as_of_date": rec.get("as_of_date"), "answer": sub, "stage": stage, "reason": reason,
        "reason_kind": "sql_error" if errors and stage == "sql" else None,
        "thinking": "\n---\n".join(t["reasoning"] for t in trace if t.get("reasoning")) or None,
        "code": rec.get("sql") or next((t.get("sql") for t in reversed(trace) if t.get("sql")), None),
        "output": next((t.get("output") for t in reversed(trace) if "output" in t), None),
        "model_output": trace[-1]["reply"] if trace else None, "metric_query": None,
        "elapsed_ms": int(rec.get("seconds", 0) * 1000),
        "timings_ms": {"model": int(sum(t.get("seconds", 0) for t in trace) * 1000)},
        "context": {"tokens": tokens, "budget": 8000,       # Groq free gpt-oss-120b: prompt + max_tokens per minute
                    "parts": {k: round(tokens * v / total_chars) for k, v in chars.items()} if tokens else {}},
        "model": {"name": first.get("routed_model"), "hosted": {"base_url": base_url}},
        "score": rec.get("sql_score"), "baseline_score": rec.get("metric_score"),
        "groups": rec.get("groups"), "gold": rec.get("gold"), "repair_turns": max(0, len(trace) - 1),
    }


def write_tracer_log(results: Path, log: Path, base_url: str = "") -> int:
    """Rewrite the tracer log from a results file (for runs started before the live log existed)."""
    rows = [tracer_row(json.loads(l), base_url) for l in results.open(encoding="utf-8") if l.strip()]
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("".join(json.dumps(r, ensure_ascii=False, default=str) + "\n" for r in rows), encoding="utf-8")
    return len(rows)


def pick(per_group: int, seed: int) -> dict[str, list[str]]:
    logs = {r["id"]: r for r in map(json.loads, LOGS.open(encoding="utf-8"))}
    refs = {r["id"]: r for r in map(json.loads, (TRAIN / "answers.jsonl").open(encoding="utf-8"))}
    subs = {r["id"]: r for r in map(json.loads, SUBMISSION.open(encoding="utf-8"))}
    ids = sorted(subs)
    metric = {i: score(subs[i], refs[i]) for i in ids}
    groups = {
        "random": ids,
        "model_output_abstain": [i for i in ids if metric[i] == 0 and logs.get(i, {}).get("stage") == "model_output"],
        "other_abstain": [i for i in ids if metric[i] == 0 and logs.get(i, {}).get("stage") != "model_output"],
        "metric_wrong": [i for i in ids if metric[i] == -1],
    }
    rng = random.Random(seed)
    return {g: rng.sample(v, min(per_group, len(v))) for g, v in groups.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="free-stack")
    ap.add_argument("--per-group", type=int, default=40)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=OUT / "results.jsonl")
    ap.add_argument("--to-tracer", action="store_true",
                    help="only rewrite <out dir>/logs/question_logs.jsonl from --out for scripts/tracer_web.py, then exit")
    ap.add_argument("--base-url", help="OpenAI-compatible base URL (default: $OMNIROUTER_URL), "
                                       "e.g. https://openrouter.ai/api/v1")
    ap.add_argument("--api-key-env", default="OMNIROUTER_API_KEY", help="env / .env variable holding the key")
    args = ap.parse_args()
    load_env()
    # resume is by question id inside --out: give each model its own --out folder, never mix two models in one file
    tracer_log = args.out.parent / "logs" / "question_logs.jsonl"
    base_url = args.base_url or os.environ.get("OMNIROUTER_URL", "")
    ENDPOINT.update(base_url=base_url, api_key_env=args.api_key_env)
    if args.to_tracer:
        print(f"{write_tracer_log(args.out, tracer_log, base_url)} rows -> {tracer_log}")
        return

    questions = {r["id"]: r for r in map(json.loads, (TRAIN / "questions.jsonl").open(encoding="utf-8"))}
    refs = {r["id"]: r for r in map(json.loads, (TRAIN / "answers.jsonl").open(encoding="utf-8"))}
    subs = {r["id"]: r for r in map(json.loads, SUBMISSION.open(encoding="utf-8"))}
    groups = pick(args.per_group, args.seed)
    todo: dict[str, list[str]] = collections.defaultdict(list)
    for g, ids in groups.items():
        for i in ids:
            todo[i].append(g)

    done: set[str] = set()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.out.exists():
        done = {json.loads(l)["id"] for l in args.out.open(encoding="utf-8")}
    rulebook = re.sub(r"(?ms)^## 8\..*?(?=^## 9\.)", "", (TRAIN / "rulebook.md").read_text(encoding="utf-8"))
    catalogs = Catalogs.load()
    by_shop: dict[str, list[str]] = collections.defaultdict(list)
    for i in todo:
        if i not in done:
            by_shop[questions[i]["business_id"]].append(i)
    lock = threading.Lock()
    print(f"{sum(map(len, by_shop.values()))} questions to ask in {len(by_shop)} shops ({len(done)} already done)")

    if args.out.exists():
        write_tracer_log(args.out, tracer_log, base_url)    # resume: the tracer log starts from what is done
    tracer_log.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("a", encoding="utf-8") as out, tracer_log.open("a", encoding="utf-8") as tlog:
        for biz, ids in sorted(by_shop.items()):
            gold = build_sme_gold(TRAIN / "data" / biz, catalogs)
            # lunar dates and holidays: the metric path reads the same calendar.csv
            gold.con.execute("create table if not exists calendar as select * from "
                             f"read_csv('{(TRAIN / 'calendar.csv').as_posix()}', header = true)")
            schema = schema_text(gold.con)

            def one(i: str) -> None:
                t0 = time.time()
                try:
                    res = solve(questions[i], gold.con, schema, rulebook, args.model)
                except Exception as err:  # noqa: BLE001 - endpoint down: record and move on
                    res = {"sub": {"type": "abstain"}, "trace": [], "endpoint_error": str(err)[:300]}
                rec = {"id": i, "groups": todo[i], "business_id": biz, "question": questions[i]["question"],
                       "as_of_date": questions[i]["as_of_date"],
                       "sql_score": score(res["sub"], refs[i]), "metric_score": score(subs[i], refs[i]),
                       "sub": res["sub"], "gold": {"type": refs[i]["type"], "answer": refs[i].get("answer")},
                       "sql": res.get("sql"), "trace": res["trace"], "chars": res.get("chars"),
                       "endpoint_error": res.get("endpoint_error"), "seconds": round(time.time() - t0, 1)}
                with lock:
                    out.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
                    out.flush()
                    tlog.write(json.dumps(tracer_row(rec, base_url), ensure_ascii=False, default=str) + "\n")
                    tlog.flush()
                    print(f"{rec['sql_score']:+d} (metric {rec['metric_score']:+d}) {rec['seconds']:5.1f}s "
                          f"{biz} {questions[i]['question'][:60]}", flush=True)

            with cf.ThreadPoolExecutor(args.workers) as pool:
                list(pool.map(one, ids))
    report(args.out)


def report(path: Path) -> None:
    rows = [json.loads(l) for l in path.open(encoding="utf-8")]
    print("\ngroup                   n   SQL(c/w/a)    PA_sql  metric(c/w/a) PA_metric  sec/q")
    for g in ("random", "model_output_abstain", "other_abstain", "metric_wrong"):
        rs = [r for r in rows if g in r["groups"]]
        if not rs:
            continue
        s = collections.Counter(r["sql_score"] for r in rs)
        m = collections.Counter(r["metric_score"] for r in rs)
        sec = sum(r["seconds"] for r in rs) / len(rs)
        print(f"{g:22s} {len(rs):3d}  {s[1]:3d}/{s[-1]:3d}/{s[0]:3d}  {(s[1]-s[-1])/len(rs):+.3f}  "
              f"{m[1]:3d}/{m[-1]:3d}/{m[0]:3d}    {(m[1]-m[-1])/len(rs):+.3f}  {sec:5.1f}")
    errs = sum(1 for r in rows if r.get("endpoint_error"))
    routed = collections.Counter(t.get("routed_model") for r in rows for t in r["trace"])
    print(f"endpoint errors: {errs}; routed models: {dict(routed)}")


if __name__ == "__main__":
    main()
