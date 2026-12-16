"""Invariant tests for the shared constant-maturity par Treasury model.

On an unchanged flat curve a rolled bond's dirty price grows at exactly the
continuously compounded yield over calendar time, whatever the observation
calendar. The STT/LTT accrual defect fixed in December 2026 (income counted
twice for short bonds, a third of calendar time missed for long bonds) fails
these checks.
"""

import math
from datetime import date, timedelta

import pytest

from src.treasury_model import (
    accrued_fraction,
    cash_flow_times,
    flat_yield_discount,
    par_coupon,
    step_returns,
    zero_curve_discount,
)


def weekday_steps(start: date, end: date) -> list[int]:
    days = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
    trading = [day for day in days if day.weekday() < 5]
    return [(later - earlier).days for earlier, later in zip(trading, trading[1:])]


@pytest.mark.parametrize("maturity", [2.0, 8.5, 25.0])
@pytest.mark.parametrize("yield_rate", [0.03, 0.08, 0.14])
def test_still_flat_curve_total_return_equals_yield_over_calendar_time(maturity, yield_rate):
    steps = weekday_steps(date(1981, 1, 1), date(1981, 12, 31))
    curve = flat_yield_discount(yield_rate)
    growth = 1.0
    for elapsed in steps:
        growth *= 1.0 + step_returns(curve, curve, maturity, elapsed)[1]
    assert growth == pytest.approx(math.exp(yield_rate * sum(steps) / 365.25), rel=1e-12)


def test_weekend_step_accrues_three_calendar_days():
    curve = flat_yield_discount(0.06)
    _, friday_to_monday = step_returns(curve, curve, 2.0, 3)
    _, one_day = step_returns(curve, curve, 2.0, 1)
    assert 1.0 + friday_to_monday == pytest.approx((1.0 + one_day) ** 3, rel=1e-14)


@pytest.mark.parametrize("maturity", [2.0, 8.5, 25.0])
def test_par_bond_starts_at_par_on_a_coupon_date(maturity):
    curve = zero_curve_discount(lambda time: 0.02 + 0.004 * time)
    coupon = par_coupon(curve, maturity)
    times = cash_flow_times(maturity)
    price = sum(coupon / 2 * curve(time) for time in times) + curve(times[-1])
    assert price == pytest.approx(1.0, abs=1e-14)
    assert accrued_fraction(maturity) == 0.0
    assert times[0] == pytest.approx(0.5)


def test_price_return_excludes_accrued_coupon():
    curve = flat_yield_discount(0.07)
    price_return, total_return = step_returns(curve, curve, 8.5, 1)
    coupon = par_coupon(curve, 8.5)
    assert total_return - price_return == pytest.approx(coupon / 365.25, rel=1e-6)


def test_still_upward_curve_earns_roll_down_above_the_par_yield():
    curve = zero_curve_discount(lambda time: 0.03 + 0.002 * time)
    coupon = par_coupon(curve, 8.5)
    _, total_return = step_returns(curve, curve, 8.5, 30)
    assert total_return > coupon * 30 / 365.25


def test_mcculloch_kwon_anchor_makes_each_month_compound_to_its_target():
    from src import build_intermediate_term_us_treasury as itt

    days = []
    current = date(1970, 1, 2)
    while current <= date(1970, 3, 31):
        if current.weekday() < 5:
            days.append(current.isoformat())
        current += timedelta(days=1)
    levels, level = {}, 100.0
    for index, day in enumerate(days):
        level *= 1.0 + (0.0003 if index % 2 else -0.0001)
        levels[day] = {"Date": day, "Close": level * 0.99, "Adj Close": level}
    flat = [(0.0, 0.07), (30.0, 0.07)]
    curves = {"1969-12": flat, "1970-01": flat, "1970-02": [(0.0, 0.065), (30.0, 0.065)], "1970-03": flat}
    anchored = itt.anchor_to_mcculloch_kwon(levels, curves, (0.0, 0.0))
    january_end, february_end = "1970-01-30", "1970-02-27"
    expected = itt.step_returns(itt.zero_curve_discount(lambda t: 0.07), itt.zero_curve_discount(lambda t: 0.065), 8.5, 28)
    got = anchored[february_end]["Adj Close"] / anchored[january_end]["Adj Close"] - 1.0
    assert got == pytest.approx(expected[1], rel=1e-12)
    assert {value["Quality Flag"] for value in anchored.values()} == {itt.MK_ANCHORED_FLAG}


def test_ltt_yield_source_switch_books_no_level_gap():
    from src import build_long_term_us_treasury as ltt

    curves = [{"Date": day, "SVENY10": 0.05, "BETA0": 5.0, "BETA1": 0.0, "BETA2": 0.0, "TAU1": 1.0}
              for day in ("1977-02-11", "1977-02-14", "1977-02-15", "1977-02-16")]
    h15 = {"1977-02-11": 0.074, "1977-02-14": 0.074, "1977-02-15": 0.074, "1977-02-16": 0.074}
    tyx = {"1977-02-15": 0.0775, "1977-02-16": 0.0775}  # 35 bp above the 20-year yield, unchanged
    levels = ltt.build_fed_synthetic_rows(curves, "1977-03-01", tyx, h15)
    switch = levels["1977-02-15"]["Adj Close"] / levels["1977-02-14"]["Adj Close"] - 1.0
    after = levels["1977-02-16"]["Adj Close"] / levels["1977-02-15"]["Adj Close"] - 1.0
    assert 0.0 < switch < 0.001
    assert 0.0 < after < 0.001


def test_ltt_par_yields_are_converted_to_continuous_compounding():
    from src import build_long_term_us_treasury as ltt

    assert ltt.continuous_from_bond_equivalent(0.12) == pytest.approx(2 * math.log(1.06), rel=1e-15)
