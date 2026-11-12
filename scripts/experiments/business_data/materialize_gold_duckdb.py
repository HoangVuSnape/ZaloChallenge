"""Materialize the current silver -> binding -> gold -> cube pipeline to DuckDB files.

Usage from the repository root::

    uv run python -m scripts.experiments.business_data.materialize_gold_duckdb train public_test

The public-test split is written to ``data/duckdb/test`` so the output has the
requested ``train`` / ``test`` layout. Existing files with the same SME name
are replaced; other files are left untouched.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import duckdb

from datamate.ingestion.census import WorkbookCensus
from datamate.ingestion.readme_parser import load_readme
from datamate.semantic.binding import bind_sme, load_silver
from datamate.semantic.gold import load_gold
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.gold_cubes import build_cube_sales, build_master_cubes
from datamate.semantic.metadata import load_metrics, load_vocabulary

from scripts.experiments.business_data.audit_all_smes import split_dir

ROOT = Path(__file__).resolve().parents[3]


def output_name(split: str) -> str:
    return "test" if split == "public_test" else split


def materialize_sme(folder: Path, output: Path, vocab: object, gold: object, metrics: object) -> dict[str, object]:
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        output.unlink()

    tables = WorkbookCensus.ingest_sme(folder)
    con = duckdb.connect(str(output))
    try:
        loaded = load_silver(con, tables)
        binding = bind_sme(con, tables, loaded, load_readme(folder), vocab, gold)
        availability = build_gold(con, binding, gold, vocab)
        cube_sales = build_cube_sales(con, availability, metrics)
        master_cubes = sorted(build_master_cubes(con, availability))
        con.execute(
            "CREATE OR REPLACE TABLE _datamate_metadata AS SELECT ? AS split, ? AS sme, ? AS gold_tables, ? AS cube_sales, ? AS master_cubes",
            [folder.parent.parent.name, folder.name, json.dumps(sorted(availability.tables)),
             cube_sales, json.dumps(master_cubes)],
        )
        return {
            "sme": folder.name,
            "path": str(output),
            "silver_tables": len(loaded),
            "gold_tables": sorted(availability.tables),
            "cube_sales": cube_sales,
            "master_cubes": master_cubes,
        }
    finally:
        con.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("splits", nargs="+", help="train and/or public_test; public_test is written as test")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "duckdb")
    args = parser.parse_args()

    logging.disable(logging.CRITICAL)
    vocab = load_vocabulary()
    gold = load_gold(vocab)
    metrics = load_metrics(vocab)
    for split in args.splits:
        source = split_dir(split) / "data"
        destination = args.output_dir / output_name(split)
        destination.mkdir(parents=True, exist_ok=True)
        records = []
        for folder in sorted(path for path in source.iterdir() if path.is_dir()):
            record = materialize_sme(folder, destination / f"{folder.name}.duckdb", vocab, gold, metrics)
            records.append(record)
            print(f"{split:12} {folder.name:8} -> {record['path']} "
                  f"gold={len(record['gold_tables'])} cube_sales={record['cube_sales']}", flush=True)
        (destination / "_manifest.json").write_text(
            json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"wrote {destination}", flush=True)


if __name__ == "__main__":
    main()
