"""Contract invariants from spec §3.0 and §3.9."""
import unittest

from datamate.contracts import (
    Budget,
    Coverage,
    CoverageState,
    InterpretationKind,
    InterpretationStatus,
    IssueCategory,
    Lifecycle,
    Region,
    Scope,
    ScopeCoverage,
    SourceRef,
    ValueState,
)


def _coverage(*states: CoverageState) -> Coverage:
    scope = Scope("biz")
    return Coverage("op-1", tuple(ScopeCoverage(scope, state) for state in states))


class CoverageRollupTests(unittest.TestCase):
    def test_completed_only_if_every_scope_completed(self):
        done, failed, pending = CoverageState.COMPLETED, CoverageState.FAILED, CoverageState.NOT_STARTED
        self.assertEqual(_coverage(done, done).state, CoverageState.COMPLETED)
        self.assertEqual(_coverage(done, failed).state, CoverageState.PARTIAL)
        self.assertEqual(_coverage(done, pending).state, CoverageState.PARTIAL)
        self.assertEqual(_coverage(failed, failed).state, CoverageState.FAILED)

    def test_no_scopes_means_not_started_never_completed(self):
        self.assertEqual(_coverage().state, CoverageState.NOT_STARTED)


class SourceRefTests(unittest.TestCase):
    def test_rejects_paths_that_escape_or_are_not_business_relative(self):
        for path in ("", "/abs/file.csv", "../other/file.csv", "a/../../b.csv", "sub\\file.csv"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                SourceRef(path, "sheet")

    def test_positions_are_one_based(self):
        SourceRef("sales/2024.xlsx", "sheet", "Sheet1", row=1, column=1)
        for row, column in ((0, 1), (1, 0)):
            with self.subTest(row=row, column=column), self.assertRaises(ValueError):
                SourceRef("sales/2024.xlsx", "sheet", row=row, column=column)

    def test_region_rejects_inverted_or_zero_based_bounds(self):
        with self.assertRaises(ValueError):
            Region(first_row=5, last_row=2)
        with self.assertRaises(ValueError):
            Region(first_col=0)


class ScopeAndBudgetTests(unittest.TestCase):
    def test_empty_source_list_is_ambiguous_and_rejected(self):
        with self.assertRaises(ValueError):
            Scope("biz", sources=())
        self.assertEqual(Scope("biz").sources, "all")

    def test_budget_limits_must_be_positive_when_set(self):
        Budget()
        Budget(max_items=1, max_cells=10, max_wall_ms=500)
        with self.assertRaises(ValueError):
            Budget(max_cells=0)


class FixedValueSetTests(unittest.TestCase):
    """Spec §3.0 fixes these values; they may only be extended, never renamed."""

    def test_fixed_values_are_present(self):
        required = {
            CoverageState: {"not_started", "completed", "partial", "failed"},
            Lifecycle: {"running", "finished"},
            InterpretationStatus: {"candidate", "preferred", "ambiguous", "unknown", "rejected", "invalid"},
            ValueState: {"present", "empty", "unprocessed", "read_failure", "parse_failure"},
            InterpretationKind: {
                "region", "header", "row_role", "sheet_relationship", "view",
                "number", "date", "column_role", "relationship", "conversion",
            },
            IssueCategory: {
                "unsupported_source", "unreadable_source", "resource_limit", "invalid_cursor",
                "validation_required", "corrupt_cache", "storage_exhausted", "internal_error",
            },
        }
        for enum, values in required.items():
            with self.subTest(enum=enum.__name__):
                self.assertLessEqual(values, {member.value for member in enum})


if __name__ == "__main__":
    unittest.main()
