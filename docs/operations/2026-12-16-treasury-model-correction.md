# Treasury model correction, 2026-12-16

## What was wrong

The STT, ITT and LTT builders priced their pre-fund model segments with the
same two lines. Each trading-day row shortened the bond's maturity by one
calendar day (`1/365.25` year) and added one 365.25th of the annual coupon as
carry, while the pricing functions kept coupon dates on a fixed half-year grid
and moved only the final cash flow. Two errors followed:

- About 250 rows a year covered only about 68% of calendar time, so weekends
  and holidays earned nothing.
- The accretion of the shortened final cash flow is itself income, which the
  separate carry term credited again.

For a two-year bond the final cash flow carries most of the value, so the
double count dominated and STT overstated returns. For a 25-year bond the final
cash flow is small, so the missing calendar time dominated and LTT understated
returns. At 8.5 years the two nearly cancelled.

| Dataset | Model segment | Published | Corrected |
|---|---|---|---|
| STT | 1970-01-02 to 1991-10-28 | 11.81% a year (level 1142) | 9.32% a year (level 699) |
| ITT | 1970-01-02 to 1991-10-28 | 9.40% a year | 9.24% a year |
| LTT | 1970-01-02 to 1986-05-19 | 6.16% a year (4.31% over 1971–1985) | 8.40% a year (6.57% over 1971–1985) |

Independent checks agree with the corrected levels. Over February 1970 to
October 1982 corrected STT compounds at 8.48% a year against 8.46% for the
1–3-year sector of Stocker's observed Treasury Bulletin prices
([Mendeley Data](https://data.mendeley.com/datasets/j4c325yrgg/1), CC BY 4.0),
where the published STT gave 10.97%. The remaining LTT gap to published 20-year
Treasury returns comes from the 10-year yield input used for 1971–1977, which
is a separate input issue.

## What changed

- `src/treasury_model.py` holds one par-bond step for all three builders. On
  each curve date a new semi-annual bond is issued at par; every cash flow is
  rolled forward by the calendar days to the next curve date and repriced.
  Total return is the change in dirty price, and price return the change in
  clean price.
- `tests/automation/test_treasury_model.py` checks that on an unchanged flat
  curve a rolled bond earns exactly its yield over calendar time, that weekends
  accrue three days, that the bond starts at par, and that price return
  excludes accrued coupon. The published model fails the first two checks.
- `scripts/rechain_treasury_models.py` regenerated the published files without
  refetching observed fund data:
  - STT, ITT and LTT model rows were rebuilt by the builders' own code from the
    cached Federal Reserve curve and `^TYX` inputs. Before the change, the old
    code on the same inputs reproduced every published model return within
    5e-11, so the inputs are unchanged.
  - Every VFISX, VFITX, VUSTX, SHY, IEF and TLT return is published unchanged;
    those segments move only by a constant level factor.
  - STT2X, ITT2X, ITT3X, LTT2X and LTT3X model returns moved by L times the
    change in their base's daily return, which is exact because the
    daily-reset model is linear in the base return. Observed fund segments and
    calibrated spreads are unchanged, because the calibration overlaps are
    observed fund data.
  - GLSTBOND model returns moved by the U.S. leg's JST GDP weight times the
    change in STT. A full GLSTBOND rebuild with the corrected STT reproduces
    the repaired change within 1.3e-9.
  - GLBOND's JST-anchored path was rebuilt twice from cached static inputs,
    with the published and the corrected ITT, and only the difference was
    applied. Its annual JST anchors are unchanged, and GLBOND2X moved by twice
    GLBOND's change in daily return.
- The USD cash-distribution companions were regenerated because their payout
  models read Treasury income, and the regular 400-day source reconciliation
  ran with them.

## Final-level change

| Dataset | Corrected / published final level |
|---|---|
| STT | 0.612 |
| ITT | 0.969 |
| LTT | 1.407 |
| STT2X | 0.375 |
| ITT2X | 0.940 |
| ITT3X | 0.914 |
| LTT2X | 1.983 |
| LTT3X | 2.804 |
| GLSTBOND | 0.817 |
| GLBOND | 1.000 |
| GLBOND2X | 1.000 |
