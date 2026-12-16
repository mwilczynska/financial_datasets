"""Constant-maturity par Treasury model shared by the STT, ITT and LTT builders.

Each step between two consecutive yield observations holds one bond:

* On the earlier observation a new semi-annual par bond is issued at the
  target maturity. Its coupon is the par coupon of the earlier curve, so the
  bond starts on a coupon date with no accrued interest and a price of par.
* The bond's cash flows are rolled forward by the calendar days elapsed to the
  later observation and repriced on the later curve. Every cash flow moves,
  not only the final one.
* Total return is the change in dirty price plus any coupon paid inside the
  step. Price return is the change in clean price: the dirty price less the
  coupon accrued over the elapsed calendar days.

A weekend or holiday therefore accrues its full calendar time, and income is
counted once: through the dirty price, which the separate accrued-coupon term
only splits out for the price-return column.
"""

from __future__ import annotations

import math
from typing import Callable


DAYS_PER_YEAR = 365.25
COUPONS_PER_YEAR = 2
COUPON_PERIOD_YEARS = 1.0 / COUPONS_PER_YEAR

Discount = Callable[[float], float]


def cash_flow_times(maturity_years: float) -> list[float]:
    """Coupon times in years, counted back from maturity in half-year steps."""
    if maturity_years <= 0:
        raise ValueError("Maturity must be positive")
    times: list[float] = []
    remaining = maturity_years
    while remaining > 1e-12:
        times.append(remaining)
        remaining -= COUPON_PERIOD_YEARS
    return sorted(times)


def accrued_fraction(maturity_years: float) -> float:
    """Fraction of a coupon period elapsed since the last coupon date."""
    first = cash_flow_times(maturity_years)[0]
    return (COUPON_PERIOD_YEARS - first) / COUPON_PERIOD_YEARS


def par_coupon(discount: Discount, maturity_years: float) -> float:
    """Annual coupon rate that prices the bond at par on the given curve."""
    times = cash_flow_times(maturity_years)
    annuity = sum(discount(time) for time in times) / COUPONS_PER_YEAR
    if annuity <= 0:
        raise ValueError("Discount factors must be positive")
    return (1.0 - discount(times[-1])) / annuity


def step_returns(
    previous_discount: Discount,
    current_discount: Discount,
    maturity_years: float,
    elapsed_days: int,
) -> tuple[float, float]:
    """Price and total return of a par bond held across one observation step."""
    if elapsed_days <= 0:
        raise ValueError("Elapsed days must be positive")
    times = cash_flow_times(maturity_years)
    coupon = par_coupon(previous_discount, maturity_years)
    coupon_payment = coupon / COUPONS_PER_YEAR
    flows = [coupon_payment] * len(times)
    flows[-1] += 1.0

    start_dirty = sum(flow * previous_discount(time) for flow, time in zip(flows, times))
    start_clean = start_dirty - coupon_payment * accrued_fraction(maturity_years)

    elapsed_years = elapsed_days / DAYS_PER_YEAR
    end_dirty = 0.0
    received = 0.0
    for flow, time in zip(flows, times):
        remaining = time - elapsed_years
        if remaining <= 0:
            received += flow
        else:
            end_dirty += flow * current_discount(remaining)
    remaining_times = [time - elapsed_years for time in times if time - elapsed_years > 0]
    end_accrued = 0.0
    if remaining_times:
        since_last = COUPON_PERIOD_YEARS - remaining_times[0]
        end_accrued = coupon_payment * max(0.0, since_last) / COUPON_PERIOD_YEARS
    end_clean = end_dirty - end_accrued

    price_return = end_clean / start_clean - 1.0
    total_return = (end_dirty + received) / start_dirty - 1.0
    return price_return, total_return


def zero_curve_discount(zero_rate: Callable[[float], float]) -> Discount:
    """Discount factors from a continuously compounded zero-rate function."""
    return lambda time: math.exp(-zero_rate(time) * time)


def flat_yield_discount(yield_rate: float) -> Discount:
    """Discount factors at one continuously compounded yield."""
    return lambda time: math.exp(-yield_rate * time)
