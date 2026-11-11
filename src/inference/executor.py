"""
executor.py
===========
Chạy Python code (do LLM sinh ra) trong subprocess riêng biệt.

Lý do dùng subprocess thay vì exec():
- Cách ly hoàn toàn: OOM / infinite loop không ảnh hưởng process chính
- Timeout sạch
- Không leak biến / state

Luồng:
  1. Serialize DataFrames thành Parquet (nhanh, nhỏ)
  2. Viết temp script = preamble + code LLM sinh
  3. Chạy subprocess với timeout
  4. Parse JSON output
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from typing import Dict, Optional, Tuple

import pandas as pd


TIMEOUT_SECONDS = 60  # Timeout mỗi lần chạy
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class PythonSandbox:
    """
    Chạy Python code với dữ liệu DataMate trong subprocess an toàn.

    Inject sẵn trong subprocess:
      - `dfs`: dict[str, pd.DataFrame] (bảng sạch + canonical views nếu truyền vào)
      - `con`: duckdb.Connection đã đăng ký toàn bộ bảng qua `read_parquet` / `read_csv`
      - `cal`: LunarCalendar(calendar_path) nếu có calendar.csv, else None
      - `as_of_date`, `AS_OF`: ngày tham chiếu câu hỏi
      - `output(type_, answer)`: in JSON chuẩn dòng cuối

    Usage:
        sandbox = PythonSandbox()
        result, error = sandbox.execute(code, dfs, "2026-05-24")
    """

    def __init__(self, timeout: int = TIMEOUT_SECONDS):
        self.timeout = timeout
        self._cache = {}  # id(dfs) -> (tmpdir_obj, df_paths, dfs_ref)

    def _get_df_paths(self, dfs: Dict[str, pd.DataFrame]) -> Tuple[Path, Dict[str, str]]:
        dfs_id = id(dfs)
        if dfs_id in self._cache:
            tmpdir_obj, df_paths, cached_ref = self._cache[dfs_id]
            if cached_ref is dfs and set(df_paths.keys()) == set(dfs.keys()):
                return Path(tmpdir_obj.name), df_paths

        tmpdir_obj = tempfile.TemporaryDirectory()
        tmpdir = Path(tmpdir_obj.name)
        df_paths = self._save_dfs(dfs, tmpdir)
        self._cache[dfs_id] = (tmpdir_obj, df_paths, dfs)
        return tmpdir, df_paths

    def clear_cache(self):
        for tmpdir_obj, _, _ in self._cache.values():
            try:
                tmpdir_obj.cleanup()
            except Exception:
                pass
        self._cache.clear()

    def __del__(self):
        self.clear_cache()

    # ---------------------------------------------------------------- #
    def execute(
        self,
        code: str,
        dfs: Dict[str, pd.DataFrame],
        as_of_date: str,
        calendar_path: Optional[str] = None,
    ) -> Tuple[Optional[dict], Optional[str]]:
        """
        Chạy code và trả về (result_dict, error_string).
        Nếu thành công: result_dict != None, error == None.
        Nếu thất bại:  result_dict == None, error mô tả lỗi.
        """
        tmpdir, df_paths = self._get_df_paths(dfs)

        # 2. Tạo preamble để load lại data, DuckDB `con` và LunarCalendar `cal`
        preamble = self._build_preamble(df_paths, as_of_date, calendar_path=calendar_path)

        # 3. Viết script hoàn chỉnh
        script_path = tmpdir / f"run_{os.getpid()}_{abs(hash(code)) % 100000}.py"
        full_code = preamble + "\n# ===== LLM-generated code =====\n" + code
        script_path.write_text(full_code, encoding="utf-8")

        try:
            # 4. Chạy subprocess
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            existing_pp = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = f"{PROJECT_ROOT}{os.pathsep}{existing_pp}" if existing_pp else str(PROJECT_ROOT)
            try:
                proc = subprocess.run(
                    [sys.executable, str(script_path)],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=self.timeout,
                    cwd=str(tmpdir),
                    env=env,
                )
            except subprocess.TimeoutExpired:
                return None, f"Timeout sau {self.timeout}s"
            except Exception as e:
                return None, f"Subprocess error: {e}"

            # 5. Parse output
            if proc.returncode != 0:
                stderr = proc.stderr.strip()
                # Lấy dòng lỗi cuối (thường là message quan trọng nhất)
                last_lines = "\n".join(stderr.splitlines()[-5:]) if stderr else "unknown error"
                return None, last_lines

            stdout = proc.stdout.strip()
            if not stdout:
                return None, "Code không in ra kết quả nào"

            # Tìm JSON object cuối cùng trong stdout
            result = self._extract_json(stdout)
            if result is None:
                return None, f"Output không phải JSON hợp lệ: {stdout[:200]}"

            return result, None
        finally:
            # Dọn dẹp script tạm
            try:
                if script_path.exists():
                    script_path.unlink()
            except Exception:
                pass

    # ---------------------------------------------------------------- #
    def _save_dfs(self, dfs: dict, tmpdir: Path) -> dict[str, str]:
        """
        Serialize DataFrames sang file Parquet trong tmpdir.
        Trả về dict: {table_name: parquet_file_path}
        """
        df_paths = {}
        for name, df in dfs.items():
            # Làm sạch tên file
            safe_name = name.replace("/", "_").replace("\\", "_")
            path = tmpdir / f"{safe_name}.parquet"
            try:
                df.to_parquet(path, index=False)
                df_paths[name] = str(path)
            except Exception as e:
                # Fallback sang CSV nếu Parquet lỗi
                path_csv = tmpdir / f"{safe_name}.csv"
                df.to_csv(path_csv, index=False, encoding="utf-8-sig")
                df_paths[name] = str(path_csv)
        return df_paths

    def _build_preamble(
        self,
        df_paths: Dict[str, str],
        as_of_date: str,
        calendar_path: Optional[str] = None,
    ) -> str:
        """
        Tạo đoạn code Python để load lại data, DuckDB `con` và LunarCalendar `cal` trong subprocess.
        """
        root_str = str(PROJECT_ROOT).replace("\\", "\\\\")
        lines = [
            "import pandas as pd",
            "import json, re, math, datetime, sys, unicodedata",
            "from datetime import date, timedelta",
            "import warnings",
            "warnings.filterwarnings('ignore')",
            f"if {root_str!r} not in sys.path: sys.path.insert(0, {root_str!r})",
            "try:",
            "    import duckdb",
            "    con = duckdb.connect(':memory:')",
            "except Exception:",
            "    con = None",
            "",
            f"as_of_date = {as_of_date!r}",
            f"AS_OF = datetime.date.fromisoformat({as_of_date!r})",
            "",
            "# Load DataFrames & register DuckDB views",
            "dfs = {}",
        ]

        for name, path in df_paths.items():
            safe_path = path.replace("\\", "\\\\")
            posix_path = Path(path).as_posix()
            safe_sql_name = str(name).replace('"', '""')
            safe_sql_path = posix_path.replace("'", "''")
            if path.endswith(".parquet"):
                sql_stmt = f'CREATE OR REPLACE VIEW "{safe_sql_name}" AS SELECT * FROM read_parquet(\'{safe_sql_path}\')'
                lines.append(f"dfs[{name!r}] = pd.read_parquet({safe_path!r})")
                lines.append(f"if con is not None: con.execute({sql_stmt!r})")
            else:
                lines.append(f"dfs[{name!r}] = pd.read_csv({safe_path!r}, dtype=str)")
                lines.append(f"if con is not None: con.register({name!r}, dfs[{name!r}])")

        if calendar_path and os.path.exists(calendar_path):
            cal_posix = Path(calendar_path).resolve().as_posix()
            lines += [
                "from src.utils.calendar import LunarCalendar",
                f"cal = LunarCalendar({cal_posix!r})",
            ]
        else:
            lines.append("cal = None")

        lines += [
            "",
            "def norm_str(s):",
            "    s = unicodedata.normalize('NFC', str(s or '')).lower()",
            "    s = ''.join(ch if (ch.isalnum() or ch.isspace()) else ' ' for ch in s)",
            "    return re.sub(r'\\s+', ' ', s).strip()",
            "",
            "# Helper: in kết quả",
            "def output(type_, answer=None):",
            "    if type_ in ('abstain', 'unanswerable') and (answer is None or answer == ''):",
            "        print(json.dumps({'type': type_}, ensure_ascii=False))",
            "    elif type_ == 'unanswerable':",
            "        print(json.dumps({'type': 'unanswerable', 'reason': str(answer)}, ensure_ascii=False))",
            "    else:",
            "        print(json.dumps({'type': type_, 'answer': answer}, ensure_ascii=False))",
            "",
        ]
        return "\n".join(lines)

    def _extract_json(self, text: str) -> Optional[dict]:
        """
        Tìm JSON object hợp lệ trong stdout của code.
        Ưu tiên dòng cuối cùng có JSON.
        """
        # Thử từng dòng từ cuối lên
        for line in reversed(text.splitlines()):
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict) and "type" in obj:
                    return obj
            except json.JSONDecodeError:
                continue

        # Fallback: thử tìm JSON bất kỳ trong toàn bộ text
        import re
        matches = re.findall(r'\{[^{}]+\}', text)
        for m in reversed(matches):
            try:
                obj = json.loads(m)
                if isinstance(obj, dict) and "type" in obj:
                    return obj
            except json.JSONDecodeError:
                continue

        return None
