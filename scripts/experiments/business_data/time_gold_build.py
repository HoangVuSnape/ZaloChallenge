"""Time data preparation per SME: ingestion (silver), binding, gold tables, cubes (gold-cleaning 09).

Development only. Each phase runs once, in a fresh DuckDB connection per SME, exactly as inference
will: ``WorkbookCensus.ingest_sme`` -> ``load_silver`` -> ``bind_sme`` -> ``build_gold`` -> cubes.

    PYTHONPATH=. python scripts/experiments/business_data/time_gold_build.py train public_test
    # writes data/derived/gold_timing/<split>.json and prints a table
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path
from typing import Any

import duckdb

from datamate.ingestion.census import WorkbookCensus
from datamate.ingestion.readme_parser import load_readme
from datamate.semantic import bind_sme, build_cube_sales, build_gold, build_master_cubes, load_gold, load_silver
from datamate.semantic.metadata import load_metrics, load_vocabulary
from scripts.experiments.business_data.audit_all_smes import split_dir

ROOT = Path(__file__).resolve().parents[3]


def time_sme(folder: Path, vocab: Any, gold: Any, metrics: Any) -> dict[str, Any]:
    rec: dict[str, Any] = {"sme": folder.name}
    t = time.perf_counter()

    def lap(name: str) -> None:
        nonlocal t
        now = time.perf_counter()
        rec[name] = round(now - t, 3)
        t = now

    con = duckdb.connect()
    try:
        tables = WorkbookCensus.ingest_sme(folder)
        lap("ingest_s")
        loaded = load_silver(con, tables)
        lap("load_silver_s")
        binding = bind_sme(con, tables, loaded, load_readme(folder), vocab, gold)
        lap("bind_s")
        avail = build_gold(con, binding, gold, vocab)
        lap("gold_s")
        _ = build_cube_sales(con, avail, metrics)
        _ = build_master_cubes(con, avail)
        lap("cubes_s")
        rec["silver_rows"] = sum(len(tb.df) for tb in tables.values())
        rec["gold_lines"] = (con.execute("SELECT COUNT(*) FROM gold_order_line").fetchone() or (0,))[0] \
            if "gold_order_line" in avail.tables else 0
    except Exception as exc:  # noqa: BLE001 - timing report, a crash is a row
        rec["error"] = f"{type(exc).__name__}: {exc}"[:200]
    finally:
        con.close()
    rec["total_s"] = round(sum(v for k, v in rec.items() if k.endswith("_s")), 3)
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    _ = ap.add_argument("splits", nargs="+")
    args = ap.parse_args()
    logging.disable(logging.CRITICAL)
    vocab = load_vocabulary()
    gold = load_gold(vocab)
    metrics = load_metrics(vocab)
    out_dir = ROOT / "data" / "derived" / "gold_timing"
    out_dir.mkdir(parents=True, exist_ok=True)
    for split in args.splits:
        data = split_dir(split) / "data"
        recs = []
        for folder in sorted(p for p in data.iterdir() if p.is_dir()):
            rec = time_sme(folder, vocab, gold, metrics)
            recs.append(rec)
            print(f"{split:12} {rec['sme']:8} total {rec['total_s']:7.2f}s  ingest {rec.get('ingest_s', 0):6.2f}  "
                  f"silver {rec.get('load_silver_s', 0):5.2f}  bind {rec.get('bind_s', 0):5.2f}  "
                  f"gold {rec.get('gold_s', 0):6.2f}  rows {rec.get('silver_rows', 0):>7}  {rec.get('error', '')}",
                  flush=True)
        total = sum(r["total_s"] for r in recs)
        print(f"{split}: {len(recs)} SMEs, {total:.1f}s total, {total / max(len(recs), 1):.2f}s mean, "
              f"max {max(recs, key=lambda r: r['total_s'])['sme']}")
        _ = (out_dir / f"{split}.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
