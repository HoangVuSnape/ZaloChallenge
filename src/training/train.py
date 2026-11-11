# -*- coding: utf-8 -*-
"""
train.py
========
Stage 2: QLoRA Fine-tuning (Unsloth-first with Transformers+PEFT fallback)
cho mô hình <= 15B (mặc định Qwen/Qwen3-8B, hỗ trợ Qwen/Qwen3-14B).

Tính năng chính:
  - Hỗ trợ ChatML `messages` và `prompt` + `completion` có `<think>...</think>`.
  - Đọc tập `val` tách rời theo `business_id` (`--val-dataset`) để chống data leakage.
  - Hỗ trợ `--merge-export` để xuất weights 16-bit BF16 vào `models/` cho vLLM offline.
  - Xuất log huấn luyện vào `training_code/logs/train_metrics.json`.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.utils.config import cfg


def load_jsonl(path: str) -> List[dict]:
    records: List[dict] = []
    if not path or not os.path.exists(path):
        return records
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return records


def split_records_by_business(
    records: List[dict],
    val_ratio: float = 0.2,
    seed: int = 42,
) -> Tuple[List[dict], List[dict]]:
    """Fallback group split by business_id when no pre-built val_dataset.jsonl is present."""
    if not records:
        return [], []
    bids = sorted({str(r.get("business_id", f"_idx_{i}")) for i, r in enumerate(records)})
    if len(bids) < 2:
        return list(records), []
    rng = random.Random(seed)
    shuffled = list(bids)
    rng.shuffle(shuffled)
    n_val_bids = max(1, round(len(shuffled) * val_ratio))
    if n_val_bids >= len(shuffled):
        n_val_bids = len(shuffled) - 1
    val_bids = set(shuffled[:n_val_bids])
    train_recs = [r for i, r in enumerate(records) if str(r.get("business_id", f"_idx_{i}")) not in val_bids]
    val_recs = [r for i, r in enumerate(records) if str(r.get("business_id", f"_idx_{i}")) in val_bids]
    return train_recs, val_recs


def format_sft_example(sample: dict, tokenizer: Any = None) -> str:
    """Render one training sample to ChatML string while preserving `<think>` blocks."""
    eos = getattr(tokenizer, "eos_token", None) or "<|im_end|>"
    messages = sample.get("messages")
    if messages and tokenizer is not None and hasattr(tokenizer, "apply_chat_template"):
        try:
            rendered = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=False,
            )
            assistant_text = next(
                (str(m.get("content", "")) for m in reversed(messages) if m.get("role") == "assistant"),
                "",
            )
            if "<think>" not in assistant_text or "<think>" in rendered:
                return rendered
        except Exception:
            pass

    if messages:
        parts: List[str] = []
        for m in messages:
            role = m.get("role", "user")
            content = str(m.get("content", "")).strip()
            parts.append(f"<|im_start|>{role}\n{content}<|im_end|>")
        return "\n".join(parts)

    if "prompt" in sample and "completion" in sample:
        prompt_text = str(sample["prompt"]).strip()
        comp_text = str(sample["completion"]).strip()
        return (
            f"<|im_start|>user\n{prompt_text}<|im_end|>\n"
            f"<|im_start|>assistant\n{comp_text}<|im_end|>"
        )

    # Legacy Alpaca compatibility fallback
    instruction = str(sample.get("instruction", "")).strip()
    inp = str(sample.get("input", "")).strip()
    out = str(sample.get("output", "")).strip()
    user_block = f"{instruction}\n\n{inp}".strip() if inp else instruction
    return f"<|im_start|>user\n{user_block}<|im_end|>\n<|im_start|>assistant\n{out}{eos}"


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Stage 2 QLoRA Fine-tuning (DataMate Team_TVD)")
    parser.add_argument(
        "--base-model",
        default=getattr(cfg, "BASE_MODEL_NAME", "Qwen/Qwen3-8B"),
        help="HuggingFace model ID or local path (must be <=15B and released before 2026-10-26)",
    )
    parser.add_argument("--train-dataset", default=cfg.TRAIN_DATASET_PATH, help="Path to train JSONL")
    parser.add_argument(
        "--val-dataset",
        default=getattr(cfg, "VAL_DATASET_PATH", "data/sft_val_dataset.jsonl"),
        help="Path to shop-disjoint validation JSONL",
    )
    parser.add_argument("--output-dir", default=getattr(cfg, "LORA_OUTPUT_DIR", "models/datamate-lora"), help="LoRA output directory")
    parser.add_argument("--merged-dir", default="models/datamate-qwen3-8b", help="Merged 16-bit HF checkpoint dir for vLLM")
    parser.add_argument("--merge-export", action="store_true", help="Merge LoRA into base model BF16 checkpoint for offline vLLM")
    parser.add_argument("--dry-run", action="store_true", help="Chạy nhanh tối đa 10 steps để kiểm tra VRAM/pipeline")
    parser.add_argument("--max-samples", type=int, default=None, help="Giới hạn số mẫu train")
    parser.add_argument("--max-seq-length", type=int, default=getattr(cfg, "MAX_SEQ_LENGTH", 8192))
    parser.add_argument("--epochs", type=int, default=getattr(cfg, "NUM_TRAIN_EPOCHS", 3))
    parser.add_argument("--batch-size", type=int, default=getattr(cfg, "BATCH_SIZE", 2))
    parser.add_argument("--grad-accum", type=int, default=getattr(cfg, "GRADIENT_ACCUMULATION", 8))
    parser.add_argument("--lr", type=float, default=getattr(cfg, "LEARNING_RATE", 2e-4))
    parser.add_argument("--lora-r", type=int, default=getattr(cfg, "LORA_R", 32))
    parser.add_argument("--lora-alpha", type=int, default=getattr(cfg, "LORA_ALPHA", 64))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--metrics-out", default="training_code/logs/train_metrics.json")
    return parser


def _load_model_and_tokenizer(args: argparse.Namespace):
    """Load base model + attach QLoRA adapters (Unsloth primary, PEFT fallback)."""
    try:
        from unsloth import FastLanguageModel

        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name=args.base_model,
            max_seq_length=args.max_seq_length,
            dtype=None,
            load_in_4bit=True,
        )
        model = FastLanguageModel.get_peft_model(
            model,
            r=args.lora_r,
            target_modules=[
                "q_proj", "k_proj", "v_proj", "o_proj",
                "gate_proj", "up_proj", "down_proj",
            ],
            lora_alpha=args.lora_alpha,
            lora_dropout=0,
            bias="none",
            use_gradient_checkpointing="unsloth",
            random_state=args.seed,
            use_rslora=False,
        )
        return model, tokenizer, True
    except ImportError:
        import torch
        from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
        )
        tokenizer = AutoTokenizer.from_pretrained(args.base_model, trust_remote_code=False)
        model = AutoModelForCausalLM.from_pretrained(
            args.base_model,
            quantization_config=bnb_config,
            device_map="auto",
            trust_remote_code=False,
        )
        model = prepare_model_for_kbit_training(model)
        lora_cfg = LoraConfig(
            r=args.lora_r,
            lora_alpha=args.lora_alpha,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
            lora_dropout=0.05,
            bias="none",
            task_type="CAUSAL_LM",
        )
        model = get_peft_model(model, lora_cfg)
        return model, tokenizer, False


def train(args: argparse.Namespace) -> Dict[str, Any]:
    os.chdir(PROJECT_ROOT)
    import torch
    from datasets import Dataset
    from transformers import TrainingArguments
    from trl import SFTTrainer

    if not torch.cuda.is_available():
        raise RuntimeError(
            "Stage 2 QLoRA training requires a CUDA GPU (use Cloud GPU / Colab A100/L4 or 2x RTX 5090)."
        )

    train_raw = load_jsonl(args.train_dataset)
    if not train_raw:
        raise FileNotFoundError(f"Training dataset missing or empty: {args.train_dataset}")

    if args.max_samples:
        train_raw = train_raw[: args.max_samples]

    val_raw = load_jsonl(args.val_dataset) if args.val_dataset else []
    split_source = "external_val_file" if val_raw else "internal_business_group_split"
    if not val_raw:
        train_raw, val_raw = split_records_by_business(train_raw, val_ratio=0.15, seed=args.seed)

    print(f"[INFO] Base model: {args.base_model}")
    print(f"[INFO] GPU: {torch.cuda.get_device_name(0)} (VRAM={torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB)")
    print(f"[INFO] Train={len(train_raw)} | Val={len(val_raw)} ({split_source})")

    model, tokenizer, used_unsloth = _load_model_and_tokenizer(args)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    train_texts = [format_sft_example(rec, tokenizer=tokenizer) for rec in train_raw]
    val_texts = [format_sft_example(rec, tokenizer=tokenizer) for rec in val_raw]

    train_ds = Dataset.from_dict({"text": train_texts})
    eval_ds = Dataset.from_dict({"text": val_texts}) if val_texts else None

    use_bf16 = torch.cuda.is_bf16_supported()
    has_eval = eval_ds is not None and len(val_texts) > 0 and not args.dry_run
    os.makedirs(args.output_dir, exist_ok=True)

    train_args = TrainingArguments(
        per_device_train_batch_size=args.batch_size,
        gradient_accumulation_steps=args.grad_accum,
        warmup_steps=10 if args.dry_run else max(10, int(0.05 * len(train_texts) / max(1, args.batch_size * args.grad_accum))),
        num_train_epochs=1 if args.dry_run else args.epochs,
        max_steps=10 if args.dry_run else -1,
        learning_rate=args.lr,
        fp16=not use_bf16,
        bf16=use_bf16,
        logging_steps=5,
        eval_strategy="steps" if has_eval else "no",
        eval_steps=50 if has_eval else None,
        save_strategy="steps" if has_eval else "no",
        save_steps=50 if has_eval else None,
        load_best_model_at_end=has_eval,
        metric_for_best_model="eval_loss" if has_eval else None,
        optim="adamw_8bit",
        weight_decay=0.01,
        lr_scheduler_type="cosine",
        seed=args.seed,
        output_dir=args.output_dir,
        report_to="none",
        save_total_limit=2,
    )

    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=train_ds,
        eval_dataset=eval_ds if has_eval else None,
        dataset_text_field="text",
        max_seq_length=args.max_seq_length,
        dataset_num_proc=2,
        packing=False,
        args=train_args,
    )

    t0 = time.time()
    train_result = trainer.train()
    elapsed_s = round(time.time() - t0, 2)
    eval_metrics = trainer.evaluate() if has_eval else {}

    model.save_pretrained(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    print(f"[INFO] Saved LoRA adapters to {args.output_dir}")

    merged_out = None
    if args.merge_export and not args.dry_run:
        os.makedirs(args.merged_dir, exist_ok=True)
        if used_unsloth and hasattr(model, "save_pretrained_merged"):
            model.save_pretrained_merged(args.merged_dir, tokenizer, save_method="merged_16bit")
        else:
            from peft import PeftModel
            from transformers import AutoModelForCausalLM

            base_fp16 = AutoModelForCausalLM.from_pretrained(
                args.base_model,
                torch_dtype=torch.bfloat16 if use_bf16 else torch.float16,
                device_map="cpu",
                trust_remote_code=False,
            )
            peft_loaded = PeftModel.from_pretrained(base_fp16, args.output_dir)
            merged_model = peft_loaded.merge_and_unload()
            merged_model.save_pretrained(args.merged_dir, safe_serialization=True)
            tokenizer.save_pretrained(args.merged_dir)
        merged_out = args.merged_dir
        print(f"[INFO] Exported merged BF16 vLLM checkpoint to {args.merged_dir}")

    metrics_payload = {
        "base_model": args.base_model,
        "used_unsloth": used_unsloth,
        "dry_run": args.dry_run,
        "seed": args.seed,
        "split_source": split_source,
        "train_samples": len(train_raw),
        "val_samples": len(val_raw),
        "max_seq_length": args.max_seq_length,
        "epochs": args.epochs,
        "lora_r": args.lora_r,
        "lora_alpha": args.lora_alpha,
        "learning_rate": args.lr,
        "elapsed_seconds": elapsed_s,
        "train_loss": getattr(train_result, "training_loss", None),
        "eval_loss": eval_metrics.get("eval_loss") if isinstance(eval_metrics, dict) else None,
        "lora_output_dir": args.output_dir,
        "merged_dir": merged_out,
    }

    metrics_path = Path(args.metrics_out)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[INFO] Training metrics saved to {metrics_path}")
    return metrics_payload


def main():
    parser = build_arg_parser()
    args = parser.parse_args()
    train(args)


if __name__ == "__main__":
    main()
