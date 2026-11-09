# Progress Tracking - Explorer 1 (Survey: Pipeline Architecture & Quantity Parsing)

Last visited: 2026-11-09T08:36:30Z

## Status
- [x] Initialized DISPATCH.md and BRIEFING.md
- [x] Scan repository structure and discover preprocessing pipeline files (`src/zalochallenge/ingestion/`, `cleaner.py`, `vn_normalizer.py`, `census.py`, `header_detector.py`)
- [x] Examine `notebook/05_visualize_before_after_cleaning.ipynb` (specifically Case 3 biz_107: Row 7 "3 quả" -> NaN, Row 9 "2 lốc" -> NaN)
- [x] Trace data cleaning pipeline from raw data to cleaned outputs
- [x] Analyze quantity parsing logic, regex patterns, normalization, unit mapping
- [x] Uncovered root cause:
  - Whitelist regex in `VNNormalizer._UNIT_SUFFIX_PATTERN` only has 22 units: `ly|cốc|hộp|gói|chai|lon|bát|tô|cái|chiếc|đôi|bộ|kg|g|ml|lít|m|viên|vỉ|thùng|bao|két`.
  - Missing common retail units: `quả`, `lốc`, `cục`, `bó`, `cây`, `bịch`, `can`, `bình`, `túi`, `hũ`, `lọ`, `con`, `ổ`, `chén`, `dĩa`, `đĩa`, `phần`, `suất`, `cuộn`, `que`, `thanh`, `m3`, `m2`, etc.
  - Suffixes with specifier numbers like `1 hộp 30` or `1 bao 25kg` also fail regex matching.
  - When `_UNIT_SUFFIX_PATTERN` fails, `parse_vn_number` strips `[đĐvndVND\$\s%]`, leaving `"3quả"`, which fails `float()` and returns `None`.
  - In `DataCleaner.cast_column_types`, when >=70% match in first 50 rows, Polars casts the column to `Float64` and maps failed entries to `None` (resulting in `NaN`).
  - Empirical data loss: 1,883 rows in `biz_107`, 3,846 in `biz_102`, 5,016 in `biz_115`, 8,271 in `biz_116` (Total: 19,016 valid rows lost).
- [x] Detail pipeline architecture and complete data flow diagram
- [x] Formulate concrete fix strategies and unit tests (tested 100.00% match rate on biz_107)
- [x] Write comprehensive handoff.md report at `E:\Competitions\ZaloChallenge\.agents\teamwork\explorer_survey_1\handoff.md`
- [x] Send completion notification to orchestrator via send_message
