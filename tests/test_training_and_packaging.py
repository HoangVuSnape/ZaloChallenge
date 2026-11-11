# -*- coding: utf-8 -*-
"""Tests for Slice 6: Stage 1 build_dataset zero-leakage group split,
teacher provider routing, manifest SHA-256 builder, and Docker Team_TVD packaging."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.data_prep.build_dataset import build_dataset
from src.data_prep.generate_traces import resolve_teacher_config
from training_code.generate_manifest import build_data_manifest


def test_resolve_teacher_config_auto_detects_provider(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-test-key")
    monkeypatch.setenv("TEACHER_PROVIDER", "auto")
    prov, key, model, base_url = resolve_teacher_config()
    assert prov == "openrouter"
    assert key == "or-test-key"
    assert "openrouter.ai" in base_url

    monkeypatch.setenv("GEMINI_API_KEY", "gem-test-key")
    monkeypatch.setenv("TEACHER_PROVIDER", "gemini")
    prov2, key2, model2, _ = resolve_teacher_config()
    assert prov2 == "gemini"
    assert key2 == "gem-test-key"
    assert "gemini" in model2.lower()


def test_build_dataset_uses_disjoint_shop_splits_and_no_answer_leakage(tmp_path):
    data_root = tmp_path / "data"
    for bid in ("biz_a", "biz_b", "biz_c", "biz_d", "biz_e"):
        sd = data_root / bid
        sd.mkdir(parents=True)
        pd.DataFrame({
            "Mã đơn": ["D1"],
            "Ngày": ["2026-01-10"],
            "Thành tiền": [50000.0],
        }).to_csv(sd / "sales.csv", index=False)

    rb = tmp_path / "rulebook.md"
    rb.write_text("# Rulebook\n## 1. Doanh thu\nBỏ huỷ.\n", encoding="utf-8")

    traces_path = tmp_path / "traces_validated.jsonl"
    secret_marker = "SECRET_GOLD_ANSWER_9876543"
    rows = []
    for i, bid in enumerate(("biz_a", "biz_b", "biz_c", "biz_d", "biz_e")):
        rows.append({
            "id": f"q_{i}",
            "business_id": bid,
            "question": f"Doanh thu shop {bid}?",
            "as_of_date": "2026-01-31",
            "expected_type": "number",
            "expected_answer": secret_marker if i == 0 else 50000,
            "thinking": "Lọc v_sales hợp lệ rồi cộng total_amount.",
            "code": "val = 50000\n# line 2\noutput('number', val)",
            "validated": True,
        })
    traces_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")

    train_out = tmp_path / "train_ds.jsonl"
    val_out = tmp_path / "val_ds.jsonl"
    summary = build_dataset(
        validated_traces_path=str(traces_path),
        output_path=str(train_out),
        val_output_path=str(val_out),
        data_root=str(data_root),
        rulebook_path=str(rb),
        lakehouse_dir=str(tmp_path / "lh"),
        val_ratio=0.2,
    )
    assert summary["train_count"] + summary["val_count"] == 5
    train_recs = [json.loads(l) for l in train_out.read_text(encoding="utf-8").splitlines() if l.strip()]
    val_recs = [json.loads(l) for l in val_out.read_text(encoding="utf-8").splitlines() if l.strip()]

    train_bids = {r["business_id"] for r in train_recs}
    val_bids = {r["business_id"] for r in val_recs}
    assert train_bids.isdisjoint(val_bids)
    for r in train_recs + val_recs:
        assert secret_marker not in r["prompt"]
        assert "<think>" in r["completion"]


def test_build_data_manifest_computes_sha256_and_counts(tmp_path):
    ds = tmp_path / "train.jsonl"
    ds.write_text('{"id":"1"}\n{"id":"2"}\n', encoding="utf-8")
    manifest = build_data_manifest([str(ds)], output_path=str(tmp_path / "data_manifest.json"))
    assert len(manifest["datasets"]) == 1
    entry = manifest["datasets"][0]
    assert entry["record_count"] == 2
    assert len(entry["sha256"]) == 64


def test_docker_and_submission_files_conform_to_team_tvd_contract():
    root = Path(__file__).resolve().parent.parent
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    assert "FROM vllm/vllm-openai:v0.10.1.1" in dockerfile
    assert "ENTRYPOINT []" in dockerfile
    assert "HF_HUB_OFFLINE=1" in dockerfile
    assert "NCCL_P2P_DISABLE=1" in dockerfile
    assert "nvidia-nccl-cu12==2.27.7" in dockerfile

    predict_sh = (root / "predict.sh").read_text(encoding="utf-8")
    assert "src.inference.run_predict" in predict_sh
    assert "/tmp/datamate_lakehouse" in predict_sh

    dockerignore = (root / ".dockerignore").read_text(encoding="utf-8")
    assert "training_code/data" not in dockerignore
    assert "team_tvd" in (root / "README.md").read_text(encoding="utf-8").lower()
