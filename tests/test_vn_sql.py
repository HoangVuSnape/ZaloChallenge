"""The VN parser as DuckDB functions and the gold casts built on it (gold-cleaning ticket 03).

Synthetic values only. Covers the shapes that ``TRY_CAST`` reads wrongly or not at all, the
column-level decimal mark, and identifiers that must stay verbatim.
"""

import unittest
from typing import Any

import duckdb

from datamate.semantic.gold import GoldType
from datamate.semantic.gold_builder import cast_sql
from datamate.semantic.vn_sql import decide_decimal_mark, decimal_mark_sql, register_vn_functions


def values(column: list[Any], expr_for, sql_type: str = "VARCHAR") -> list[Any]:
    con = duckdb.connect()
    register_vn_functions(con)
    register_vn_functions(con)          # idempotent
    _ = con.execute(f"CREATE TABLE s (i INTEGER, v {sql_type})")
    _ = con.executemany("INSERT INTO s VALUES (?, ?)", [[i, v] for i, v in enumerate(column)])
    rows = con.execute(f"SELECT {expr_for('v')} FROM s ORDER BY i").fetchall()
    con.close()
    return [r[0] for r in rows]


class TestNumbers(unittest.TestCase):
    def test_money_shapes(self):
        raw = ["3,035tr", "1tr2", "55k", "(50.000)", "1.500", "1.250.000 đ", "15.000-", None, "", "D1", "abc"]
        got = values(raw, lambda c: cast_sql(c, GoldType.BIGINT))
        self.assertEqual(got, [3_035_000, 1_200_000, 55_000, -50_000, 1_500, 1_250_000, -15_000,
                               None, None, None, None])

    def test_quantity_shapes(self):
        raw = ["2", "1,5", "0,25", "3 hộp", "2.5"]
        self.assertEqual(values(raw, lambda c: cast_sql(c, GoldType.DOUBLE)), [2.0, 1.5, 0.25, 3.0, 2.5])

    def test_native_numbers_skip_the_parser(self):
        self.assertEqual(values([1500.0, -2.5, None], lambda c: cast_sql(c, GoldType.DOUBLE), "DOUBLE"),
                         [1500.0, -2.5, None])

    def test_ambiguous_comma_follows_the_column(self):
        # Without evidence "27,333" is thousands; with a decimal comma elsewhere in the column it is 27.333.
        self.assertEqual(values(["27,333"], lambda c: cast_sql(c, GoldType.DOUBLE)), [27333.0])
        self.assertEqual(values(["27,333"], lambda c: cast_sql(c, GoldType.DOUBLE, ",")), [27.333])
        self.assertEqual(values(["27.333"], lambda c: cast_sql(c, GoldType.DOUBLE, ".")), [27.333])

    def test_decimal_mark_decision(self):
        def counts(column: list[Any]) -> tuple[int, int]:
            comma, dot = decimal_mark_sql("v")
            con = duckdb.connect()
            _ = con.execute("CREATE TABLE s (v VARCHAR)")
            _ = con.executemany("INSERT INTO s VALUES (?)", [[v] for v in column])
            row = con.execute(f"SELECT {comma}, {dot} FROM s").fetchone()
            assert row is not None
            return int(row[0]), int(row[1])

        self.assertEqual(decide_decimal_mark(*counts(["27,333", "1,5", "2,25"])), ",")
        self.assertEqual(decide_decimal_mark(*counts(["27.333", "0.5"])), ".")
        self.assertEqual(decide_decimal_mark(*counts(["27,333", "1.500.000"])), "")
        self.assertEqual(decide_decimal_mark(*counts(["1,5", "2.25"])), "")     # contradictory: undecided


class TestIdentifiersAndDates(unittest.TestCase):
    def test_identifiers_stay_verbatim(self):
        raw = ["D1", "001", " HD-0012 ", "0912345678", "", None]
        self.assertEqual(values(raw, lambda c: cast_sql(c, GoldType.VARCHAR)),
                         ["D1", "001", "HD-0012", "0912345678", None, None])

    def test_dates(self):
        import datetime as dt
        raw = ["2025-06-01", "01/06/2025", "1 thg 6 2025", "45809", "không rõ", None]
        got = values(raw, lambda c: cast_sql(c, GoldType.DATE))
        self.assertEqual(got[:4], [dt.date(2025, 6, 1)] * 4)
        self.assertEqual(got[4:], [None, None])

    def test_timestamp_falls_back_to_day(self):
        import datetime as dt
        got = values(["01/06/2025 14:30", "1 thg 6 2025"], lambda c: cast_sql(c, GoldType.TIMESTAMP))
        self.assertEqual(got, [dt.datetime(2025, 6, 1, 14, 30), dt.datetime(2025, 6, 1)])


if __name__ == "__main__":
    _ = unittest.main()
