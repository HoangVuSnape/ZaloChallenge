# -*- coding: utf-8 -*-
"""
build_dataset.py
================
Stage 1c: Tạo SFT training & shop-disjoint validation dataset từ validated traces.
Khớp 100% format prompt lúc inference (`DataMateAgent._build_prompt`), đảm bảo:
  - Không bao giờ rò rỉ đáp án vào prompt.
  - Chia tập `train` và `val` tách rời hoàn toàn theo `business_id` (zero shop leakage).
  - Sinh định dạng ChatML (`messages`) + `prompt`/`completion` kèm `<think>...</think>` và code.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
os.chdir(PROJECT_ROOT)

from src.context.rulebook_parser import RulebookParser
from src.context.shop_card import ShopCardBuilder
from src.data_prep.entity_linker import EntityLinker
from src.data_prep.lakehouse import LakehouseStore
from src.inference.agent import PROMPT_TEMPLATE
from src.utils.config import cfg
from src.utils.vn_normalize import safe_preprocess_question


def load_jsonl(path: str) -> List[dict]:
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return records


def build_dataset(
    validated_traces_path: str,
    output_path: str = cfg.TRAIN_DATASET_PATH,
    val_output_path: Optional[str] = cfg.VAL_DATASET_PATH,
    data_root: str = cfg.TRAIN_DATA_ROOT,
    rulebook_path: str = cfg.RULEBOOK_TRAIN,
    lakehouse_dir: Optional[str] = None,
    min_code_lines: int = 2,
    val_ratio: float = 0.2,
    seed: int = 42,
) -> Dict[str, object]:
    """Build shop-disjoint train & val JSONL datasets with ChatML + <think> completions."""
    traces = load_jsonl(validated_traces_path)
    valid = [t for t in traces if t.get("validated") is True]

    lakehouse = LakehouseStore(lakehouse_dir=lakehouse_dir)
    rb_parser = RulebookParser(rulebook_path) if os.path.exists(rulebook_path) else RulebookParser(None)
    shop_cache: Dict[str, tuple] = {}

    records: List[dict] = []
    skipped = 0

    for trace in valid:
        code = str(trace.get("code", "")).strip()
        if len(code.splitlines()) < min_code_lines:
            skipped += 1
            continue

        bid = trace["business_id"]
        if bid not in shop_cache:
            try:
                dfs, readme, table_roles = lakehouse.get_shop_bundle(bid, data_root, include_canonical_views=True)
                card = ShopCardBuilder.build(bid, dfs, readme, table_roles=table_roles, max_chars=5500)
                shop_cache[bid] = (dfs, readme, card)
            except Exception:
                shop_cache[bid] = ({}, "", {
                    "business_id": bid,
                    "all_tables_norm": set(),
                    "all_columns_norm": set(),
                    "prompt_text": f"# Shop Card: {bid}",
                    "date_min": None,
                    "date_max": None,
                })

        dfs, readme, card = shop_cache[bid]
        q_raw = trace["question"]
        as_of = trace["as_of_date"]
        norm_info = safe_preprocess_question(q_raw)

        rules_text = rb_parser.select_rules(
            question=f"{q_raw} {norm_info['normalized']}",
            readme=readme,
            table_hints=" ".join(card.get("all_tables_norm", ())) + " " + " ".join(card.get("all_columns_norm", ())),
            max_chars=5000,
        )
        entity_candidates = EntityLinker.find_candidates(q_raw, dfs, top_k=6) if dfs else []
        gap_warnings = ShopCardBuilder.detect_question_gaps(q_raw, as_of, card)

        hint_lines: List[str] = []
        if norm_info["parsed_amounts"]:
            hint_lines.append("Số/tiền trong câu: " + ", ".join(f"{a['span']}={a['value']}" for a in norm_info["parsed_amounts"]))
        if norm_info["teencode_hints"]:
            hint_lines.append("Gợi ý viết tắt: " + "; ".join(norm_info["teencode_hints"]))
        if entity_candidates:
            hint_lines.append("Thực thể khớp trong dữ liệu: " + "; ".join(f"`{c['value']}` ({c['column']})" for c in entity_candidates))
        if gap_warnings:
            hint_lines.extend(gap_warnings)

        prompt = PROMPT_TEMPLATE.format(
            rules=rules_text,
            shop_card=card["prompt_text"],
            question_raw=norm_info["raw"],
            question_norm=norm_info["normalized"],
            as_of_date=as_of,
            hints_block="\n".join(hint_lines) if hint_lines else "(Không có gợi ý bổ sung)",
        )

        thinking = str(trace.get("thinking", "")).strip() or "Phân tích bảng sạch trong Lakehouse và tính đáp án theo rulebook."
        completion = f"<think>\n{thinking}\n</think>\n\n```python\n{code}\n```"

        records.append({
            "id": trace["id"],
            "business_id": bid,
            "answer_type": trace.get("expected_type", ""),
            "prompt": prompt,
            "completion": completion,
            "messages": [
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": completion},
            ],
        })

    # Group split by business_id
    all_bids = sorted({r["business_id"] for r in records})
    rng = random.Random(seed)
    shuffled_bids = list(all_bids)
    rng.shuffle(shuffled_bids)

    if len(all_bids) >= 2 and val_ratio > 0 and val_output_path:
        n_val_shops = max(1, int(round(len(all_bids) * val_ratio)))
        n_val_shops = min(n_val_shops, len(all_bids) - 1)
        val_bids = set(shuffled_bids[:n_val_shops])
    else:
        val_bids = set()

    train_recs = [r for r in records if r["business_id"] not in val_bids]
    val_recs = [r for r in records if r["business_id"] in val_bids]

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        for r in train_recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    if val_output_path:
        os.makedirs(os.path.dirname(val_output_path) or ".", exist_ok=True)
        with open(val_output_path, "w", encoding="utf-8") as f:
            for r in val_recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    type_counts = Counter(r["answer_type"] for r in records)
    print(f"[BuildDataset] Validated={len(valid)}, Kept={len(records)} (skipped_short={skipped})")
    print(f"  Train: {len(train_recs)} mẫu ({len(all_bids) - len(val_bids)} shops) -> {output_path}")
    if val_output_path:
        print(f"  Val  : {len(val_recs)} mẫu ({len(val_bids)} shops) -> {val_output_path}")
    print(f"  Types: {dict(type_counts)}")

    return {
        "train_count": len(train_recs),
        "val_count": len(val_recs),
        "train_path": output_path,
        "val_path": val_output_path,
        "val_shops": sorted(val_bids),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--traces", default=cfg.SYNTHETIC_TRACES_PATH.replace(".jsonl", "_validated.jsonl"))
    parser.add_argument("--output", default=cfg.TRAIN_DATASET_PATH)
    parser.add_argument("--val-output", default=cfg.VAL_DATASET_PATH)
    parser.add_argument("--val-ratio", type=float, default=0.2)
    args = parser.parse_args()
    build_dataset(args.traces, args.output, args.val_output, val_ratio=args.val_ratio)
