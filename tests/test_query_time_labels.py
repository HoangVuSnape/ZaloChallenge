"""Relative time labels through ``answer_question`` (answer-path ticket 03).

Synthetic shop: one completed order of 1 VND every day from 2025-01-01 to 2025-06-30, so revenue of a
period equals the number of its days that have data. ``as_of_date`` is Wednesday 2025-05-14.
"""

import datetime as dt
import unittest

from datamate.query import Calendar, answer_question
from datamate.query.time_labels import CalendarDay
from tests.query_helpers import RULEBOOK, FakeModel, query, sme_gold

ORDERS = """
CREATE TABLE gold_order AS
SELECT 'HD' || CAST(d AS VARCHAR) AS order_id, CAST(d AS DATE) AS order_date,
       CAST(NULL AS TIMESTAMP) AS order_datetime, 'hoan_thanh' AS status, 'Hoàn thành' AS status_raw,
       CAST(NULL AS VARCHAR) AS customer_name, CAST(NULL AS VARCHAR) AS payment_method,
       1 AS order_goods_amount
FROM range(DATE '2025-01-01', DATE '2025-07-01', INTERVAL 1 DAY) t(d)
"""
AS_OF = dt.date(2025, 5, 14)
# Lunar dates that matter: 23 tháng Chạp 2024 = 2025-01-22, mùng 10 tháng Giêng 2025 = 2025-02-07.
LUNAR = {dt.date(2025, 1, 22): (23, 12, 2024), dt.date(2025, 2, 7): (10, 1, 2025),
         dt.date(2024, 2, 2): (23, 12, 2023), dt.date(2024, 2, 19): (10, 1, 2024)}
HOLIDAYS = {dt.date(2025, 4, 7): "Giỗ tổ", dt.date(2024, 4, 18): "Giỗ tổ", dt.date(2025, 1, 29): "Tết"}


def calendar() -> Calendar:
    days, day = [], dt.date(2024, 1, 1)
    while day <= dt.date(2025, 12, 31):
        lunar = LUNAR.get(day, (0, 0, 0))
        days.append(CalendarDay(day, *lunar, False, HOLIDAYS.get(day, "")))
        day += dt.timedelta(days=1)
    return Calendar(days)


GOLD = sme_gold([ORDERS], {"gold_order"})
CALENDAR = calendar()


def ask(time, rulebook=RULEBOOK, as_of=AS_OF, measure="doanh_thu"):
    model = FakeModel(query(measure, time))
    return answer_question("q", "câu hỏi", as_of, GOLD, rulebook, CALENDAR, model)


class TestRelativeTimeLabels(unittest.TestCase):
    def test_each_label_resolves_against_as_of_date(self):
        cases = {
            "today": ({"kind": "today"}, 1, ("2025-05-14", "2025-05-14")),
            "yesterday": ({"kind": "yesterday"}, 1, ("2025-05-13", "2025-05-13")),
            "this week": ({"kind": "this_week"}, 3, ("2025-05-12", "2025-05-14")),
            "last week": ({"kind": "last_week"}, 7, ("2025-05-05", "2025-05-11")),
            "this month": ({"kind": "this_month"}, 14, ("2025-05-01", "2025-05-14")),
            "last month": ({"kind": "last_month"}, 30, ("2025-04-01", "2025-04-30")),
            "this quarter": ({"kind": "this_quarter"}, 44, ("2025-04-01", "2025-05-14")),
            "last quarter": ({"kind": "last_quarter"}, 90, ("2025-01-01", "2025-03-31")),
            "this year": ({"kind": "this_year"}, 134, ("2025-01-01", "2025-05-14")),
            "year to date": ({"kind": "year_to_date"}, 134, ("2025-01-01", "2025-05-14")),
            "last 7 days": ({"kind": "last_n_days", "n": 7}, 7, ("2025-05-08", "2025-05-14")),
            "until day D": ({"kind": "until", "date": "2025-01-10"}, 10, (None, "2025-01-10")),
            "until today": ({"kind": "until"}, 134, (None, "2025-05-14")),
            "month without year, not after today": ({"kind": "month", "month": 3}, 31, ("2025-03-01", "2025-03-31")),
            "quarter without year": ({"kind": "quarter", "quarter": 2}, 44, ("2025-04-01", "2025-06-30")),
            "Tết 2025": ({"kind": "holiday", "name": "Tết", "year": 2025}, 17, ("2025-01-22", "2025-02-07")),
            "dịp Tết, no year": ({"kind": "holiday", "name": "dịp tết"}, None, None),
            "calendar holiday": ({"kind": "holiday", "name": "Giỗ Tổ"}, 1, ("2025-04-07", "2025-04-07")),
            "partly outside data": ({"kind": "range", "start": "2024-12-25", "end": "2025-01-03"}, 3,
                                    ("2024-12-25", "2025-01-03")),
        }
        for name, (time, value, span) in cases.items():
            with self.subTest(label=name):
                result = ask(time)
                if value is None:     # "dịp tết" is not the calendar's holiday name: abstain, never guess
                    self.assertEqual(result.answer.type, "abstain")
                    continue
                assert span is not None
                self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "number", "answer": value},
                                 result.log["reason"])
                self.assertEqual(result.log["time_range"], {"start": span[0], "end": span[1]})

    def test_tet_without_year_is_the_latest_tet_started_by_today(self):
        result = ask({"kind": "holiday", "name": "Tết"})
        self.assertEqual(result.log["time_range"], {"start": "2025-01-22", "end": "2025-02-07"})
        early = ask({"kind": "holiday", "name": "Tết"}, as_of=dt.date(2025, 1, 10))
        self.assertEqual(early.log["time_range"], {"start": "2024-02-02", "end": "2024-02-19"})
        self.assertEqual(early.answer.type, "unanswerable")   # Tết 2024 is before the first day of data (§7)

    def test_week_definition_follows_the_rulebook(self):
        sunday = RULEBOOK.replace("bắt đầu thứ Hai. Tuần này: từ thứ Hai", "bắt đầu Chủ nhật. Tuần này: từ Chủ nhật")
        this_week = ask({"kind": "this_week"}, rulebook=sunday)
        self.assertEqual(this_week.log["time_range"], {"start": "2025-05-11", "end": "2025-05-14"})
        self.assertEqual(this_week.answer.value, 4)
        last_week = ask({"kind": "last_week"}, rulebook=sunday)
        self.assertEqual(last_week.log["time_range"], {"start": "2025-05-04", "end": "2025-05-10"})

    def test_last_n_days_follows_the_rulebook(self):
        without_today = RULEBOOK.replace("N ngày liền nhau kể cả hôm nay", "N ngày liền nhau trước hôm nay")
        result = ask({"kind": "last_n_days", "n": 7}, rulebook=without_today)
        self.assertEqual(result.log["time_range"], {"start": "2025-05-07", "end": "2025-05-13"})

    def test_tet_window_follows_the_rulebook(self):
        longer = RULEBOOK.replace("mùng 10 tháng Giêng", "mùng 7 tháng Giêng").replace(
            "23 tháng Chạp", "23 tháng 12")
        # Mùng 7 is not in the synthetic calendar: the window cannot be placed, so abstain.
        self.assertEqual(ask({"kind": "holiday", "name": "Tết", "year": 2025}, rulebook=longer).answer.type, "abstain")

    def test_hard_abstain_with_reason(self):
        no_week_row = "\n".join(line for line in RULEBOOK.splitlines() if not line.startswith("| Tuần "))
        cases = {
            "unknown label": ({"kind": "mua_he"}, RULEBOOK, "invalid_time_label"),
            "unknown holiday": ({"kind": "holiday", "name": "Lễ Tình nhân"}, RULEBOOK, "unknown_holiday"),
            "entirely after today": ({"kind": "day", "date": "2025-06-01"}, RULEBOOK, "out_of_data_range"),
            "week rule missing": ({"kind": "this_week"}, no_week_row, "rule_missing"),
        }
        for name, (time, rulebook, kind) in cases.items():
            with self.subTest(case=name):
                result = ask(time, rulebook=rulebook)
                self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "abstain"})
                self.assertTrue(result.log["reason"].startswith(kind), result.log["reason"])

    def test_period_entirely_before_the_data_is_unanswerable(self):
        # Rulebook §7: no data is not 0. A future period stays an abstain (a misread label is likelier).
        # "Tháng 6" without a year asked on 2025-05-14 is June 2024 (§2), also before the data.
        for time in ({"kind": "year", "year": 2024}, {"kind": "month", "month": 6}):
            with self.subTest(time=time):
                result = ask(time)
                self.assertEqual(result.answer.type, "unanswerable")
                self.assertTrue(result.log["reason"].startswith("out_of_data_range"), result.log["reason"])
                self.assertEqual(result.answer.submission("q")["type"], "unanswerable")


if __name__ == "__main__":
    unittest.main()
