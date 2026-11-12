"""Configuration settings and constants for the DataMate system."""

from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Set, Pattern
import re


@dataclass
class SystemConfig:
    """Master configuration class."""

    # Paths
    project_root: Path = Path(__file__).resolve().parents[3]
    data_dir: Path = project_root / "data"
    train_data_dir: Path = data_dir / "train" / "train" / "data"
    train_qa_path: Path = data_dir / "train" / "train" / "train_qa.jsonl"
    log_dir: Path = project_root / "log"

    # Ingestion & Header Detection
    max_header_scan_rows: int = 5
    min_header_string_ratio: float = 0.5
    header_keywords: List[str] = field(default_factory=lambda: [
        "mã", "ngày", "tên", "khách", "số lượng", "đơn giá", "thành tiền", 
        "doanh thu", "tiền", "trạng thái", "danh mục", "chiết khấu", 
        "giá vốn", "tồn kho", "nhân viên", "ghi chú", "chưa trả", "còn nợ"
    ])

    # Summary Row Cleaning Patterns
    summary_regex: Pattern[str] = re.compile(
        r"^(tổng\s*cộng|cộng\s*ngày|cộng\s*tiền|tổng|total|grand\s*total|cộng\s*tháng|tổng\s*tiền)$",
        re.IGNORECASE
    )
    summary_contains_regex: Pattern[str] = re.compile(
        r"(tổng\s*cộng|cộng\s*ngày|cộng\s*tiền|grand\s*total)",
        re.IGNORECASE
    )

    # Columns subject to forward-fill when merged
    ffill_candidate_patterns: List[str] = field(default_factory=lambda: [
        "mã đơn", "mã hóa đơn", "mã hoá đơn", "mã bill", "mã phiếu", 
        "ngày", "ngày lập", "ngày tạo", "ngày bán", "thời gian",
        "khách hàng", "tên khách", "mã khách", "trạng thái"
    ])

    # DuckDB Runtime Settings
    duckdb_memory_limit: str = "16GB"
    duckdb_threads: int = 8
    query_timeout_seconds: float = 0.500  # 500ms max per SQL query

    # Inference & Budget Constraints
    max_model_params_billion: float = 15.0
    max_inference_hours: float = 6.0
    beam_width: int = 4
    confidence_abstain_threshold: float = 0.50
