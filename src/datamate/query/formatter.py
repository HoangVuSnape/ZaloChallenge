"""Format a computed value into the answer the rulebook §9 asks for.

The catalog gives each measure its answer type and rounding; the rulebook rows for ``number`` and
``percent`` are checked at run time so a split whose format rules differ is an abstain, not a guess.
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

from datamate.core.text import fold
from datamate.semantic.metadata import AnswerFormat, RuleRef, rulebook_rows

# Rulebook §9 rows each answer type relies on (folded first cell -> phrases that must appear).
FORMAT_RULES: dict[str, RuleRef] = {
    "number": RuleRef("9", "number", ("json number", "tien la so nguyen vnd")),
    "percent": RuleRef("9", "percent", ("so phan tram", "khong kem ky hieu")),
    "string": RuleRef("9", "string", ("ten nhu trong du lieu",)),
    "list": RuleRef("9", "list", ("mang json", "co thu tu")),
    "date": RuleRef("9", "date", ("yyyy mm dd", "yyyy mm")),
    "boolean": RuleRef("9", "boolean", ("true", "false")),
    "table": RuleRef("9", "table", ("columns", "rows", "o so la json number")),
}
# Rulebook §1 rows a comparison relies on (sign and direction of the result).
COMPARE_RULES: dict[str, RuleRef] = {
    "pct_change": RuleRef("1", "Phần trăm thay đổi, tăng trưởng", ("so voi ky truoc", "giam thi ra so am")),
    "difference": RuleRef("1", "Chênh lệch, hơn / kém, tăng / giảm bao nhiêu (số, không phải %)",
                          ("ky hoi ky so", "it hon ra so am")),
}
PERCENT_CHANGE = AnswerFormat("percent", 2, "half_even")   # §9: percents keep 2 decimals
RATIO = AnswerFormat("number", 2, "half_even")
DEFAULT_ROUND = 2   # rulebook §9: other numbers and percents keep 2 decimals unless a rule says otherwise
_MODES = {"half_up": ROUND_HALF_UP, "half_even": ROUND_HALF_EVEN}


class FormatError(ValueError):
    def __init__(self, kind: str, detail: str) -> None:
        super().__init__(f"{kind}: {detail}")
        self.kind = kind
        self.detail = detail


def check_format_rule(answer_type: str, rulebook: str) -> None:
    ref = FORMAT_RULES.get(answer_type)
    if ref is None:
        raise FormatError("unsupported_answer_type", answer_type)
    row = rulebook_rows(rulebook).get(fold(ref.anchor))
    if row is None:
        raise FormatError("rule_missing", f"rulebook §9 has no {answer_type!r} row")
    if missing := [p for p in ref.expect if p not in row]:
        raise FormatError("rule_changed", f"rulebook §9 {answer_type!r} row no longer says {missing}")


def check_compare_rule(op: str, rulebook: str) -> None:
    """Hard abstain when the §1 row defining a comparison's sign is missing or reads differently."""
    ref = COMPARE_RULES.get(op)
    if ref is None:
        return
    row = rulebook_rows(rulebook).get(fold(ref.anchor))
    if row is None:
        raise FormatError("rule_missing", f"rulebook §{ref.section} has no row {ref.anchor!r}")
    if missing := [p for p in ref.expect if p not in row]:
        raise FormatError("rule_changed", f"rulebook row {ref.anchor!r} no longer says {missing}")


def format_value(value: float, fmt: AnswerFormat, rulebook: str) -> int | float:
    """JSON number for ``value``: percents in percent units, rounded per the catalog and rulebook."""
    check_format_rule(fmt.type, rulebook)
    digits = DEFAULT_ROUND if fmt.round is None else fmt.round
    number = Decimal(repr(float(value)))
    if fmt.type == "percent":
        number *= 100
    rounded = number.quantize(Decimal(1).scaleb(-digits), rounding=_MODES[fmt.rounding])
    return int(rounded) if digits == 0 else float(rounded)
