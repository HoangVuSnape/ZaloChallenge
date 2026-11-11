# -*- coding: utf-8 -*-
"""Tests for Slice 5: DataMateAgent end-to-end orchestration, consensus/abstain,
read-only /data -> /tmp cache handling, and /result/submission.jsonl + /result/logs/ contract."""
from __future__ import annotations

import json
from pathlib import Path
from typing import List

import pandas as pd

from src.inference.agent import DataMateAgent
from src.inference.run_predict import run_pipeline


class StubEngine:
    """Deterministic stub implementing TextGenerator for public-seam E2E testing."""

    def __init__(self, responses: List[str]):
        self.responses = list(responses)
        self.prompts_seen: List[str] = []

    def generate(self, prompt: str, temperature: float = 0.0, n: int = 1, seed: int = 42) -> List[str]:
        self.prompts_seen.append(prompt)
        if n == 1:
            return [self.responses[0]]
        return [self.responses[i % len(self.responses)] for i in range(n)]


def _setup_mock_data_dir(tmp_path: Path) -> Path:
    data_dir = tmp_path / "ro_data"
    shop_dir = data_dir / "data" / "shop_alpha"
    shop_dir.mkdir(parents=True)

    pd.DataFrame({
        "Mã đơn": ["HD01", "HD02", "HD03"],
        "Ngày": ["10/05/2026", "12/05/2026", "15/05/2026"],
        "Tên hàng": ["Cà phê sữa", "Bạc xỉu", "Trà đào"],
        "Số lượng": [2, 1, 1],
        "Thành tiền": ["60.000đ", "35.000đ", "40.000đ"],
        "Trạng thái": ["Hoàn thành", "Hoàn thành", "Huỷ"],
    }).to_csv(shop_dir / "ban_hang.csv", index=False, encoding="utf-8-sig")

    (shop_dir / "README.md").write_text("Cửa hàng mẫu Team_TVD.", encoding="utf-8")
    (data_dir / "rulebook.md").write_text(
        "# Rulebook Split\n## 1. Đơn hàng và doanh thu\nBỏ đơn huỷ và trả hàng.\n"
        "### Shop Alpha Custom\nQuy tắc riêng unseen domain.\n"
        "## 9. Đáp án và chấm điểm\nnumber là VND.\n",
        encoding="utf-8",
    )
    (data_dir / "calendar.csv").write_text(
        "date,weekday,lunar_day,lunar_month,lunar_year,lunar_leap,holiday\n"
        "2026-05-10,7,24,3,2026,False,\n",
        encoding="utf-8",
    )
    q = {"id": "q_e2e_1", "business_id": "shop_alpha", "question": "Doanh thu thang 5/2026 cua Shop Alpha?", "as_of_date": "2026-05-20"}
    (data_dir / "questions.jsonl").write_text(json.dumps(q, ensure_ascii=False) + "\n", encoding="utf-8")
    return data_dir


def test_agent_executes_lakehouse_prompt_and_emits_required_log_fields(tmp_path, monkeypatch):
    data_dir = _setup_mock_data_dir(tmp_path)
    cache_dir = tmp_path / "tmp_cache"
    monkeypatch.setenv("DATAMATE_CACHE_DIR", str(cache_dir))

    engine = StubEngine([
        "<think>\nKiểm tra doanh thu hợp lệ từ v_sales.\n</think>\n"
        "```python\n"
        "res = con.execute(\"SELECT SUM(total_amount) FROM v_sales WHERE is_valid_revenue = TRUE\").fetchone()[0]\n"
        "output('number', int(round(res)))\n"
        "```"
    ])
    agent = DataMateAgent(
        model_path="unused",
        data_root=str(data_dir / "data"),
        rulebook_path=str(data_dir / "rulebook.md"),
        calendar_path=str(data_dir / "calendar.csv"),
        engine=engine,
        n_consistency=1,
    )
    out = agent.answer_with_log({
        "id": "q_e2e_1",
        "business_id": "shop_alpha",
        "question": "Doanh thu thang 5/2026 cua Shop Alpha?",
        "as_of_date": "2026-05-20",
    })
    assert out["submission"] == {"id": "q_e2e_1", "type": "number", "answer": 95000}
    log = out["log"]
    assert log["id"] == "q_e2e_1"
    assert isinstance(log["elapsed_ms"], int) and log["elapsed_ms"] >= 0
    assert "Kiểm tra doanh thu hợp lệ từ v_sales." in log["thinking"]
    assert "v_sales" in log["code"]
    assert log["output"] == 95000
    assert (cache_dir / "shop_alpha").exists()
    # Prompts included dynamic rulebook & Shop Alpha section
    assert "Shop Alpha Custom" in engine.prompts_seen[0]


def test_run_pipeline_writes_submission_and_per_question_logs_offline(tmp_path, monkeypatch):
    data_dir = _setup_mock_data_dir(tmp_path)
    result_dir = tmp_path / "result"
    cache_dir = tmp_path / "tmp_cache"
    monkeypatch.setenv("DATAMATE_CACHE_DIR", str(cache_dir))

    engine = StubEngine([
        "<think>Tính tổng v_sales hợp lệ</think>\n```python\n"
        "val = con.execute('SELECT SUM(total_amount) FROM v_sales WHERE is_valid_revenue').fetchone()[0]\n"
        "output('number', int(val))\n```"
    ])
    summary = run_pipeline(
        data_dir=str(data_dir),
        result_dir=str(result_dir),
        model_path="unused",
        engine=engine,
        n_consistency=1,
    )
    assert summary["processed"] == 1
    sub_lines = [json.loads(line) for line in (result_dir / "submission.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    assert sub_lines == [{"id": "q_e2e_1", "type": "number", "answer": 95000}]
    log_file = result_dir / "logs" / "q_e2e_1.json"
    assert log_file.exists()
    log_obj = json.loads(log_file.read_text(encoding="utf-8"))
    assert log_obj["id"] == "q_e2e_1"
    assert log_obj["answer"] == {"type": "number", "answer": 95000}
    assert log_obj["thinking"] is not None
    assert log_obj["code"] is not None
    assert log_obj["output"] == 95000
