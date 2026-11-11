"""Run the datamate data pipeline on every SME of a split and audit each one.

Development-only. For every business folder the script runs ingestion -> temporal unify ->
classification -> DuckDB load -> cube build, then records:

- inventory: files, tables, roles, unknown tables;
- cube choice: which case (A / A+header / B / C / none) and which tables fed it;
- generic invariants that need no answers (null dates, zero amounts, unmapped status,
  unrecognised status text, rows lost between the sales tables and cube_sales, ...);
- on splits that ship ``answers.jsonl`` (train only): template checks that recompute simple
  questions (month/quarter revenue, order count, cancelled-order count, cancel rate) from
  ``cube_sales`` and compare with the gold answer. These checks measure the data layer; they
  are not a solver and never touch public-test answers (none exist locally).

Usage (from the repo root)::

    python -m scripts.experiments.business_data.audit_all_smes --split train
    python -m scripts.experiments.business_data.audit_all_smes --split public_test

Output: ``data/derived/pipeline_audit/<run>/<split>.json`` and ``<split>.md``.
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
from datamate.semantic.metadata import load_vocabulary
from datamate.semantic.cube_builder import CubeBuilder
from datamate.semantic.cube_config import SemanticRole, TableClassification
from datamate.semantic.table_classifier import TableClassifier
from datamate.semantic.temporal_unifier import TemporalUnifier
from datamate.storage.duckdb_manager import DuckDBManager

ROOT = Path(__file__).resolve().parents[3]

# Status text that is known to mean a completed order; anything else that falls through to
# hoan_thanh is reported as unrecognised so new vocabulary is noticed instead of silently counted.
KNOWN_COMPLETED = {
    "hoan thanh", "da hoan thanh", "xong", "da xong", "ok", "da lay", "da giao", "thanh cong",
    "completed", "none", "",
}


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
# Cube choice (mirrors CubeBuilder.build_sales_cube's branch order, read-only)
# --------------------------------------------------------------------------------------------

def cube_choice(con: duckdb.DuckDBPyConnection, cls: dict[str, TableClassification]) -> dict[str, Any]:
    pick = CubeBuilder._find_table_by_role  # pyright: ignore[reportPrivateUsage]
    flat = pick(cls, SemanticRole.SALES_FLAT, prefer_unified=True)
    header = pick(cls, SemanticRole.SALES_HEADER, prefer_unified=True)
    detail = pick(cls, SemanticRole.SALES_DETAIL, prefer_unified=True)
    if flat:
        m = flat[1].column_mapping
        out: dict[str, Any] = {"case": "A", "flat": flat[0]}
        if not m.order_date and m.order_id:
            safe = DuckDBManager.sanitize_identifier(flat[0], is_table=True)
            h = CubeBuilder._find_header_for_flat(con, safe, m.order_id, cls)  # pyright: ignore[reportPrivateUsage]
            if h:
                out.update(case="A+header", header=h[0])
        return out
    if header and detail:
        return {"case": "B", "header": header[0], "detail": detail[0]}
    if header:
        return {"case": "C", "header": header[0]}
    return {"case": "none"}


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
    vocab, gold = _GOLD_META["vocab"], _GOLD_META["gold"]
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
    if build_cube_sales(con, avail):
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


# --------------------------------------------------------------------------------------------
# Per-SME audit
# --------------------------------------------------------------------------------------------

def audit_sme(folder: Path, questions: list[dict[str, Any]], answers: dict[str, Any]) -> dict[str, Any]:
    t0 = time.perf_counter()
    rec: dict[str, Any] = {"sme": folder.name, "flags": []}
    flags: list[str] = rec["flags"]
    files = collections.Counter(p.suffix.lower() for p in folder.iterdir() if p.is_file())
    rec["files"] = dict(files)
    raw = WorkbookCensus.ingest_sme(folder)
    tables = TemporalUnifier.unify_tables(raw, keep_individual=True)
    cls = TableClassifier.classify_all(tables)
    rec["tables"] = len(raw)
    rec["roles"] = dict(collections.Counter(c.role.value for n, c in cls.items() if n in raw))
    rec["unknown_tables"] = sorted(n for n, c in cls.items() if c.role == SemanticRole.UNKNOWN)
    rec["summary_pruned"] = sum(t.stats.summary_rows_pruned for t in raw.values())
    rec["header_offsets"] = sorted({t.stats.header_offset for t in raw.values()})
    readable = {".xlsx", ".xls", ".csv", ".sqlite", ".db"}
    if not any(k in readable for k in files):
        flags.append("NO_READABLE_FILE")

    con = DuckDBManager.create_connection()
    DuckDBManager.load_tables(con, tables, create_normalized_views=False)
    views = CubeBuilder.build_all_cubes(con, tables, cls)
    rec["views"] = sorted(views)
    rec["choice"] = cube_choice(con, cls)
    if "cube_sales" not in views:
        flags.append("NO_CUBE_SALES")
        rec["sec"] = round(time.perf_counter() - t0, 1)
        return rec

    q1 = con.execute("""
        SELECT COUNT(*), COUNT(DISTINCT ma_don_hang),
               COUNT(*) FILTER (WHERE ngay_dat IS NULL),
               COUNT(*) FILTER (WHERE thanh_tien = 0),
               MIN(ngay_dat), MAX(ngay_dat),
               COUNT(DISTINCT trang_thai),
               COUNT(DISTINCT ma_don_hang) FILTER (WHERE trang_thai_don = 'huy'),
               COUNT(DISTINCT ma_don_hang) FILTER (WHERE trang_thai_don = 'tra_hang'),
               COUNT(*) FILTER (WHERE ten_san_pham IS NULL),
               COUNT(*) FILTER (WHERE gia_von IS NOT NULL)
        FROM cube_sales""").fetchone()
    assert q1 is not None
    (rows, orders, null_date, zero_amt, dmin, dmax, n_status, n_huy, n_tra, null_prod, has_cost) = q1
    rec.update(cube_rows=rows, orders=orders, date_min=dmin, date_max=dmax, cancelled=n_huy,
               returned=n_tra, null_date_pct=round(100 * null_date / rows, 1) if rows else 0,
               zero_amount_pct=round(100 * zero_amt / rows, 1) if rows else 0,
               null_product_pct=round(100 * null_prod / rows, 1) if rows else 0,
               cost_lines_pct=round(100 * has_cost / rows, 1) if rows else 0)
    if rows and null_date / rows > 0.05:
        flags.append("DATE_NULL>5%")
    if rows and zero_amt / rows > 0.5:
        flags.append("AMOUNT_ZERO>50%")
    if n_status <= 1:
        flags.append("STATUS_NOT_MAPPED")
    unknown_status = [
        r[0] for r in con.execute("SELECT DISTINCT trang_thai FROM cube_sales WHERE trang_thai_chuan = 'hoan_thanh'").fetchall()
        if fold(r[0]) not in KNOWN_COMPLETED
    ]
    if unknown_status:
        rec["unrecognised_status"] = unknown_status
        flags.append("STATUS_TEXT_UNRECOGNISED")

    # Rows of every table in the chosen sales role vs rows that reached cube_sales.
    role = {"A": SemanticRole.SALES_FLAT, "A+header": SemanticRole.SALES_FLAT,
            "B": SemanticRole.SALES_DETAIL, "C": SemanticRole.SALES_HEADER}[rec["choice"]["case"]]
    base = [n for n, c in cls.items() if c.role == role and not n.startswith("unified_")]
    unified = [n for n in base if any(n in str(t.df["_source_sheet"].unique().to_list())
                                      for u, t in tables.items() if u.startswith("unified_") and "_source_sheet" in t.df.columns)]
    role_rows = sum(tables[n].df.height for n in base)
    rec["sales_role_rows"] = role_rows
    rec["sales_role_tables"] = len(base)
    if role_rows and rows < 0.95 * role_rows:
        flags.append(f"ROWS_LOST({rows}/{role_rows})")
    del unified

    # Date coverage vs question as_of dates
    as_ofs = sorted({q["as_of_date"] for q in questions})
    if as_ofs and dmax and str(dmax) < as_ofs[0][:7]:
        flags.append("DATA_ENDS_BEFORE_QUESTIONS")

    # Template checks (train only)
    checks: list[dict[str, Any]] = []
    for q in questions:
        tpl = template_of(q["question"])
        if not tpl or q["id"] not in answers or answers[q["id"]]["type"] not in ("number", "percent"):
            continue
        as_of = dt.date.fromisoformat(q["as_of_date"])
        per = _period(fold(q["question"]), as_of)
        if not per:
            continue
        got = compute(con, tpl, per[0], per[1], q["as_of_date"])
        gold = answers[q["id"]]["answer"]
        checks.append({"id": q["id"], "tpl": tpl, "q": q["question"], "got": got, "gold": gold,
                       "ok": matches(tpl, got, gold)})
    rec["checks"] = checks
    if checks:
        bad = [c for c in checks if not c["ok"]]
        rec["check_score"] = f"{len(checks) - len(bad)}/{len(checks)}"
        for tpl in sorted({c["tpl"] for c in bad}):
            flags.append(f"GOLD_MISMATCH:{tpl}")
    rec["sec"] = round(time.perf_counter() - t0, 1)
    con.close()
    return rec


def to_markdown(split: str, recs: list[dict[str, Any]]) -> str:
    lines = [f"# Pipeline audit — {split}", "",
             "| SME | files | roles (unknown) | case | cube rows / sales-role rows | date range | %null date | %zero amt | huỷ / trả | gold checks | flags |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in recs:
        roles = ", ".join(f"{k}:{v}" for k, v in sorted(r.get("roles", {}).items()))
        ch = r.get("choice", {})
        case = ch.get("case", "?")
        lines.append(
            f"| {r['sme']} | {r.get('files')} | {roles} ({len(r.get('unknown_tables', []))}) | {case} | "
            f"{r.get('cube_rows', '—')} / {r.get('sales_role_rows', '—')} | {r.get('date_min', '')}…{r.get('date_max', '')} | "
            f"{r.get('null_date_pct', '—')} | {r.get('zero_amount_pct', '—')} | {r.get('cancelled', '—')} / {r.get('returned', '—')} | "
            f"{r.get('check_score', '—')} | {', '.join(r['flags']) or 'ok'} |")
    flag_counts = collections.Counter(f.split("(")[0] for r in recs for f in r["flags"])
    lines += ["", "## Flag counts", ""] + [f"- `{k}`: {v}" for k, v in flag_counts.most_common()]
    tpl_tot: collections.Counter[str] = collections.Counter()
    tpl_ok: collections.Counter[str] = collections.Counter()
    for r in recs:
        for c in r.get("checks", []):
            tpl_tot[c["tpl"]] += 1
            tpl_ok[c["tpl"]] += c["ok"]
    if tpl_tot:
        lines += ["", "## Gold template checks", ""] + [
            f"- `{t}`: {tpl_ok[t]}/{n}" for t, n in tpl_tot.most_common()]
    return "\n".join(lines) + "\n"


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
    _ = ap.add_argument("--engine", choices=("cube", "gold"), default="cube")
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
            if args.engine == "gold":
                rec = audit_sme_gold(folder, by_sme.get(folder.name, []), answers, out_dir)
            else:
                rec = audit_sme(folder, by_sme.get(folder.name, []), answers)
        except Exception as exc:  # keep auditing the other SMEs
            rec = {"sme": folder.name, "flags": [f"CRASH:{type(exc).__name__}: {exc}"[:200]]}
        recs.append(rec)
        print(folder.name, rec.get("sec"), rec.get("check_score", "-"), ", ".join(rec["flags"]) or "ok", flush=True)
    stem = args.split if args.engine == "cube" else f"{args.split}.gold"
    _ = (out_dir / f"{stem}.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    md = to_markdown(args.split, recs) if args.engine == "cube" else to_markdown_gold(args.split, recs)
    _ = (out_dir / f"{stem}.md").write_text(md, encoding="utf-8")
    print("wrote", out_dir)


if __name__ == "__main__":
    main()
