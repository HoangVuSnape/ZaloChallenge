# -*- coding: utf-8 -*-
"""
tests/test_empirical_stress_harness.py
======================================
Comprehensive Empirical Stress Harness for DataQualityAuditor (src/data_prep/invariants.py).
Milestone 1 Iteration 2 Gate Stress Testing by Challenger M1 Iteration 2.

Tests:
1. Extreme Row Counts & Memory / Time Scaling (1k -> 10k -> 100k -> 500k rows).
2. Deeply Nested & Pathological Indices (MultiIndex, FloatIndex with NaN/Inf, DatetimeIndex, CategoricalIndex, Duplicate Index).
3. Deeply Nested & Pathological Columns (MultiIndex columns, 100% duplicate names, 1000 wide columns, non-string columns).
4. Malformed & Boundary Data Types (bytes, dicts, lists, sets, complex, objects, nullable types pd.NA, pd.NaT, np.nan).
5. Adversarial Summary Leakage Cases (special spacing, mixed types, empty DFs, regex edge cases).
6. Adversarial Row Count Integrity (extreme ints, floating point drift, strings, NaNs, Infs, custom objects, negative counts).
7. Adversarial Schema Contract Cases (false positive verification on non-numeric vs numeric columns, lingering units).
"""

import gc
import math
import re
import time
import tracemalloc
from decimal import Decimal
from fractions import Fraction
from typing import Any, Dict, List

import numpy as np
import pandas as pd
import pytest

from src.data_prep.invariants import DataQualityAuditor


# ==============================================================================
# SECTION 1: Deeply Nested & Pathological Indices
# ==============================================================================

class TestPathologicalIndices:
    """Stress tests with non-standard index structures."""

    def test_multiindex_rows_with_duplicates_and_nans(self):
        """MultiIndex on rows containing duplicate level tuples and None/NaN."""
        tuples = [
            ("Shop1", 101, "A"),
            ("Shop1", 101, "A"),  # duplicate
            ("Shop2", None, "B"),  # None level
            ("Shop3", 103, np.nan),  # NaN level
            ("Shop3", 103, "C"),
        ]
        index = pd.MultiIndex.from_tuples(tuples, names=["shop", "id", "code"])
        df = pd.DataFrame(
            {
                "ghi_chú": ["OK", "OK", "Cộng ngày 01/01/2025", "Bình thường", "Tổng cộng"],
                "số_lượng": [10, 20, 30, 40, 50],
            },
            index=index,
        )

        # 1. Leakage check should not crash on MultiIndex with duplicates
        res_l = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res_l["passed"] is False
        assert res_l["leaked_rows"] == 2
        assert len(res_l["samples"]) == 2

        # 2. Schema check should not crash
        res_s = DataQualityAuditor.check_schema_contract(df)
        assert res_s["passed"] is True

    def test_float_index_with_nan_and_infinities(self):
        """Index containing float NaN, +Inf, -Inf."""
        index = pd.Index([0.0, float("nan"), float("inf"), float("-inf"), 1.0])
        df = pd.DataFrame(
            {
                "nội_dung": ["Row 1", "Tổng cộng", "Row 3", "Row 4", "Cộng ngày 02/02"],
                "thành_tiền": [1000.0, 2000.0, 3000.0, 4000.0, 5000.0],
            },
            index=index,
        )

        res_l = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res_l["passed"] is False
        assert res_l["leaked_rows"] == 2

        res_s = DataQualityAuditor.check_schema_contract(df)
        assert res_s["passed"] is True

    def test_categorical_index_with_unused_categories(self):
        """CategoricalIndex with duplicate values and unobserved categories."""
        cat_index = pd.CategoricalIndex(
            ["cat1", "cat2", "cat1"],
            categories=["cat1", "cat2", "cat3", "unused"],
        )
        df = pd.DataFrame(
            {"mô_tả": ["Hàng A", "Hàng B", "Cộng tiền"]},
            index=cat_index,
        )

        res_l = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res_l["passed"] is False
        assert res_l["leaked_rows"] == 1


# ==============================================================================
# SECTION 2: Deeply Nested & Pathological Columns
# ==============================================================================

class TestPathologicalColumns:
    """Stress tests with bizarre column configurations."""

    def test_multiindex_columns(self):
        """MultiIndex column headers."""
        cols = pd.MultiIndex.from_tuples([
            ("sales", "số_lượng"),
            ("sales", "thành_tiền"),
            ("metadata", "ghi_chú"),
        ])
        df = pd.DataFrame(
            [
                [10, 1000.0, "Đơn hàng 1"],
                [20, 2000.0, "Tổng cộng"],
            ],
            columns=cols,
        )

        # Leakage check with MultiIndex columns
        res_l = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res_l["passed"] is False
        assert res_l["leaked_rows"] == 1

        # Schema contract with MultiIndex columns
        res_s = DataQualityAuditor.check_schema_contract(df)
        assert isinstance(res_s["passed"], bool)

    def test_non_string_column_names(self):
        """DataFrame with integer, float, None, tuple, and boolean column names."""
        df = pd.DataFrame(
            [[1, 2, "OK", "Tổng cộng", 5]],
            columns=[0, 1.5, None, ("tuple", "col"), True],
        )

        # Leakage check must handle non-string column headers gracefully
        res_l = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res_l["passed"] is False
        assert res_l["leaked_rows"] == 1

        # Schema check
        res_s = DataQualityAuditor.check_schema_contract(df)
        assert isinstance(res_s["issues"], list)

    def test_all_duplicate_column_names(self):
        """20 duplicate columns with the exact same name."""
        data = [[f"val_{i}_{j}" for j in range(20)] for i in range(5)]
        data[2][5] = "Tổng cộng"
        df = pd.DataFrame(data, columns=["col_dupe"] * 20)

        res_l = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res_l["passed"] is False
        assert res_l["leaked_rows"] == 1

        res_s = DataQualityAuditor.check_schema_contract(df)
        assert res_s["passed"] is False
        assert any("trùng lặp" in iss for iss in res_s["issues"])

    def test_extremely_wide_dataframe(self):
        """1,000 columns wide table."""
        n_cols = 1000
        cols = [f"feature_{i}" for i in range(n_cols)]
        cols[500] = "nội_dung_tổng"
        data = np.zeros((10, n_cols), dtype=object)
        data[3, 500] = "Cộng ngày hôm qua"
        df = pd.DataFrame(data, columns=cols)

        t0 = time.time()
        res_l = DataQualityAuditor.check_zero_summary_leakage(df)
        res_s = DataQualityAuditor.check_schema_contract(df)
        elapsed = time.time() - t0

        assert res_l["passed"] is False
        assert res_l["leaked_rows"] == 1
        assert res_s["passed"] is True
        assert elapsed < 1.0, f"Wide scan took too long: {elapsed:.3f}s"


# ==============================================================================
# SECTION 3: Malformed & Boundary Data Types
# ==============================================================================

class TestBoundaryDataTypes:
    """Stress tests with malformed and exotic object contents."""

    def test_exotic_python_objects_in_columns(self):
        """Columns containing dicts, lists, sets, bytes, Fractions, Decimals."""
        df = pd.DataFrame({
            "dict_col": [{"a": 1}, {"b": 2}, None],
            "list_col": [[1, 2], ["Tổng cộng"], None],
            "bytes_col": [b"abc", b"xyz", None],
            "decimal_col": [Decimal("123.45"), Decimal("678.90"), None],
            "fraction_col": [Fraction(1, 3), Fraction(2, 5), None],
            "custom_obj": [object(), lambda x: x, None],
        })

        # Leakage check converts items to str during regex matching
        res_l = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res_l["passed"] is False
        assert res_l["leaked_rows"] == 1

        # Schema contract should not crash
        res_s = DataQualityAuditor.check_schema_contract(df)
        assert isinstance(res_s["passed"], bool)

    def test_pandas_nullable_types_and_nans(self):
        """Pandas pd.NA, pd.NaT, np.nan, None across various nullable dtypes."""
        df = pd.DataFrame({
            "int_null": pd.Series([1, None, 3], dtype="Int64"),
            "float_null": pd.Series([1.5, np.nan, 3.5], dtype="Float64"),
            "string_null": pd.Series(["Hello", pd.NA, "World"], dtype="string"),
            "boolean_null": pd.Series([True, False, pd.NA], dtype="boolean"),
            "datetime_null": pd.Series([pd.Timestamp("2025-01-01"), pd.NaT, None]),
        })

        res_l = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res_l["passed"] is True
        assert res_l["leaked_rows"] == 0

        res_s = DataQualityAuditor.check_schema_contract(df)
        assert res_s["passed"] is True

    def test_empty_and_zero_shape_dataframes(self):
        """Edge shapes: 0x0, 0x5, 5x0."""
        df_0x0 = pd.DataFrame()
        df_0x5 = pd.DataFrame(columns=["a", "b", "c", "d", "e"])
        df_5x0 = pd.DataFrame(index=range(5))

        for df in (df_0x0, df_0x5, df_5x0):
            res_l = DataQualityAuditor.check_zero_summary_leakage(df)
            assert res_l["passed"] is True
            assert res_l["leaked_rows"] == 0

            res_s = DataQualityAuditor.check_schema_contract(df)
            if len(df.columns) == 0:
                assert res_s["passed"] is False
            else:
                assert res_s["passed"] is True


# ==============================================================================
# SECTION 4: Adversarial Summary Leakage Scenarios
# ==============================================================================

class TestAdversarialSummaryLeakage:
    """Stress tests for summary leakage regex pattern matching."""

    def test_summary_keywords_with_irregular_whitespace(self):
        """Summary keywords with multiple spaces, tabs, and newlines."""
        test_strings = [
            "tổng     cộng",
            "TỔNG\tCỘNG",
            "Tổng \n cộng",
            "Cộng   ngày   05/05/2025",
            "cộng  tiền  hàng",
            "grand    total",
            "tổng\ttháng",
            "cộng   tháng",
        ]
        for s in test_strings:
            df = pd.DataFrame({"col": ["OK", s, "OK"]})
            res = DataQualityAuditor.check_zero_summary_leakage(df)
            assert res["passed"] is False, f"Failed to catch summary string: {repr(s)}"
            assert res["leaked_rows"] == 1

    def test_summary_keywords_with_punctuation_and_enclosing(self):
        """Summary keywords enclosed in brackets, quotes, colon."""
        test_cases = [
            "--- TỔNG CỘNG ---",
            "**Tổng cộng:** 50,000,000",
            "[Cộng ngày 01/01/2025]",
            "'cộng tiền'",
            "(Grand Total)",
        ]
        for s in test_cases:
            df = pd.DataFrame({"col": [s]})
            res = DataQualityAuditor.check_zero_summary_leakage(df)
            assert res["passed"] is False, f"Failed to catch: {s}"
            assert res["leaked_rows"] == 1

    def test_legitimate_words_not_flagged(self):
        """Ensure legitimate business words containing partial substrings are never flagged."""
        legit_strings = [
            "Tổng kho Miền Nam",
            "Công ty Cổ phần Tổng hợp",
            "Cộng thêm đường",
            "Cộng tác viên bán lẻ",
            "Trà sữa thêm kem tổng hợp",
        ]
        df = pd.DataFrame({"col": legit_strings})
        res = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res["passed"] is True, f"False positive on legitimate strings: {res['leaked_patterns']}"
        assert res["leaked_rows"] == 0


# ==============================================================================
# SECTION 5: Adversarial Row Count Integrity
# ==============================================================================

class TestAdversarialRowCountIntegrity:
    """Stress tests for check_row_count_integrity."""

    def test_huge_64bit_row_counts(self):
        """Extremely large row counts (billions) without overflow or float loss."""
        huge_val = 10**15
        res = DataQualityAuditor.check_row_count_integrity(
            original_rows=huge_val,
            cleaned_rows=huge_val - 500,
            pruned_rows=400,
            empty_dropped=100,
        )
        assert res["passed"] is True
        assert res["discrepancy"] == 0

    def test_stats_object_with_custom_attributes(self):
        """Object with .stats attribute (similar to processing pipelines)."""
        class PipelineResult:
            class Stats:
                def __init__(self):
                    self.original_rows = 5000
                    self.cleaned_rows = 4800
                    self.summary_rows_pruned = 150
                    self.empty_rows_dropped = 50
            def __init__(self):
                self.stats = self.Stats()

        res = DataQualityAuditor.check_row_count_integrity(PipelineResult())
        assert res["passed"] is True
        assert res["discrepancy"] == 0

    def test_stats_dict_with_string_numbers(self):
        """Stats dictionary where numbers are formatted as strings."""
        s = {
            "original_rows": "1000",
            "cleaned_rows": "900",
            "pruned_rows": "80",
            "empty_dropped": "20",
        }
        res = DataQualityAuditor.check_row_count_integrity(s)
        assert res["passed"] is True
        assert res["discrepancy"] == 0

    def test_stats_dict_with_arbitrary_garbage(self):
        """Stats dictionary with malformed string values."""
        s = {
            "original_rows": "invalid_number",
            "cleaned_rows": [],
            "pruned_rows": {},
            "empty_dropped": None,
        }
        res = DataQualityAuditor.check_row_count_integrity(s)
        assert isinstance(res["passed"], bool)

    def test_float_precision_edge_cases(self):
        """Floating point row counts with slight epsilon differences."""
        res = DataQualityAuditor.check_row_count_integrity(
            original_rows=100.0,
            cleaned_rows=90.0,
            pruned_rows=10.0,
            empty_dropped=0.0,
        )
        assert res["passed"] is True


# ==============================================================================
# SECTION 6: Adversarial Schema Contract & Unit Detection
# ==============================================================================

class TestAdversarialSchemaContract:
    """Stress tests for check_schema_contract and unit detection."""

    def test_all_attached_unit_variations(self):
        """Every unit listed in LINGERING_UNITS_REGEX directly attached to digits."""
        units = [
            "vnđ", "vnd", "đ", "k", "K", "triệu", "tỷ", "tr", "kg", "g",
            "ly", "hộp", "chai", "lon", "cái", "gói", "bịch", "đĩa", "tô",
            "suất", "phần", "bát", "chén", "thùng", "lốc", "cuộn", "bó", "cây", "bao"
        ]
        for u in units:
            val_unspaced = f"15{u}"
            val_spaced = f"15 {u}"
            df = pd.DataFrame({"số_lượng": [val_unspaced, val_spaced]})
            res = DataQualityAuditor.check_schema_contract(df)
            assert res["passed"] is False, f"Failed to detect attached unit '{u}': {res['issues']}"
            assert any("dính chữ/đơn vị" in iss for iss in res["issues"])

    def test_numeric_columns_with_clean_numeric_data(self):
        """Clean floats and ints in numeric-intent columns must pass 100%."""
        df = pd.DataFrame({
            "thành_tiền": [10000.0, -5000.0, 0.0, np.nan],
            "số_lượng": [1, 2, 0, 999],
            "đơn_giá": [1500.5, 2000.0, 0.0, 100000.0],
            "chiết_khấu": [0.0, 0.05, 0.1, 0.0],
        })
        res = DataQualityAuditor.check_schema_contract(df)
        assert res["passed"] is True, f"Unexpected failure on clean numeric columns: {res['issues']}"

    def test_numeric_intent_detection(self):
        """Comprehensive verification of is_numeric_column_intent."""
        positive_cases = [
            "số lượng", "số_lượng", "so_luong", "soluong", "sl", "sl_ban",
            "đơn giá", "don_gia", "dongia", "giá", "gia",
            "thành tiền", "thành_tiền", "thanh_tien", "tien_hang",
            "tổng cộng", "tong_tien", "tổng tiền",
            "chiết khấu", "chiet_khau", "ck",
            "trị giá", "tri_gia", "trigia",
            "nợ", "phí", "phi_van_chuyen",
        ]
        for col in positive_cases:
            assert DataQualityAuditor.is_numeric_column_intent(col) is True, f"Failed positive on '{col}'"

        negative_cases = [
            "thời gian", "thoi_gian", "ngày giao dịch", "giao_dịch",
            "hình thức thanh toán", "phương thức", "cách hoàn",
            "trạng thái", "ghi chú", "ghi_chu",
            "mã đơn hàng", "ma_khach_hang", "mã_sp",
            "lượt giao", "đơn vị tiền tệ", "loại tiền", "loại_tiền",
            "tên khách hàng", "địa chỉ",
        ]
        for col in negative_cases:
            assert DataQualityAuditor.is_numeric_column_intent(col) is False, f"False positive on '{col}'"


# ==============================================================================
# SECTION 7: Scale, Memory & Performance Benchmarking (500,000 Rows)
# ==============================================================================

class TestScaleAndMemoryStress:
    """Stress tests on massive synthetic datasets up to 500k rows."""

    def test_memory_and_runtime_scaling(self):
        """
        Verify that auditing scales linearly and memory is released properly.
        Tests 1k, 10k, 100k, and 500k rows.
        Peak memory must remain reasonable (< 750MB) and runtime < 10.0s for 500k rows.
        """
        gc.collect()
        tracemalloc.start()

        sizes = [1_000, 10_000, 100_000, 500_000]
        timings = {}

        for n in sizes:
            # Generate synthetic DataFrame with realistic mixed data
            df = pd.DataFrame({
                "mã_đơn": [f"ORD_{i:07d}" for i in range(n)],
                "khách_hàng": ["Nguyễn Văn A", "Trần Thị B", "Lê Văn C", None] * (n // 4),
                "số_lượng": np.random.randint(1, 50, size=n).astype(float),
                "đơn_giá": np.random.uniform(10_000, 500_000, size=n),
                "ghi_chú": ["Đã thanh toán", "Giao hàng nhanh", "Hàng dễ vỡ", None] * (n // 4),
            })
            # Inject exactly 2 leaked summary rows
            df.iloc[n // 3, df.columns.get_loc("ghi_chú")] = "Cộng ngày 15/05/2025"
            df.iloc[2 * (n // 3), df.columns.get_loc("khách_hàng")] = "Tổng cộng"

            t0 = time.time()
            res_l = DataQualityAuditor.check_zero_summary_leakage(df)
            res_s = DataQualityAuditor.check_schema_contract(df)
            elapsed = time.time() - t0

            timings[n] = elapsed

            assert res_l["passed"] is False, f"Failed to catch leak at n={n}"
            assert res_l["leaked_rows"] == 2
            assert res_s["passed"] is True, f"Schema issues at n={n}: {res_s['issues']}"

            del df
            gc.collect()

        current_mem, peak_mem = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        peak_mb = peak_mem / (1024 * 1024)

        # Assertions on performance
        assert timings[500_000] < 10.0, f"500k audit too slow: {timings[500_000]:.2f}s"
        assert peak_mb < 750.0, f"Peak memory exceeded limit: {peak_mb:.1f}MB"
