"""
train.py
========
Stage 2: QLoRA fine-tuning Qwen2.5-7B trên synthetic traces.

Dùng Unsloth để tối ưu VRAM (RTX 3060 Laptop 6.4GB).
Effective batch = 1 * 8 (gradient accum) = 8.

Chạy: python src/training/train.py
      python src/training/train.py --dry-run  # test 10 buoc
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.chdir(Path(__file__).parent.parent.parent)

from src.utils.config import cfg

# Template Alpaca cho tokenizer
ALPACA_PROMPT = """### Instruction:
{instruction}

### Input:
{input}

### Response:
{output}"""


def load_jsonl(path: str) -> list[dict]:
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


def train(dry_run: bool = False, max_samples: int = None):
    """
    Main training function.
    dry_run=True: chạy 10 bước để kiểm tra không OOM.
    """
    # Import Unsloth (cài riêng)
    try:
        from unsloth import FastLanguageModel
        from trl import SFTTrainer
        from transformers import TrainingArguments
        from datasets import Dataset
    except ImportError:
        print("[ERROR] Chua cai Unsloth/TRL. Chay:")
        print("  pip install unsloth trl datasets")
        print("  Hoac xem: https://github.com/unslothai/unsloth")
        sys.exit(1)

    print(f"\n{'='*55}")
    print(f"DataMate QLoRA Fine-tuning")
    print(f"{'='*55}")
    print(f"  Base model : {cfg.BASE_MODEL}")
    print(f"  Dataset    : {cfg.TRAIN_DATASET_PATH}")
    print(f"  Output     : {cfg.OUTPUT_MODEL_DIR}")
    print(f"  Dry run    : {dry_run}")
    print(f"{'='*55}\n")

    # ---------------------------------------------------------------- #
    # 1. Load model 4-bit (QLoRA)
    # ---------------------------------------------------------------- #
    print("[1/5] Load model 4-bit...")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=cfg.BASE_MODEL,
        max_seq_length=cfg.MAX_SEQ_LENGTH,
        dtype=None,          # auto (float16 trên CUDA)
        load_in_4bit=True,   # QLoRA: 14GB → ~5.5GB VRAM
    )

    # ---------------------------------------------------------------- #
    # 2. Thêm LoRA adapters
    # ---------------------------------------------------------------- #
    print("[2/5] Add LoRA adapters...")
    model = FastLanguageModel.get_peft_model(
        model,
        r=cfg.LORA_RANK,
        target_modules=[
            "q_proj", "k_proj", "v_proj", "o_proj",
            "gate_proj", "up_proj", "down_proj",
        ],
        lora_alpha=cfg.LORA_ALPHA,
        lora_dropout=cfg.LORA_DROPOUT,
        bias="none",
        use_gradient_checkpointing="unsloth",  # Tiết kiệm thêm 30% VRAM
        random_state=42,
        use_rslora=False,
    )

    # ---------------------------------------------------------------- #
    # 3. Chuẩn bị dataset
    # ---------------------------------------------------------------- #
    print(f"[3/5] Load dataset: {cfg.TRAIN_DATASET_PATH}")
    if not os.path.exists(cfg.TRAIN_DATASET_PATH):
        print(f"[ERROR] Khong tim thay {cfg.TRAIN_DATASET_PATH}")
        print("  Chay truoc: python src/data_prep/build_dataset.py")
        sys.exit(1)

    raw_data = load_jsonl(cfg.TRAIN_DATASET_PATH)
    if max_samples:
        raw_data = raw_data[:max_samples]
    if dry_run:
        raw_data = raw_data[:20]

    print(f"  {len(raw_data)} mau training")

    EOS = tokenizer.eos_token

    def format_sample(sample):
        text = ALPACA_PROMPT.format(
            instruction=sample["instruction"],
            input=sample["input"],
            output=sample["output"],
        ) + EOS
        return {"text": text}

    dataset = Dataset.from_list(raw_data)
    dataset = dataset.map(format_sample, remove_columns=dataset.column_names)

    # Train/val split 80/20
    split = dataset.train_test_split(test_size=0.2, seed=42)
    train_ds = split["train"]
    eval_ds  = split["test"]
    print(f"  Train: {len(train_ds)}, Val: {len(eval_ds)}")

    # ---------------------------------------------------------------- #
    # 4. Training arguments
    # ---------------------------------------------------------------- #
    print("[4/5] Setup training...")
    os.makedirs(cfg.OUTPUT_MODEL_DIR, exist_ok=True)

    training_args = TrainingArguments(
        output_dir=cfg.OUTPUT_MODEL_DIR,
        num_train_epochs=1 if dry_run else cfg.NUM_EPOCHS,
        per_device_train_batch_size=cfg.BATCH_SIZE,
        gradient_accumulation_steps=cfg.GRAD_ACCUM_STEPS,
        warmup_steps=cfg.WARMUP_STEPS,
        learning_rate=cfg.LEARNING_RATE,
        fp16=True,
        logging_steps=10,
        evaluation_strategy="steps",
        eval_steps=cfg.EVAL_STEPS,
        save_strategy="steps",
        save_steps=cfg.SAVE_STEPS,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        report_to="none",
        dataloader_num_workers=0,  # Windows compatibility
        max_steps=10 if dry_run else -1,
        optim="adamw_8bit",        # Tiết kiệm memory
    )

    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=train_ds,
        eval_dataset=eval_ds,
        dataset_text_field="text",
        max_seq_length=cfg.MAX_SEQ_LENGTH,
        dataset_num_proc=1,
        packing=False,
        args=training_args,
    )

    # ---------------------------------------------------------------- #
    # 5. Train
    # ---------------------------------------------------------------- #
    print(f"[5/5] Bat dau training...")
    if dry_run:
        print("  [DRY RUN] Chi chay 10 steps")

    trainer.train()

    # Lưu model
    if not dry_run:
        print(f"\n[Save] Luu model vao {cfg.OUTPUT_MODEL_DIR}")
        model.save_pretrained(cfg.OUTPUT_MODEL_DIR)
        tokenizer.save_pretrained(cfg.OUTPUT_MODEL_DIR)
        print("[DONE] Training hoan tat!")
    else:
        print("[DRY RUN] Hoan tat - khong luu model")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true",
                        help="Chi chay 10 steps de test VRAM")
    parser.add_argument("--max-samples", type=int, default=None)
    args = parser.parse_args()
    train(dry_run=args.dry_run, max_samples=args.max_samples)
