"""
calendar.py
===========
Chuyển đổi lịch âm dương để tính khoảng thời gian Tết.
Đọc dữ liệu từ calendar.csv (đi kèm bộ đề thi).

Cột thực tế trong calendar.csv:
  date        : YYYY-MM-DD (dương lịch)
  weekday     : 1-7
  lunar_day   : ngày âm (1-30)
  lunar_month : tháng âm (1-12)
  lunar_year  : năm âm
  lunar_leap  : True/False (tháng nhuận)
  holiday     : tên ngày lễ (NaN nếu không có)
"""
import pandas as pd
from datetime import date, timedelta
from pathlib import Path
from functools import lru_cache


class LunarCalendar:
    """
    Tiện ích lịch âm dương cho DataMate.

    Usage:
        cal = LunarCalendar("public_test/calendar.csv")
        start, end = cal.get_tet_range(2026)
        # → ("2026-01-28", "2026-02-16")
    """

    def __init__(self, calendar_path: str):
        df = pd.read_csv(calendar_path)
        # Chuẩn hoá tên cột
        df.columns = [c.strip().lower() for c in df.columns]
        self._df = df
        self._build_index()

    def _build_index(self):
        """Xây dựng lookup dict theo cả 2 chiều."""
        self._solar_to_lunar: dict[str, tuple] = {}
        self._lunar_to_solar: dict[tuple, str] = {}

        for _, row in self._df.iterrows():
            solar  = str(row["date"]).strip()
            # Bỏ qua dòng lỗi
            try:
                ly   = int(row["lunar_year"])
                lm   = int(row["lunar_month"])
                ld   = int(row["lunar_day"])
                leap = 1 if str(row.get("lunar_leap", "False")).lower() in ("true", "1") else 0
            except (ValueError, KeyError):
                continue

            self._solar_to_lunar[solar] = (ly, lm, ld, leap)
            key = (ly, lm, ld, leap)
            if key not in self._lunar_to_solar:
                self._lunar_to_solar[key] = solar

    # ---------------------------------------------------------------- #
    def solar_to_lunar(self, solar_date: str) -> tuple[int, int, int]:
        """
        Chuyển ngày dương lịch "YYYY-MM-DD" → (năm_âm, tháng_âm, ngày_âm).
        """
        entry = self._solar_to_lunar.get(solar_date)
        if entry is None:
            raise KeyError(f"Ngày {solar_date} không có trong calendar.csv")
        return entry[0], entry[1], entry[2]

    def lunar_to_solar(self, lunar_year: int, lunar_month: int,
                       lunar_day: int, is_leap: int = 0) -> str:
        """
        Chuyển ngày âm lịch → ngày dương lịch "YYYY-MM-DD".
        is_leap=1 nếu là tháng nhuận.
        """
        # Thử cả leap=0 và leap=1
        for leap in ([is_leap] if is_leap else [0, 1]):
            key = (lunar_year, lunar_month, lunar_day, leap)
            solar = self._lunar_to_solar.get(key)
            if solar:
                return solar
        raise KeyError(
            f"Không tìm thấy ngày âm {lunar_year}/{lunar_month}/{lunar_day}"
        )

    @lru_cache(maxsize=20)
    def get_tet_range(self, lunar_year: int) -> tuple[str, str]:
        """
        Khoảng Tết theo rulebook §2:
          - Bắt đầu: 23 tháng Chạp năm âm (lunar_year - 1)
          - Kết thúc: mùng 10 tháng Giêng năm âm (lunar_year)

        Returns: (solar_start, solar_end) dạng "YYYY-MM-DD"
        """
        solar_start = self.lunar_to_solar(lunar_year - 1, 12, 23)
        solar_end   = self.lunar_to_solar(lunar_year, 1, 10)
        return solar_start, solar_end

    def get_tet_comparison_range(self, lunar_year: int) -> tuple[str, str]:
        """
        'So với trước Tết' = cùng số ngày ngay trước 23 tháng Chạp.
        """
        tet_start, tet_end = self.get_tet_range(lunar_year)
        d_start = date.fromisoformat(tet_start)
        d_end   = date.fromisoformat(tet_end)
        n_days  = (d_end - d_start).days + 1
        pre_end   = d_start - timedelta(days=1)
        pre_start = pre_end - timedelta(days=n_days - 1)
        return pre_start.isoformat(), pre_end.isoformat()
