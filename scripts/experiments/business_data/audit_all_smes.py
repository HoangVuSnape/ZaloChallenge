"""Run the datamate data pipeline on every SME of a split and audit each one.

Development-only. For every business folder the script runs ingestion (silver) -> binding ->
gold (``gold_order``, ``gold_order_line``) -> ``cube_sales`` on gold, then records:

- the binding (sources, column -> concept, evidence, rejected columns) as JSON;
- generic invariants that need no answers (null dates / amounts, no status evidence, no lines);
- on splits that ship ``answers.jsonl`` (train only): template checks that recompute simple
  questions (month/quarter revenue, order count, cancelled-order count, cancel rate) from gold and
  again through ``cube_sales``, and compare with the answer. These checks measure the data layer;
  they are not a solver and never touch public-test answers (none exist locally).

Usage (from the repo root)::

    python -m scripts.experiments.business_data.audit_all_smes --split train
    python -m scripts.experiments.business_data.audit_all_smes --split public_test

Output: ``data/derived/pipeline_audit/<run>/<split>.gold.json``, ``.md`` and ``bindings/``.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import logging
import re
import time
import unicodedata
from pathlib import Path
from typing import Any

import duckdb

from datamate.ingestion.census import WorkbookCensus
from datamate.ingestion.readme_parser import load_readme
from datamate.semantic.binding import bind_sme, load_silver
from datamate.semantic.gold import load_gold
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.gold_cubes import build_cube_sales
from datamate.semantic.metadata import load_metrics, load_vocabulary

ROOT = Path(__file__).resolve().parents[3]

def fold(text: Any) -> str:
    s = "" if text is None else str(text)
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "d"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w%/ ]", " ", s)).strip()


def split_dir(split: str) -> Path:
    for cand in (ROOT / "data" / "raw" / split, ROOT / "data" / split / split, ROOT / "data" / split):
        if (cand / "data").is_dir():
            return cand
    raise SystemExit(f"split folder not found for {split!r}")


# --------------------------------------------------------------------------------------------
# Template questions (train only)
# --------------------------------------------------------------------------------------------

_SKIP = re.compile(
    r"mat hang|san pham|hoat chat|nhom|khach|\bca\b|chuyen khoan|tien mat|tien tuoi|\bcod\b|thu \d|trung binh|"
    r"binh qua+n|moi (don|bill)|tro+\w* le+n|tu \d[\d.]* ?(dong|d|k)\b|"
    r"cao nhat|thap nhat|ngay nao|tang|giam|so voi|chenh|nhan vien|\bvi\b|loai|size|topping|"
    r"thuoc|don vi|kg|thung|hop|chai|tuan|ngay \d|\d+/\d+/\d{4}|"
    r"binh quan|thay doi|hon hay kem|kem|bao nhieu ngay|may ngay|bn ngay|tro len|tro xuong|ti trong|ty trong|"
    r"chiem|\bdat\b|ban qua|tai quay|ke don|online|zalo|shopee|facebook|dien thoai|tu dau|den het|cung ky"
)


def _period(q: str, as_of: dt.date) -> tuple[str, str] | None:
    """Return [start, end] ISO dates for a month / quarter / 'tháng này' phrase."""
    if m := re.search(r"thang (\d{1,2})(?:/| nam | )(\d{4})", q):
        mo, yr = int(m.group(1)), int(m.group(2))
    elif m := re.search(r"quy (\d)(?:/| nam | )(\d{4})", q):
        qn, yr = int(m.group(1)), int(m.group(2))
        start = dt.date(yr, 3 * qn - 2, 1)
        end = dt.date(yr + (qn == 4), 1 if qn == 4 else 3 * qn + 1, 1) - dt.timedelta(days=1)
        return start.isoformat(), end.isoformat()
    elif re.search(r"thang nay", q):
        mo, yr = as_of.month, as_of.year
    else:
        return None
    if not 1 <= mo <= 12:
        return None
    start = dt.date(yr, mo, 1)
    end = dt.date(yr + (mo == 12), 1 if mo == 12 else mo + 1, 1) - dt.timedelta(days=1)
    return start.isoformat(), end.isoformat()


def template_of(question: str) -> str | None:
    q = fold(question).replace("cua hang", "shop")
    if _SKIP.search(q) or re.search(r"\bcua\b", q):
        return None
    if re.search(r"huy", q):
        if re.search(r"%|phan tram|(ti|ty|tir) (le|lee)", q):
            return "cancel_rate"
        if re.search(r"so don|may don|bao nhieu don|bn don|bill|dem", q):
            return "cancel_count"
        return None
    if re.search(r"doanh thu|dthu|revenue", q) or (
        re.search(r"bao nhieu tien|bn tien|tong cong bao nhieu", q) and re.search(r"^(\S+ ){0,6}shop ban", q)
    ):
        return "revenue"
    if re.search(r"so don|may don|bao nhieu don|bn don|bao nhieu bill|order", q):
        return "order_count"
    return None


def compute(con: duckdb.DuckDBPyConnection, tpl: str, start: str, end: str, as_of: str) -> float | None:
    end = min(end, as_of)
    where = f"ngay_dat BETWEEN '{start}' AND '{end}'"
    sql = {
        "revenue": f"SELECT SUM(doanh_thu_chuan) FROM cube_sales WHERE {where}",
        "order_count": f"SELECT COUNT(DISTINCT ma_don_hang) FROM cube_sales WHERE {where} AND is_valid_revenue",
        "cancel_count": f"SELECT COUNT(DISTINCT ma_don_hang) FROM cube_sales WHERE {where} AND trang_thai_don = 'huy'",
        "cancel_rate": (
            "SELECT ROUND(100.0 * COUNT(DISTINCT ma_don_hang) FILTER (WHERE trang_thai_don = 'huy') "
            f"/ NULLIF(COUNT(DISTINCT ma_don_hang), 0), 2) FROM cube_sales WHERE {where}"
        ),
    }[tpl]
    row = con.execute(sql).fetchone()
    return None if row is None or row[0] is None else float(row[0])


def compute_gold(con: duckdb.DuckDBPyConnection, tpl: str, start: str, end: str, as_of: str) -> float | None:
    """Same templates on the gold layer: revenue / counts of orders by order date (§1)."""
    end = min(end, as_of)
    where = f"order_date BETWEEN '{start}' AND '{end}'"
    valid = "status NOT IN ('huy', 'tra_hang')"
    sql = {
        "revenue": f"SELECT SUM(order_goods_amount) FROM gold_order WHERE {where} AND {valid}",
        "order_count": f"SELECT COUNT(*) FROM gold_order WHERE {where} AND {valid}",
        "cancel_count": f"SELECT COUNT(*) FROM gold_order WHERE {where} AND status = 'huy'",
        "cancel_rate": ("SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'huy') / NULLIF(COUNT(*), 0), 2) "
                        f"FROM gold_order WHERE {where}"),
    }[tpl]
    row = con.execute(sql).fetchone()
    return None if row is None or row[0] is None else float(row[0])


def run_checks(con: duckdb.DuckDBPyConnection, fn: Any, questions: list[dict[str, Any]],
               answers: dict[str, Any], rec: dict[str, Any]) -> None:
    """Template checks against train answers; fills rec['checks'], rec['check_score'] and flags."""
    checks: list[dict[str, Any]] = []
    for q in questions:
        tpl = template_of(q["question"])
        if not tpl or q["id"] not in answers or answers[q["id"]]["type"] not in ("number", "percent"):
            continue
        per = _period(fold(q["question"]), dt.date.fromisoformat(q["as_of_date"]))
        if not per:
            continue
        got = fn(con, tpl, per[0], per[1], q["as_of_date"])
        gold = answers[q["id"]]["answer"]
        checks.append({"id": q["id"], "tpl": tpl, "q": q["question"], "got": got, "gold": gold,
                       "ok": matches(tpl, got, gold)})
    rec["checks"] = checks
    if checks:
        bad = [c for c in checks if not c["ok"]]
        rec["check_score"] = f"{len(checks) - len(bad)}/{len(checks)}"
        for tpl in sorted({c["tpl"] for c in bad}):
            rec["flags"].append(f"GOLD_MISMATCH:{tpl}")


_GOLD_META: dict[str, Any] = {}


def audit_sme_gold(folder: Path, questions: list[dict[str, Any]], answers: dict[str, Any],
                   out_dir: Path) -> dict[str, Any]:
    """Gold engine: bind silver -> gold, build gold_order / gold_order_line, run the same checks."""
    if not _GOLD_META:
        _GOLD_META["vocab"] = load_vocabulary()
        _GOLD_META["gold"] = load_gold(_GOLD_META["vocab"])
        _GOLD_META["metrics"] = load_metrics(_GOLD_META["vocab"])
    vocab, gold, metrics = _GOLD_META["vocab"], _GOLD_META["gold"], _GOLD_META["metrics"]
    t0 = time.perf_counter()
    rec: dict[str, Any] = {"sme": folder.name, "flags": []}
    tables = WorkbookCensus.ingest_sme(folder)
    con = duckdb.connect()
    binding = bind_sme(con, tables, load_silver(con, tables), load_readme(folder), vocab, gold)
    avail = build_gold(con, binding, gold, vocab)
    bdir = out_dir / "bindings"
    bdir.mkdir(exist_ok=True)
    _ = (bdir / f"{folder.name}.json").write_text(json.dumps(
        {"binding": binding.to_dict(), "available": sorted(avail.tables),
         "columns": {k: f"{v.kind}:{v.name}" for k, v in avail.columns.items()}},
        ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    amount = avail.columns.get("gold_order.order_goods_amount")
    rec.update(line_source=binding.line_source, header_source=binding.header_source,
               header_coverage=binding.header_coverage, returns_sources=binding.returns_sources,
               gold_tables=sorted(avail.tables), amount_source=f"{amount.kind}:{amount.name}" if amount else None)
    if "gold_order" not in avail.tables:
        rec["flags"].append("NO_GOLD_ORDER")
        rec["sec"] = round(time.perf_counter() - t0, 1)
        return rec
    row = con.execute("""SELECT COUNT(*), COUNT(*) FILTER (WHERE order_date IS NULL),
        COUNT(*) FILTER (WHERE order_goods_amount IS NULL), MIN(order_date), MAX(order_date),
        COUNT(*) FILTER (WHERE status = 'huy'), COUNT(*) FILTER (WHERE status = 'tra_hang'),
        COUNT(*) FILTER (WHERE status = 'dang_giao') FROM gold_order""").fetchone()
    assert row is not None
    orders, null_date, null_amt, dmin, dmax, n_huy, n_tra, n_giao = row
    rec.update(orders=orders, date_min=dmin, date_max=dmax, cancelled=n_huy, returned=n_tra, in_delivery=n_giao,
               null_date_pct=round(100 * null_date / orders, 1) if orders else 0,
               null_amount_pct=round(100 * null_amt / orders, 1) if orders else 0)
    if orders and null_date / orders > 0.05:
        rec["flags"].append("DATE_NULL>5%")
    if orders and null_amt / orders > 0.05:
        rec["flags"].append("AMOUNT_NULL>5%")
    if n_huy + n_tra + n_giao == 0:
        rec["flags"].append("STATUS_ALL_COMPLETED")
    if "gold_order_line" not in avail.tables:
        rec["flags"].append("NO_GOLD_LINES")
    run_checks(con, compute_gold, questions, answers, rec)
    # Same templates through cube_sales built on gold (ADR 0003 step 1): must score as gold does.
    if build_cube_sales(con, avail, metrics):
        cube: dict[str, Any] = {"flags": []}
        run_checks(con, compute, questions, answers, cube)
        rec["cube_check_score"] = cube.get("check_score")
        rec["flags"] += [f"CUBE_{f}" for f in cube["flags"]]
    rec["sec"] = round(time.perf_counter() - t0, 1)
    con.close()
    return rec


def matches(tpl: str, got: float | None, gold: Any) -> bool:
    if got is None or not isinstance(gold, (int, float)):
        return False
    tol = 0.006 if tpl == "cancel_rate" else 0.5
    return abs(got - float(gold)) <= tol


def to_markdown_gold(split: str, recs: list[dict[str, Any]]) -> str:
    lines = [f"# Gold audit — {split}", "",
             "| SME | line source | header (coverage) | returns | gold tables | orders | date range | huỷ / trả / giao | amount | checks | flags |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in recs:
        lines.append(
            f"| {r['sme']} | {r.get('line_source') or '—'} | {r.get('header_source') or '—'} ({r.get('header_coverage') or '—'}) | "
            f"{', '.join(r.get('returns_sources', [])) or '—'} | {', '.join(r.get('gold_tables', [])) or '—'} | "
            f"{r.get('orders', '—')} | {r.get('date_min', '')}…{r.get('date_max', '')} | "
            f"{r.get('cancelled', '—')} / {r.get('returned', '—')} / {r.get('in_delivery', '—')} | {r.get('amount_source') or '—'} | "
            f"{r.get('check_score', '—')} | {', '.join(r['flags']) or 'ok'} |")
    flag_counts = collections.Counter(f.split("(")[0] for r in recs for f in r["flags"])
    lines += ["", "## Flag counts", ""] + [f"- `{k}`: {v}" for k, v in flag_counts.most_common()]
    tot: collections.Counter[str] = collections.Counter()
    ok: collections.Counter[str] = collections.Counter()
    for r in recs:
        for c in r.get("checks", []):
            tot[c["tpl"]] += 1
            ok[c["tpl"]] += c["ok"]
    if tot:
        lines += ["", "## Gold template checks", "", f"- total: {sum(ok.values())}/{sum(tot.values())}"] + [
            f"- `{t}`: {ok[t]}/{n}" for t, n in tot.most_common()]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    _ = ap.add_argument("--split", default="train")
    _ = ap.add_argument("--only", nargs="*", default=None)
    _ = ap.add_argument("--run", default=dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    args = ap.parse_args()
    logging.basicConfig(level=logging.ERROR)
    base = split_dir(args.split)
    questions = [json.loads(line) for line in (base / "questions.jsonl").open(encoding="utf-8")]
    answers: dict[str, Any] = {}
    if (base / "answers.jsonl").exists():
        for line in (base / "answers.jsonl").open(encoding="utf-8"):
            a = json.loads(line)
            answers[a["id"]] = a
    by_sme: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for q in questions:
        by_sme[q["business_id"]].append(q)
    out_dir = ROOT / "data" / "derived" / "pipeline_audit" / args.run
    out_dir.mkdir(parents=True, exist_ok=True)
    recs: list[dict[str, Any]] = []
    for folder in sorted(p for p in (base / "data").iterdir() if p.is_dir()):
        if args.only and folder.name not in args.only:
            continue
        try:
            rec = audit_sme_gold(folder, by_sme.get(folder.name, []), answers, out_dir)
        except Exception as exc:  # keep auditing the other SMEs
            rec = {"sme": folder.name, "flags": [f"CRASH:{type(exc).__name__}: {exc}"[:200]]}
        recs.append(rec)
        print(folder.name, rec.get("sec"), rec.get("check_score", "-"), ", ".join(rec["flags"]) or "ok", flush=True)
    stem = f"{args.split}.gold"
    _ = (out_dir / f"{stem}.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    md = to_markdown_gold(args.split, recs)
    _ = (out_dir / f"{stem}.md").write_text(md, encoding="utf-8")
    print("wrote", out_dir)


if __name__ == "__main__":
    main()
