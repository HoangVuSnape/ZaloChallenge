"""
config.py
=========
Cấu hình tập trung cho DataMate project.
Load từ .env file hoặc environment variables.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file nếu tồn tại
_root = Path(__file__).parent.parent.parent
load_dotenv(_root / ".env")


class Config:
    # --- API Keys ---
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")

    # --- Paths ---
    ROOT_DIR: Path = _root
    TRAIN_DATA_ROOT: str    = os.getenv("TRAIN_DATA_ROOT", "train/data")
    TRAIN_QUESTIONS: str    = os.getenv("TRAIN_QUESTIONS", "train/questions.jsonl")
    TRAIN_ANSWERS: str      = os.getenv("TRAIN_ANSWERS",   "train/answers.jsonl")
    PUBLIC_TEST_ROOT: str   = os.getenv("PUBLIC_TEST_ROOT", "public_test/data")
    PUBLIC_TEST_QUESTIONS: str = os.getenv("PUBLIC_TEST_QUESTIONS", "public_test/questions.jsonl")
    CALENDAR_TRAIN: str     = os.getenv("CALENDAR_PATH_TRAIN", "train/calendar.csv")
    CALENDAR_TEST: str      = os.getenv("CALENDAR_PATH_TEST",  "public_test/calendar.csv")
    RULEBOOK_TRAIN: str     = os.getenv("RULEBOOK_PATH_TRAIN", "train/rulebook.md")
    RULEBOOK_TEST: str      = os.getenv("RULEBOOK_PATH_TEST",  "public_test/rulebook.md")

    # --- Fine-tuning ---
    BASE_MODEL: str         = os.getenv("BASE_MODEL", "unsloth/Qwen2.5-7B-Instruct")
    OUTPUT_MODEL_DIR: str   = os.getenv("OUTPUT_MODEL_DIR", "models/datamate-7b-lora")
    TRAIN_DATASET_PATH: str = os.getenv("TRAIN_DATASET_PATH", "data/train_dataset.jsonl")
    SYNTHETIC_TRACES_PATH: str = os.getenv("SYNTHETIC_TRACES_PATH", "data/synthetic_traces.jsonl")

    # --- Training hyperparams ---
    LORA_RANK: int          = 16
    LORA_ALPHA: int         = 16
    LORA_DROPOUT: float     = 0.05
    MAX_SEQ_LENGTH: int     = 4096
    NUM_EPOCHS: int         = 3
    BATCH_SIZE: int         = 1
    GRAD_ACCUM_STEPS: int   = 8     # effective batch = 8
    LEARNING_RATE: float    = 2e-4
    WARMUP_STEPS: int       = 50
    EVAL_STEPS: int         = 100
    SAVE_STEPS: int         = 100

    # --- Inference ---
    INFERENCE_TIMEOUT: int  = 60    # seconds per code execution
    MAX_RETRIES: int        = 3     # retry lần code lỗi
    MAX_WORKERS: int        = 2     # parallel inference threads
    MAX_NEW_TOKENS: int     = 1024  # max tokens LLM sinh ra

    # --- Gemini rate limits ---
    GEMINI_RPM: int         = 15    # requests per minute (free tier)
    GEMINI_RPD: int         = 1500  # requests per day (free tier)
    GEMINI_SLEEP_S: float   = 4.0   # seconds giữa mỗi request


cfg = Config()
