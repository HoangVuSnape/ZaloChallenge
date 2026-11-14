"""Rule 4: no logic keyed on business ids, and archetypes come from files alone."""

import re
import unittest
from pathlib import Path

from datamate.core.registry import SMEArchetype, SMERegistry
from datamate.core.types import RawFileInfo

SRC = Path(__file__).resolve().parents[1] / "src"
BUSINESS_ID = re.compile(r"\b(biz|dev)_\d{3}\b")
SOURCE_SUFFIXES = {".py", ".yaml", ".yml", ".json", ".toml", ".sql", ".md"}


def _file(name: str, sheets: int = 0) -> RawFileInfo:
    return RawFileInfo(name, name, Path(name).suffix, 1, [f"s{i}" for i in range(sheets)])


class TestNoBusinessIds(unittest.TestCase):
    def test_src_contains_no_business_ids(self):
        hits = [f"{p.relative_to(SRC)}:{n}"
                for p in SRC.rglob("*") if p.is_file() and p.suffix in SOURCE_SUFFIXES
                for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1)
                if BUSINESS_ID.search(line)]
        self.assertEqual(hits, [])


class TestInferArchetype(unittest.TestCase):
    def test_archetypes(self):
        cases = {
            SMEArchetype.SQLITE_DATABASE: [_file("pos.sqlite"), _file("x.csv")],
            SMEArchetype.HYBRID_EXCEL_CSV: [_file("a.xlsx", 2), _file("b.csv")],
            SMEArchetype.SINGLE_FLAT_CSV: [_file("ban_hang.csv")],
            SMEArchetype.RELATIONAL_MULTI_CSV: [_file("don.csv"), _file("chi_tiet.csv")],
            SMEArchetype.SINGLE_EXCEL_WORKBOOK: [_file("so.xlsx", 9)],
            SMEArchetype.SMALL_EXCEL_POS: [_file("T1.xlsx", 1), _file("T2.xlsx", 1)],
            SMEArchetype.FULL_RELATIONAL_ERP: [_file(f"t{i}.xlsx", 1) for i in range(7)],
        }
        for expected, files in cases.items():
            with self.subTest(expected=expected.name):
                self.assertIs(SMERegistry.infer_archetype(files), expected)


if __name__ == "__main__":
    _ = unittest.main()
