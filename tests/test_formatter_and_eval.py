# -*- coding: utf-8 -*-
"""Tests for AnswerFormatter, official Evaluation.md matching rules, and PA scoring."""
from __future__ import annotations

import pytest

from src.inference.formatter import AnswerFormatter, compare_answers, normalize_eval_string
from src.utils.scoring import calculate_score


def test_fmt_number_preserves_decimals_and_parses_vn_thousands():
    fmt = AnswerFormatter()

    assert fmt.format({"type": "number", "answer": 12.34}, "q1")["answer"] == 12.34
    assert fmt.format({"type": "number", "answer": "12.34"}, "q2")["answer"] == 12.34
    assert fmt.format({"type": "number", "answer": 48250000.0}, "q3")["answer"] == 48250000
    assert fmt.format({"type": "number", "answer": "1.500.000"}, "q4")["answer"] == 1500000
    assert fmt.format({"type": "number", "answer": "48,250,000"}, "q5")["answer"] == 48250000
    assert fmt.format({"type": "number", "answer": "-500.000"}, "q6")["answer"] == -500000
    assert fmt.format({"type": "number", "answer": 3.456}, "q7")["answer"] == 3.46


def test_fmt_percent_does_not_corrupt_sub_one_percent():
    fmt = AnswerFormatter()

    assert fmt.format({"type": "percent", "answer": 0.5}, "q1")["answer"] == 0.5
    assert fmt.format({"type": "percent", "answer": -0.25}, "q2")["answer"] == -0.25
    assert fmt.format({"type": "percent", "answer": "-12.456%"}, "q3")["answer"] == -12.46
    assert fmt.format({"type": "percent", "answer": 0.0}, "q4")["answer"] == 0.0


def test_string_normalization_keeps_diacritics_and_strips_punctuation():
    assert normalize_eval_string("Sting dâu - 330ml!") == "sting dâu 330ml"
    assert normalize_eval_string("Cà  phê\tsữa") == "cà phê sữa"

    assert compare_answers(
        {"type": "string", "answer": "Sting dâu - 330ml"},
        {"type": "string", "answer": "sting dâu 330ml"},
    )
    assert not compare_answers(
        {"type": "string", "answer": "sting dau 330ml"},
        {"type": "string", "answer": "sting dâu 330ml"},
    )


def test_table_comparison_uses_normalized_columns_and_row_set():
    pred = {
        "type": "table",
        "answer": {
            "columns": ["Tên hàng", "Doanh thu!"],
            "rows": [
                ["Bạc xỉu", 200000],
                ["Cà phê sữa", 350000.0],
            ],
        },
    }
    true = {
        "type": "table",
        "answer": {
            "columns": ["tên hàng", "doanh thu"],
            "rows": [
                ["CÀ PHÊ SỮA", 350000],
                ["Bạc xỉu", 200000],
            ],
        },
    }
    assert compare_answers(pred, true)


def test_unanswerable_allows_omitted_reason_and_pa_scoring():
    fmt = AnswerFormatter()
    rec = fmt.format({"type": "unanswerable"}, "q_u")
    assert rec["type"] == "unanswerable"

    gts = [
        {"id": "q1", "type": "number", "answer": 100},
        {"id": "q2", "type": "percent", "answer": 0.5},
        {"id": "q3", "type": "unanswerable"},
        {"id": "q4", "type": "string", "answer": "A"},
    ]
    preds = [
        {"id": "q1", "type": "number", "answer": 100},     # +1
        {"id": "q2", "type": "percent", "answer": 0.5},    # +1
        {"id": "q3", "type": "number", "answer": 0},       # -1 (answered unanswerable)
        {"id": "q4", "type": "abstain"},                   # 0
    ]
    metrics = calculate_score(preds, gts)
    assert metrics["score"] == 1
    assert metrics["pa"] == pytest.approx(0.25)


def test_fmt_date_and_numpy_scalars_are_json_strict():
    import json
    import numpy as np
    import pandas as pd

    fmt = AnswerFormatter()
    assert fmt.format({"type": "date", "answer": pd.Timestamp("2026-08-15 00:00:00")}, "d1")["answer"] == "2026-08-15"
    assert fmt.format({"type": "date", "answer": "2026-8-5T09:15:00"}, "d2")["answer"] == "2026-08-05"
    assert fmt.format({"type": "date", "answer": "9/2025"}, "d3")["answer"] == "2025-09"
    assert fmt.format({"type": "date", "answer": "not-a-date"}, "d4")["type"] == "abstain"

    tbl = fmt.format(
        {
            "type": "table",
            "answer": {
                "columns": ["ten", "sl", "dt"],
                "rows": [["Cà phê", np.int64(5), np.float64(125000.0)]],
            },
        },
        "t1",
    )
    assert json.loads(json.dumps(tbl))["answer"]["rows"] == [["Cà phê", 5, 125000]]


def test_compare_answers_supports_official_aliases_for_string_list_table():
    assert compare_answers(
        {"type": "string", "answer": "SP0001"},
        {"type": "string", "answer": "Xi măng Hà Tiên", "alias": ["SP0001"]},
    )
    assert compare_answers(
        {"type": "list", "answer": ["SP0003", "Trà đào"]},
        {"type": "list", "answer": ["Cà phê sữa", "Trà đào"], "alias": [["SP0003"], []]},
    )
    assert compare_answers(
        {
            "type": "table",
            "answer": {
                "columns": ["khach_hang", "so_tien_no"],
                "rows": [["KH0056", 90000], ["Mai Trang Dũng", 174667]],
            },
        },
        {
            "type": "table",
            "answer": {
                "columns": ["khach_hang", "so_tien_no"],
                "rows": [["Mai Trang Dũng", 174667], ["Lưu Hà An", 90000]],
            },
            "alias": [["KH0190"], ["KH0056", "Luu Ha An"]],
        },
    )


def test_validate_submission_rejects_malformed_types():
    from scripts.run_stage3_inference import validate_submission

    qs = [{"id": "q1"}, {"id": "q2"}, {"id": "q3"}]
    assert validate_submission(
        [
            {"id": "q1", "type": "number", "answer": 100},
            {"id": "q2", "type": "date", "answer": "2026-08-15"},
            {"id": "q3", "type": "unanswerable"},
        ],
        qs,
    )
    assert not validate_submission([{"id": "q1", "type": "number", "answer": True}], qs)
    assert not validate_submission([{"id": "q2", "type": "date", "answer": "15/08/2026"}], qs)
