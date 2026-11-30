"""Binding coverage audit (gold-cleaning 11): which source tables does gold not build, and which money columns are suspect.

Development only. For every SME of a split it runs ingestion -> silver -> binding -> gold and reports

1. files/sheets, the silver source grains (vocabulary ``grains``) and the gold tables actually built
   (with row counts);
2. "source present, gold table missing" pairs (grain of a silver source whose gold table is not built),
   ranked by the number of train questions of that shop which mention the topic of the table
   (keyword heuristic on the question text only; answers are never read);
3. money / date column binding of ``gold_order`` / ``gold_order_line``: the bound silver column, the
   other columns of the same source that look like money (candidate mix-ups), and the share of orders
   where ``order_total_payable`` = ``order_goods_amount`` - ``order_discount`` + ``shipping_fee``.

    python -m scripts.experiments.business_data.binding_coverage_audit --split train
    python -m scripts.experiments.business_data.binding_coverage_audit --split public_test

Output: ``data/derived/binding_coverage/<split>.json`` and ``<split>.md``. Public/private answers are not read.
"""

from __future__ import annotations

import argparse
import collections
import json
import logging
import re
from pathlib import Path
from typing import Any

import duckdb

from datamate.ingestion.census import WorkbookCensus
from datamate.ingestion.readme_parser import load_readme
from datamate.semantic.binding import bind_sme, load_silver, q
from datamate.semantic.gold import load_gold
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.metadata import load_vocabulary
from scripts.experiments.business_data.audit_all_smes import fold, split_dir

ROOT = Path(__file__).resolve().parents[3]

# grain -> gold table the grain should land in
GRAIN_TABLE = {
    "order_line": "gold_order_line", "order": "gold_order", "payment": "gold_payment",
    "delivery": "gold_delivery", "purchase_line": "gold_purchase_line", "stock": "gold_stock_balance",
    "product": "gold_product", "customer": "gold_customer", "unit_conversion": "gold_unit_conversion",
    "price_change": "gold_price_change", "sale_lot": "gold_sale_lot", "expense": "gold_expense",
}
# grain -> folded-question regex naming the topic that needs the table (heuristic, train questions only)
TOPIC = {
    "payment": r"cong no|con no|no \b|thu no|da thu|chua thu|phieu thu|thanh toan|tra no",
    "stock": r"ton kho|con lai trong kho|ton cuoi|ton dau|so luong ton",
    "sale_lot": r"\blo\b|lo hang|han dung|date|han su dung|het han",
    "price_change": r"gia ban|doi gia|thay doi gia|lich su gia|gia moi|gia cu|tang gia|giam gia ban",
    "expense": r"chi phi|khoan chi|so chi|chi tieu|tien dien|tien thue|luong nhan vien",
    "purchase_line": r"nhap hang|phieu nhap|nha cung cap|gia nhap|von nhap|mua vao",
    "delivery": r"dot giao|giao hang|tai xe|bien so|xe giao",
    "unit_conversion": r"quy doi|thung|hop bao nhieu|1 thung",
}
MONEY_HEADER = re.compile(r"tien|gia|thanh|tong|\bno\b|von|chiet|giam|phi|ship|thu|tra")
MONEY_COLS = ("order_goods_amount", "order_discount", "shipping_fee", "order_total_payable", "paid_amount",
              "debt_remaining")


def train_questions(split_path: Path) -> dict[str, list[str]]:
    path = split_path / "questions.jsonl"
    out: dict[str, list[str]] = collections.defaultdict(list)
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            out[rec["business_id"]].append(fold(rec["question"]))
    return out


def audit_sme(folder: Path, vocab: Any, gold: Any, questions: list[str], count_questions: bool) -> dict[str, Any]:
    rec: dict[str, Any] = {"sme": folder.name}
    con = duckdb.connect()
    try:
        tables = WorkbookCensus.ingest_sme(folder)
        loaded = load_silver(con, tables)
        binding = bind_sme(con, tables, loaded, load_readme(folder), vocab, gold)
        avail = build_gold(con, binding, gold, vocab)
        built = {t: (con.execute(f"SELECT COUNT(*) FROM {t}").fetchone() or (0,))[0] for t in sorted(avail.tables)}
        rec["gold_rows"] = built
        rec["line_source"], rec["header_source"] = binding.line_source, binding.header_source
        sources = []
        for name, src in binding.sources.items():
            grains = [g for g, gr in vocab.grains.items() if src.satisfies(gr)]
            sources.append({"source": name, "files": list(src.files), "rows": src.rows, "grains": grains,
                            "concepts": sorted(src.concepts)})
        rec["sources"] = sources
        # source present, gold missing
        missing: dict[str, dict[str, Any]] = {}
        for s in sources:
            for g in s["grains"]:
                target = GRAIN_TABLE.get(g)
                if target and target not in built:
                    m = missing.setdefault(g, {"gold_table": target, "sources": [], "rows": 0})
                    m["sources"].append(s["source"])
                    m["rows"] += s["rows"]
        for g, m in missing.items():
            pat = TOPIC.get(g)
            m["train_questions"] = sum(1 for t in questions if pat and re.search(pat, t)) if count_questions else None
        rec["missing"] = missing
        # money / date binding
        binds: dict[str, Any] = {}
        for ref, cs in avail.columns.items():
            tbl, _, col = ref.partition(".")
            if tbl in ("gold_order", "gold_order_line") and (col in MONEY_COLS or col in (
                    "unit_price", "line_discount", "line_amount", "cost_per_sale_unit", "order_date", "order_datetime")):
                binds[ref] = f"{cs.kind}:{cs.name}"
        rec["bindings"] = binds
        used = set()
        for sn in (binding.line_source, binding.header_source):
            if sn:
                used |= {b.column for b in binding.sources[sn].concepts.values()}
        suspects = []
        for sn in {binding.line_source, binding.header_source} - {None}:
            src = binding.sources[sn]
            for c in src.columns:
                if c not in used and MONEY_HEADER.search(fold(c)):
                    suspects.append(f"{sn}.{c}")
        rec["unbound_money_like_columns"] = sorted(suspects)
        if {"order_goods_amount", "order_total_payable"} <= {r.partition('.')[2] for r in avail.columns
                                                              if r.startswith("gold_order.")}:
            row = con.execute(
                "SELECT COUNT(*) FILTER (WHERE order_total_payable IS NOT NULL AND order_goods_amount IS NOT NULL), "
                "COUNT(*) FILTER (WHERE order_total_payable IS NOT NULL AND order_goods_amount IS NOT NULL AND "
                "ABS(order_total_payable - (order_goods_amount - COALESCE(order_discount,0) + COALESCE(shipping_fee,0))) <= 1) "
                "FROM gold_order").fetchone() or (0, 0)
            comps = [c for c in ("order_discount", "shipping_fee") if f"gold_order.{c}" in avail.columns]
            rec["payable_identity"] = {"orders": row[0], "holds": row[1],
                                       "share": round(row[1] / row[0], 4) if row[0] else None,
                                       "components_bound": comps}
    except Exception as exc:  # noqa: BLE001 - audit report, a crash is a row
        rec["error"] = f"{type(exc).__name__}: {exc}"[:300]
    finally:
        con.close()
    return rec


def render(split: str, recs: list[dict[str, Any]]) -> str:
    lines = [f"# Binding coverage audit: {split}", ""]
    pairs = []
    for r in recs:
        for g, m in r.get("missing", {}).items():
            pairs.append((m["train_questions"] or 0, r["sme"], g, m))
    pairs.sort(key=lambda x: (-x[0], x[1], x[2]))
    lines += ["## Source present, gold table missing (ranked by train questions on the topic)", "",
              "| train q | SME | grain | gold table | rows | silver sources |", "|---:|---|---|---|---:|---|"]
    for n, sme, g, m in pairs:
        lines.append(f"| {n} | {sme} | {g} | {m['gold_table']} | {m['rows']} | {', '.join(m['sources'])} |")
    lines += ["", "## Per grain: shops with a source but no gold table", ""]
    by_grain: dict[str, list[str]] = collections.defaultdict(list)
    for _, sme, g, _m in pairs:
        by_grain[g].append(sme)
    for g, smes in sorted(by_grain.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"- {g}: {len(smes)} SME")
    lines += ["", "## Payable identity (order_total_payable = goods - discount + shipping)", "",
              "| SME | orders | holds | share | discount/shipping bound |", "|---|---:|---:|---:|---|"]
    for r in recs:
        p = r.get("payable_identity")
        if p and p["share"] is not None and p["share"] < 0.99:
            lines.append(f"| {r['sme']} | {p['orders']} | {p['holds']} | {p['share']} | {', '.join(p['components_bound']) or 'none'} |")
    lines += ["", "## Unbound money-like columns in the sales sources", ""]
    for r in recs:
        if r.get("unbound_money_like_columns"):
            lines.append(f"- {r['sme']}: {', '.join(r['unbound_money_like_columns'])}")
    errs = [r for r in recs if "error" in r]
    if errs:
        lines += ["", "## Errors", ""] + [f"- {r['sme']}: {r['error']}" for r in errs]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    _ = ap.add_argument("--split", default="train")
    args = ap.parse_args()
    logging.disable(logging.CRITICAL)
    vocab = load_vocabulary()
    gold = load_gold(vocab)
    sp = split_dir(args.split)
    questions = train_questions(sp)
    recs = []
    for folder in sorted(p for p in (sp / "data").iterdir() if p.is_dir()):
        r = audit_sme(folder, vocab, gold, questions.get(folder.name, []), args.split == "train")
        recs.append(r)
        print(folder.name, "error" if "error" in r else f"missing={list(r['missing'])}", flush=True)
    out = ROOT / "data" / "derived" / "binding_coverage"
    out.mkdir(parents=True, exist_ok=True)
    _ = (out / f"{args.split}.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
    _ = (out / f"{args.split}.md").write_text(render(args.split, recs), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
