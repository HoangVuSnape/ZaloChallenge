"""Temporal Partition Unifier: vertically consolidates multi-sheet monthly tables."""

import logging
import re
from typing import Dict, List, Optional, Sequence, Set, Tuple
import polars as pl

from zalochallenge.core.types import CleanedTable, CleaningStats

logger = logging.getLogger(__name__)


class TemporalUnifier:
    """Detects and consolidates tables split by time periods (months, quarters, years)."""

    # Patterns matching month/year partition names
    TEMPORAL_PATTERNS = [
        re.compile(r"[tT](\d{1,2})[_-](\d{4})", re.IGNORECASE),          # T04_2025, t12-2025
        re.compile(r"(\d{4})[_-][tT]?(\d{1,2})", re.IGNORECASE),        # 2025_04, 2025-T12
        re.compile(r"(\d{1,2})[._-](\d{4})", re.IGNORECASE),            # 04.2025, 12-2025
        re.compile(r"[tT]h[aá]ng[_\s-]?(\d{1,2})", re.IGNORECASE),       # Thang 04, thang_12
    ]

    @classmethod
    def extract_period(cls, table_name: str) -> Optional[str]:
        """Extract standardized YYYY-MM or period tag from table name."""
        for pat in cls.TEMPORAL_PATTERNS:
            m = pat.search(table_name)
            if m:
                groups = m.groups()
                if len(groups) == 2:
                    g1, g2 = groups
                    if len(g1) == 4:  # YYYY-MM
                        return f"{g1}-{int(g2):02d}"
                    elif len(g2) == 4:  # MM-YYYY
                        return f"{g2}-{int(g1):02d}"
                elif len(groups) == 1:
                    return f"M{int(groups[0]):02d}"
        return None

    @classmethod
    def strip_temporal_tag(cls, table_name: str) -> str:
        """Strip temporal tokens from table name to find canonical group prefix."""
        res = table_name
        for pat in cls.TEMPORAL_PATTERNS:
            res = pat.sub("", res)
        # Clean trailing underscores or double underscores
        res = re.sub(r"_+", "_", res).strip("_")
        return res if res else "unified_table"

    @classmethod
    def calculate_schema_similarity(cls, cols1: Sequence[str], cols2: Sequence[str]) -> float:
        """Calculate Jaccard similarity between two column sets."""
        s1 = set(c.lower().strip() for c in cols1)
        s2 = set(c.lower().strip() for c in cols2)
        if not s1 or not s2:
            return 0.0
        intersection = len(s1.intersection(s2))
        union = len(s1.union(s2))
        return intersection / union

    @classmethod
    def unify_tables(
        cls,
        tables: Dict[str, CleanedTable],
        keep_individual: bool = True,
    ) -> Dict[str, CleanedTable]:
        """Scan input tables, unify periodic sheets, and return updated dictionary.

        Args:
            tables: CleanedTable instances from WorkbookCensus.
            keep_individual: Whether to keep original monthly tables alongside unified tables.

        Returns:
            Dict of tables including new unified tables (e.g. 'unified_sales').
        """
        result = dict(tables) if keep_individual else {}
        temporal_groups: Dict[str, List[Tuple[str, CleanedTable, str]]] = {}
        standalone_tables: Dict[str, CleanedTable] = {}

        for name, tbl in tables.items():
            period = cls.extract_period(name)
            if period:
                prefix = cls.strip_temporal_tag(name)
                temporal_groups.setdefault(prefix, []).append((name, tbl, period))
            else:
                standalone_tables[name] = tbl

        if not keep_individual:
            result.update(standalone_tables)

        # Merge each temporal group with >= 2 tables
        for prefix, items in temporal_groups.items():
            if len(items) < 2:
                # Only 1 table, keep as is
                if not keep_individual:
                    result[items[0][0]] = items[0][1]
                continue

            # Verify schema similarity across items in group
            base_cols = items[0][1].df.columns
            compatible_items: List[Tuple[str, CleanedTable, str]] = []

            for name, tbl, period in items:
                sim = cls.calculate_schema_similarity(base_cols, tbl.df.columns)
                if sim >= 0.60:
                    compatible_items.append((name, tbl, period))
                else:
                    logger.warning("Table %s has low schema similarity (%.2f) with %s, skipping union", name, sim, prefix)
                    if not keep_individual:
                        result[name] = tbl

            if len(compatible_items) < 2:
                continue

            # Vertical concat using Polars
            dfs_to_concat = []
            total_orig_rows = 0
            for name, tbl, period in compatible_items:
                total_orig_rows += tbl.df.height
                df_with_meta = tbl.df.with_columns([
                    pl.lit(name).alias("_source_sheet"),
                    pl.lit(period).alias("_inferred_month"),
                ])
                dfs_to_concat.append(df_with_meta)

            unified_df = pl.concat(dfs_to_concat, how="diagonal_relaxed")
            unified_table_name = f"unified_{prefix}"

            unified_stats = CleaningStats(
                original_rows=total_orig_rows,
                cleaned_rows=unified_df.height,
                notes=[f"Concatenated from {len(compatible_items)} temporal sheets"],
            )

            unified_table = CleanedTable(
                table_name=unified_table_name,
                original_file=compatible_items[0][1].original_file,
                sheet_name="all_months",
                df=unified_df,
                stats=unified_stats,
                column_names=unified_df.columns,
                column_types={c: "string" for c in unified_df.columns},
            )

            result[unified_table_name] = unified_table
            logger.info("Created unified table %s: %d rows from %d sheets", unified_table_name, unified_df.height, len(compatible_items))

        # Check if multiple unified sales tables exist and can be merged into a master 'unified_sales'
        unified_keys = [k for k in result.keys() if k.startswith("unified_")]
        if len(unified_keys) >= 2:
            sales_candidates = [k for k in unified_keys if any(w in k for w in ["ban_hang", "hoa_don", "sales", "bill", "don_hang"])]
            if len(sales_candidates) >= 2:
                first_tbl = result[sales_candidates[0]]
                all_match = all(
                    cls.calculate_schema_similarity(first_tbl.df.columns, result[k].df.columns) >= 0.70
                    for k in sales_candidates[1:]
                )
                if all_match:
                    master_dfs = [result[k].df for k in sales_candidates]
                    master_df = pl.concat(master_dfs, how="diagonal_relaxed")
                    master_table = CleanedTable(
                        table_name="unified_master_sales",
                        original_file="multi_file",
                        sheet_name="all_sales",
                        df=master_df,
                        stats=CleaningStats(original_rows=master_df.height, cleaned_rows=master_df.height),
                        column_names=master_df.columns,
                        column_types={c: "string" for c in master_df.columns},
                    )
                    result["unified_master_sales"] = master_table

        return result
