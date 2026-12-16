"""Invariants of GLSTOCK's early U.S. daily plus ex-U.S. monthly path."""

from datetime import date, timedelta
from decimal import Decimal

from src import build_global_stocks as glstock


def weekdays(start: date, end: date) -> list[str]:
    days = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
    return [day.isoformat() for day in days if day.weekday() < 5]


def synthetic_inputs():
    days = weekdays(date(1989, 1, 2), date(1990, 3, 30))
    uslcap = [(day, Decimal("0.001") if index % 3 else Decimal("-0.002")) for index, day in enumerate(days)]
    months = sorted({day[:7] for day in days})
    exus = {month: (Decimal("0.01") * (1 if index % 2 else -1), Decimal("0.4")) for index, month in enumerate(months)}
    return uslcap, exus


def test_anchored_year_compounds_to_msci_and_months_keep_relative_shape():
    uslcap, exus = synthetic_inputs()
    path = glstock.global_path_returns(uslcap, "1990-03-01", exus)
    growth = Decimal("1")
    for day, (ret, flag) in path.items():
        if day.startswith("1989"):
            growth *= Decimal("1") + ret
            assert flag == glstock.MSCI_ANNUAL_SCALED_FLAG
    assert abs(growth - (Decimal("1") + glstock.MSCI_WORLD_GROSS_ANNUAL_RETURNS[1989])) < Decimal("1e-20")


def test_unanchored_month_compounds_to_the_us_exus_blend():
    uslcap, exus = synthetic_inputs()
    path = glstock.global_path_returns(uslcap, "1990-03-01", exus)
    february = [(day, ret) for day, ret in uslcap if day.startswith("1990-02")]
    us_growth = Decimal("1")
    for _, ret in february:
        us_growth *= Decimal("1") + ret
    exus_return, weight = exus["1990-02"]
    target = weight * (us_growth - 1) + (1 - weight) * exus_return
    growth = Decimal("1")
    for day, _ in february:
        ret, flag = path[day]
        assert flag == glstock.GLOBAL_PATH_GAP_FLAG
        growth *= Decimal("1") + ret
    assert abs(growth - (Decimal("1") + target)) < Decimal("1e-20")
    assert "1990-03-01" not in path
