"""Resolve a time label to a date range, using ``as_of_date``, the rulebook §2 and ``calendar.csv``.

The model only names the label; this module decides the days. Definitions that the rulebook states
(week start, whether "N ngày gần nhất" counts today, the Tết window, month/quarter without a year)
are read from this split's rulebook at run time, so a rulebook that changes them changes the result.
A label whose rule row is missing or no longer reads as expected is a hard abstain.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
from dataclasses import dataclass

from datamate.core.text import fold
from datamate.query.metric_query import Compare, TimeLabel
from datamate.semantic.metadata import rulebook_rows

_WEEKDAYS = {"thu hai": 0, "thu ba": 1, "thu tu": 2, "thu nam": 3, "thu sau": 4, "thu bay": 5, "chu nhat": 6}
_WEEK_START = re.compile(r"bat dau (thu hai|thu ba|thu tu|thu nam|thu sau|thu bay|chu nhat)")
_TET_START = re.compile(r"(\d{1,2}) thang (chap|\d{1,2})")
_TET_END = re.compile(r"mung (\d{1,2}) thang (gieng|\d{1,2})")
_LUNAR_MONTH = {"chap": 12, "gieng": 1}

# Folded first cells of the rulebook §2 rows each label depends on.
ROW_WEEK = "tuan"
ROW_LAST_N = "n ngay gan nhat"
ROW_THIS_MONTH = "thang nay"
ROW_YTD = "tu dau nam tu dau nam toi nay"
ROW_NO_YEAR = "thang m quy q khong ghi nam"
ROW_TET = "tet nam y dip tet mua tet"
ROW_UNTIL = "den het ngay x tinh den hom nay"
ROW_PRICE_WINDOW = "hieu ung tang gia"


class TimeLabelError(ValueError):
    """The label cannot be resolved; ``kind`` is the abstain reason code."""

    def __init__(self, kind: str, detail: str) -> None:
        super().__init__(f"{kind}: {detail}")
        self.kind = kind
        self.detail = detail


@dataclass(frozen=True, slots=True)
class DateRange:
    """Inclusive day range; ``start=None`` means from the first day of data (rulebook §2, "đến hết ngày X")."""

    start: dt.date | None
    end: dt.date

    def to_dict(self) -> dict[str, str | None]:
        return {"start": self.start.isoformat() if self.start else None, "end": self.end.isoformat()}


@dataclass(frozen=True, slots=True)
class CalendarDay:
    date: dt.date
    lunar_day: int
    lunar_month: int
    lunar_year: int
    lunar_leap: bool
    holiday: str


class Calendar:
    """The split's ``calendar.csv``: solar date, lunar date and holiday name."""

    def __init__(self, days: list[CalendarDay]) -> None:
        self.days = sorted(days, key=lambda d: d.date)

    @classmethod
    def from_csv_text(cls, text: str) -> Calendar:
        days: list[CalendarDay] = []
        for row in csv.DictReader(io.StringIO(text)):
            days.append(CalendarDay(
                dt.date.fromisoformat(row["date"]), int(row["lunar_day"]), int(row["lunar_month"]),
                int(row["lunar_year"]), fold(row.get("lunar_leap")) == "true", (row.get("holiday") or "").strip(),
            ))
        return cls(days)

    def solar(self, lunar_day: int, lunar_month: int, lunar_year: int) -> dt.date | None:
        """Solar date of a (non-leap) lunar date, or None outside the calendar."""
        for d in self.days:
            if (d.lunar_day, d.lunar_month, d.lunar_year, d.lunar_leap) == (lunar_day, lunar_month, lunar_year, False):
                return d.date
        return None

    def holiday_days(self, name: str) -> list[dt.date]:
        key = fold(name)
        return [d.date for d in self.days if d.holiday and fold(d.holiday) == key]


def _row(rows: dict[str, str], key: str, label: str) -> str:
    row = rows.get(key)
    if row is None:
        raise TimeLabelError("rule_missing", f"{label}: rulebook §2 has no row {key!r}")
    return row


def _expect(row: str, phrases: tuple[str, ...], label: str) -> None:
    if missing := [p for p in phrases if p not in row]:
        raise TimeLabelError("rule_changed", f"{label}: rulebook row no longer says {missing}")


def _month_end(year: int, month: int) -> dt.date:
    nxt = dt.date(year + (month == 12), month % 12 + 1, 1)
    return nxt - dt.timedelta(days=1)


def _quarter_start(year: int, quarter: int) -> dt.date:
    return dt.date(year, 3 * quarter - 2, 1)


def _shift_months(day: dt.date, months: int) -> dt.date:
    index = day.year * 12 + day.month - 1 + months
    return dt.date(index // 12, index % 12 + 1, 1)


def _year_without_year(start_this_year: dt.date, as_of: dt.date, rows: dict[str, str], label: str) -> int:
    row = _row(rows, ROW_NO_YEAR, label)
    _expect(row, ("nam nay", "khong sau hom nay", "nam truoc"), label)
    return as_of.year if start_this_year <= as_of else as_of.year - 1


def _week_start(rows: dict[str, str], label: str) -> int:
    match = _WEEK_START.search(_row(rows, ROW_WEEK, label))
    if match is None:
        raise TimeLabelError("rule_changed", f"{label}: rulebook row 'Tuần' gives no start weekday")
    return _WEEKDAYS[match.group(1)]


def _tet(year: int, calendar: Calendar | None, rows: dict[str, str], label: str) -> DateRange:
    row = _row(rows, ROW_TET, label)
    start, end = _TET_START.search(row), _TET_END.search(row)
    if start is None or end is None:
        raise TimeLabelError("rule_changed", f"{label}: rulebook Tết row gives no lunar window")
    if calendar is None:
        raise TimeLabelError("no_calendar", f"{label}: calendar.csv was not provided")
    s_month = _LUNAR_MONTH.get(start.group(2)) or int(start.group(2))
    e_month = _LUNAR_MONTH.get(end.group(2)) or int(end.group(2))
    # The window starts in lunar year Y-1 when its month is after the end month (23 tháng Chạp).
    first = calendar.solar(int(start.group(1)), s_month, year - 1 if s_month > e_month else year)
    last = calendar.solar(int(end.group(1)), e_month, year)
    if first is None or last is None:
        raise TimeLabelError("out_of_calendar", f"{label}: Tết {year} is outside calendar.csv")
    return DateRange(first, last)


def resolve_time_label(label: TimeLabel, as_of: dt.date, rulebook: str, calendar: Calendar | None = None) -> DateRange:
    """Inclusive day range a time label means on ``as_of``; raises ``TimeLabelError`` to abstain."""
    rows = rulebook_rows(rulebook)
    k = label.kind
    one_day = dt.timedelta(days=1)
    match k:
        case "day":
            assert label.date is not None
            return DateRange(label.date, label.date)
        case "range":
            assert label.start is not None and label.end is not None
            return DateRange(label.start, label.end)
        case "month":
            assert label.month is not None
            year = label.year or _year_without_year(dt.date(as_of.year, label.month, 1), as_of, rows, k)
            return DateRange(dt.date(year, label.month, 1), _month_end(year, label.month))
        case "quarter":
            assert label.quarter is not None
            year = label.year or _year_without_year(_quarter_start(as_of.year, label.quarter), as_of, rows, k)
            start = _quarter_start(year, label.quarter)
            return DateRange(start, _month_end(year, start.month + 2))
        case "year":
            assert label.year is not None
            return DateRange(dt.date(label.year, 1, 1), dt.date(label.year, 12, 31))
        case "today":
            return DateRange(as_of, as_of)
        case "yesterday":
            return DateRange(as_of - one_day, as_of - one_day)
        case "this_week" | "last_week":
            row = _row(rows, ROW_WEEK, k)
            start = as_of - dt.timedelta(days=(as_of.weekday() - _week_start(rows, k)) % 7)
            if k == "this_week":
                _expect(row, ("het hom nay",), k)
                return DateRange(start, as_of)
            _expect(row, ("ca tuan",), k)
            return DateRange(start - 7 * one_day, start - one_day)
        case "this_month":
            _expect(_row(rows, ROW_THIS_MONTH, k), ("tu ngay 1", "het hom nay"), k)
            return DateRange(as_of.replace(day=1), as_of)
        case "last_month":
            start = _shift_months(as_of, -1)
            return DateRange(start, _month_end(start.year, start.month))
        case "this_quarter":
            return DateRange(_quarter_start(as_of.year, (as_of.month - 1) // 3 + 1), as_of)
        case "last_quarter":
            start = _shift_months(_quarter_start(as_of.year, (as_of.month - 1) // 3 + 1), -3)
            return DateRange(start, _month_end(start.year, start.month + 2))
        case "this_year" | "year_to_date":
            _expect(_row(rows, ROW_YTD, k), ("01 01", "het hom nay"), k)
            return DateRange(dt.date(as_of.year, 1, 1), as_of)
        case "last_year":
            return DateRange(dt.date(as_of.year - 1, 1, 1), dt.date(as_of.year - 1, 12, 31))
        case "last_n_days":
            assert label.n is not None
            row = _row(rows, ROW_LAST_N, k)
            end = as_of if "ke ca hom nay" in row else as_of - one_day
            return DateRange(end - (label.n - 1) * one_day, end)
        case "days_from":
            assert label.date is not None and label.n is not None
            _expect(_row(rows, ROW_PRICE_WINDOW, k), ("n ngay ke tu d", "tinh ca d"), k)
            return DateRange(label.date, label.date + (label.n - 1) * one_day)
        case "until":
            _expect(_row(rows, ROW_UNTIL, k), ("tu dau du lieu",), k)
            return DateRange(None, label.date or as_of)
        case "holiday":
            assert label.name is not None
            if fold(label.name) in {"tet", "tet am lich", "tet nguyen dan"}:
                if label.year is not None:
                    return _tet(label.year, calendar, rows, k)
                current = _tet(as_of.year, calendar, rows, k)
                return current if current.start and current.start <= as_of else _tet(as_of.year - 1, calendar, rows, k)
            if calendar is None:
                raise TimeLabelError("no_calendar", f"{k}: calendar.csv was not provided")
            days = calendar.holiday_days(label.name)
            if not days:
                raise TimeLabelError("unknown_holiday", f"{label.name!r} is not a holiday in calendar.csv")
            if label.year is not None:
                days = [d for d in days if d.year == label.year]
            else:
                past = [d for d in days if d <= as_of]
                days = [d for d in past if d.year == past[-1].year] if past else []
            if not days:
                raise TimeLabelError("out_of_calendar", f"{label.name!r} has no day in the asked year")
            return DateRange(min(days), max(days))
        case _:
            raise TimeLabelError("invalid_time_label", f"unknown time kind {k!r}")


def resolve_compared_period(asked: TimeLabel, asked_range: DateRange, against: Compare, as_of: dt.date,
                            rulebook: str, calendar: Calendar | None = None) -> DateRange:
    """Range of the compared period of a period comparison (rulebook §2).

    "Tháng này" against "tháng trước" takes the same number of days of last month (day 1 to the same
    day number, or last month's end). ``preceding`` takes as many days right before the asked period.
    """
    one_day = dt.timedelta(days=1)
    if against.preceding:
        if asked_range.start is None:
            raise TimeLabelError("invalid_time_label", f"{asked.kind}: an open period has no preceding period")
        length = asked_range.end - asked_range.start
        end = asked_range.start - one_day
        return DateRange(end - length, end)
    if against.time is None:
        raise TimeLabelError("invalid_time_label", "comparison has no compared period")
    rng = resolve_time_label(against.time, as_of, rulebook, calendar)
    if asked.kind == "this_month" and against.time.kind == "last_month":
        row = _row(rulebook_rows(rulebook), ROW_THIS_MONTH, "this_month vs last_month")
        _expect(row, ("so voi thang truoc", "cung so ngay", "ngay trung so voi hom nay"), "this_month vs last_month")
        return DateRange(rng.start, min(rng.end, rng.end.replace(day=min(as_of.day, rng.end.day))))
    return rng
