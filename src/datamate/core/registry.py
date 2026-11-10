"""SME structural archetypes, inferred from a business folder's files.

Nothing here knows any business by its id: every SME, seen or unseen, is described
only from what its folder contains (Rule 4 forbids logic keyed on business ids).
Header offsets and summary rows are detected per table during ingestion
(``HeaderDetector``, ``DataCleaner.prune_summary_rows``), not recorded here.
"""

from enum import Enum
from typing import Sequence

from datamate.core.types import RawFileInfo

SQLITE_EXTS = frozenset({".sqlite", ".db"})
EXCEL_EXTS = frozenset({".xlsx", ".xls"})
MAX_SMALL_POS_SHEETS = 6


class SMEArchetype(str, Enum):
    """The structural archetypes seen across SME folders."""
    SINGLE_FLAT_CSV = "Single Flat CSV"
    RELATIONAL_MULTI_CSV = "Relational Multi-CSV"
    SINGLE_EXCEL_WORKBOOK = "Single Excel Workbook"
    SMALL_EXCEL_POS = "Small Excel POS (1-6 sheets)"
    FULL_RELATIONAL_ERP = "Full Relational ERP (Excel)"
    HYBRID_EXCEL_CSV = "Hybrid Excel + CSV"
    SQLITE_DATABASE = "SQLite Database"


class SMERegistry:
    """Describe an SME from its files alone."""

    @classmethod
    def infer_archetype(cls, files: Sequence[RawFileInfo]) -> SMEArchetype:
        """Archetype from the data files' extensions and sheet counts (``WorkbookCensus.scan_folder``)."""
        exts = {f.extension.lower() for f in files}
        if exts & SQLITE_EXTS:
            return SMEArchetype.SQLITE_DATABASE
        if exts & EXCEL_EXTS and ".csv" in exts:
            return SMEArchetype.HYBRID_EXCEL_CSV
        if exts == {".csv"}:
            return SMEArchetype.SINGLE_FLAT_CSV if len(files) == 1 else SMEArchetype.RELATIONAL_MULTI_CSV
        if exts and exts <= EXCEL_EXTS:
            if len(files) == 1:
                return SMEArchetype.SINGLE_EXCEL_WORKBOOK
            sheet_count = sum(max(len(f.sheet_names), 1) for f in files)
            if sheet_count <= MAX_SMALL_POS_SHEETS:
                return SMEArchetype.SMALL_EXCEL_POS
            return SMEArchetype.FULL_RELATIONAL_ERP
        return SMEArchetype.SMALL_EXCEL_POS
