# -*- coding: utf-8 -*-
"""Tests for Slice 4: DuckDB+LunarCalendar Sandbox, AbstainDecisionEngine, consensus, and manifest compliance."""
from __future__ import annotations

from pathlib import Path
import pandas as pd
import pytest

from src.inference.abstain import AbstainDecisionEngine, ActionType, ConsensusEvaluator
from src.inference.executor import PythonSandbox
from src.inference.llm_engine import extract_thinking_and_code, validate_manifest


def test_sandbox_exposes_duckdb_con_and_lunar_calendar(tmp_path):
    cal_csv = tmp_path / "calendar.csv"
    cal_csv.write_text(
        "date,weekday,lunar_day,lunar_month,lunar_year,lunar_leap,holiday\n"
        "2026-01-11,7,23,12,2025,False,\n"
        "2026-02-26,4,10,1,2026,False,\n",
        encoding="utf-8",
    )
    dfs = {
        "v_sales": pd.DataFrame({
            "order_id": ["O1", "O2", "O3"],
            "order_date": ["2026-01-11", "2026-02-01", "2026-02-26"],
            "total_amount": [100000.0, 250000.0, 50000.0],
            "is_valid_revenue": [True, True, False],
        })
    }
    sandbox = PythonSandbox(timeout=20)
    code = """
s, e = cal.get_tet_range(2026)
rev = con.execute("SELECT SUM(total_amount) FROM v_sales WHERE is_valid_revenue = TRUE AND order_date BETWEEN ? AND ?", [s, e]).fetchone()[0]
output("number", int(rev))
"""
    res, err = sandbox.execute(code, dfs, "2026-05-01", calendar_path=str(cal_csv))
    assert err is None
    assert res == {"type": "number", "answer": 350000}


def test_abstain_engine_uses_official_answer_key_and_expected_payoff():
    # High confidence -> ANSWER using official "answer" field (not "value")
    dec_ans = AbstainDecisionEngine.evaluate_decision(c=0.8, u=0.0)
    assert dec_ans.action == ActionType.ANSWER
    rec_ans = AbstainDecisionEngine.format_submission_line("q1", dec_ans, answer_value=42000, answer_type="number")
    assert rec_ans == {"id": "q1", "type": "number", "answer": 42000}

    # Borderline -> ABSTAIN (0 payoff > negative expected payoff)
    dec_abs = AbstainDecisionEngine.evaluate_decision(c=0.45, u=0.0)
    assert dec_abs.action == ActionType.ABSTAIN
    assert AbstainDecisionEngine.format_submission_line("q2", dec_abs) == {"id": "q2", "type": "abstain"}

    # High unanswerable probability -> UNANSWERABLE
    dec_un = AbstainDecisionEngine.evaluate_decision(c=0.1, u=0.8)
    assert dec_un.action == ActionType.UNANSWERABLE
    assert AbstainDecisionEngine.format_submission_line("q3", dec_un) == {"id": "q3", "type": "unanswerable"}


def test_consensus_abstains_on_split_candidates():
    # 3 conflicting executions -> low consensus confidence -> safe abstain
    candidates = [
        {"type": "number", "answer": 100},
        {"type": "number", "answer": 200},
        {"type": "number", "answer": 300},
    ]
    decided = ConsensusEvaluator.decide("q_split", candidates)
    assert decided["record"] == {"id": "q_split", "type": "abstain"}

    # 2/3 agree -> confident answer
    candidates2 = [
        {"type": "number", "answer": 500000},
        {"type": "number", "answer": 500000},
        {"type": "number", "answer": 450000},
    ]
    decided2 = ConsensusEvaluator.decide("q_ok", candidates2)
    assert decided2["record"] == {"id": "q_ok", "type": "number", "answer": 500000}


def test_extract_thinking_and_code_preserves_untruncated_think():
    raw = "<think>\nBước 1: lọc đơn hợp lệ.\nBước 2: cộng Thành tiền.\n</think>\n```python\noutput('number', 123)\n```"
    thinking, code = extract_thinking_and_code(raw)
    assert "Bước 1: lọc đơn hợp lệ." in thinking
    assert code.strip() == "output('number', 123)"


def test_validate_manifest_enforces_15b_and_cutoff_date(tmp_path):
    m = tmp_path / "manifest.toml"
    m.write_text(
        """
[select]
coder = "qwen3-16b"

[[model]]
name = "qwen3-16b"
role = "coder"
status = "selected"
source = "https://huggingface.co/Qwen/Test"
revision = "abc123"
release_date = "2025-05-01"
licence = "Apache-2.0"
params_b = 16.0
path = "models/test"
""",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="15"):
        validate_manifest(str(m), check_weights=False)
