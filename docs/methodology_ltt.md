# LTT — Long-Term U.S. Treasury (TLT-like, 20+ Year)

Dataset identifier: `long_term_us_treasury`

Backtest alias: `LTT`

Status: complete model-derived public-source dataset; CRSP/WRDS constituent-level build is the preferred future upgrade

## Asset Definition

`LTT` approximates TLT-like long-duration nominal U.S. Treasury exposure: bonds with roughly 20+ years remaining maturity, with coupon/distribution reinvestment reflected in `Adj Close` and `Total Return`.

- `Close`: normalized price-return index (no OHLCV; source data is fund/model-level, not tick-level).
- `Adj Close`: normalized total-return index including coupon carry.
- `Price Return` and `Total Return` differ because coupons are included in `Adj Close` but not in `Close`.

## Output Files

| File | Path |
|---|---|
| CSV | `data/processed/long_term_us_treasury.csv` |
| Parquet | `data/processed/long_term_us_treasury.parquet` |
| Manifest | `sources/manifests/long_term_us_treasury.yml` |
| Citation notes | `sources/citations/long_term_us_treasury.md` |
| Build script | `src/build_long_term_us_treasury.py` |
| Update script | `src/update_long_term_us_treasury.py` |
| Test file | `tests/validation/test_long_term_us_treasury_contract.py` |

Coverage starts on `1969-12-31`, a base observation; the first return is 1970-01-02. The pre-VUSTX segment is model-derived, not observed fund or index history.

## Source Chain

| Segment | Dates | Source | Quality flag |
|---|---|---|---|
| Fed model | 1969-12-31 – 1986-05-19 | Federal Reserve nominal yield curve, 25-year synthetic par Treasury | `model_fed_yield_curve_25y_par_treasury_total_return` |
| VUSTX proxy | 1986-05-20 – 2002-07-30 | Yahoo Finance chart API, VUSTX adjusted close | `observed_yahoo_vustx_long_treasury_total_return_proxy` |
| TLT observed | 2002-07-31 – present | Yahoo Finance chart API, TLT adjusted close | `observed_yahoo_tlt_20_plus_treasury_total_return` |

Within the Fed model segment, the **yield input** follows a stability hierarchy across sub-periods (see Build Method below).

## Production Sources

- **Federal Reserve Nominal Yield Curve CSV** (`https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv`): daily fitted nominal zero-curve parameters from 1961 to present; `SVENY25`/`SVENY30` pre-computed smoothed zero rates used where available (from Nov 1985 to VUSTX start).
- **Yahoo Finance chart API ^TYX**: CBOE 30-year Treasury yield index; available from 1977-02-15; used as the primary observed long-rate input for the 1977–1985 sub-period.
- **Federal Reserve H.15 20-year Treasury constant-maturity yield** (`RIFLGFCY20_N.B` in the H.15 package `https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip`; daily from 1962-01-02): the long-rate input for 1969-12-31 to 1977-02-14. Only the extracted series is cached (`sources/raw/long_term_us_treasury_h15_20y_cmt.csv`).
- **Fed curve `SVENY10`, then the Svensson-fitted 10-year rate**: fallback only, for a day with no long yield within five days. Before December 2026 these 10-year yields were the input for all of 1970–1977, below the 20–30 year yields a TLT-like bond earns; the Svensson parameters are ill-conditioned when extrapolated to 25 years in this period, which is why the pre-computed SVENY25 is NaN before Nov 1985.
- **Yahoo Finance chart API VUSTX**: Vanguard Long-Term Treasury Fund Investor Shares adjusted-close returns from approximately 1986-05-19 until TLT history is available.
- **Yahoo Finance chart API TLT**: iShares 20+ Year Treasury Bond ETF adjusted-close returns from approximately 2002-07-31 onward.

## Validation Sources

- **Raw VUSTX Yahoo chart payload**: exact daily return match against the processed VUSTX segment.
- **Raw TLT Yahoo chart payload**: exact daily return match against the processed TLT segment.
- **Federal Reserve yield curve raw CSV**: rebuilds the model-derived pre-VUSTX `Adj Close`, which compounds from 100 to about 389 by 1986-05-19 (8.7% a year) and at 7.23% a year over 1971–1985, against 7.55% for the CRSP-based 20-year Treasury returns published by the CFA Institute Research Foundation (2026); the longer 25-year maturity accounts for much of the gap. Before December 2026 the segment accrued coupon for one calendar day per trading row, about 68% of each year's coupon, and compounded at 6.2% a year (4.3% over 1971–1985); see the [2026-12-16 correction](operations/2026-12-16-treasury-model-correction.md).

## Rejected or Limited Sources

- **Svensson BETA extrapolation at 25 years**: rejected as the primary long-rate input for the pre-1985 period. The BETA0 parameter (the long-run asymptote of the yield curve) is numerically ill-conditioned in the early 1970s, causing the fitted 25-year yield to oscillate by hundreds of basis points on consecutive days. The Federal Reserve's own pre-computed `SVENY25` column is `NaN` before November 1985, which is the Fed's signal that these extrapolated values are unreliable. Using these raw parameters produced a spurious ~38% intra-year drawdown in 1970.
- **FRED DGS30**: daily 30-year constant-maturity yield; a candidate model input. Its initial CSV retrieval timed out, so the implemented 1977–1985 sub-period uses Yahoo `^TYX`. The later FRED CPI retrieval repair does not reassess DGS30 or replace this historical input. Treasury issued no 30-year bonds from 2002-02-18 to 2006-02-09, but the Federal Reserve's H.15 30-year series (and FRED DGS30) now carries values for that period: 1,250 daily observations in 2002-2006 in the H.15 package checked on 2026-12-16.
- **CRSP/WRDS constituent-level data**: preferred future upgrade; requires a licensed subscription.

## Build Method

1. Download the Federal Reserve nominal yield curve CSV, Yahoo `^TYX` (30-year yield) and the Federal Reserve H.15 package (20-year constant-maturity yield); store under `sources/raw/`.
2. For each step between consecutive Fed curve dates from `1969-12-31` until VUSTX adjusted fund returns begin:
   a. Select the long-rate input with the hierarchy below, taking for each step the highest-priority series quoted on both days, so a change of series never books the level gap between two series as a price move (before December 2026 the switches on 1977-02-15 and 1985-11-25 produced one-day moves of -4.9% and -5.9%):
      - `SVENY25` or `SVENY30` from the Fed curve (available Nov 1985 to VUSTX start; continuously compounded zero yields).
      - Yahoo `^TYX` 30-year observed par yield (available 1977-02-15 to Nov 1985).
      - H.15 20-year constant-maturity par yield (1969-12-31 to 1977-02-14).
      - `SVENY10`, then the Svensson-fitted 10-year yield, only where no longer yield exists.
      Par yields (`^TYX`, H.15) are semi-annual bond-equivalent and are converted to continuous compounding, `2 ln(1 + y/2)`; using them as continuous yields overstated coupon income by 20–36 basis points a year at 1979–1985 yield levels.
   b. On the earlier date, issue a 25-year semi-annual Treasury whose coupon prices it at par at the selected flat yield (continuously compounded).
   c. Roll every cash flow forward by the calendar days to the next curve date and reprice it on that curve (`src/treasury_model.py`); a weekend or holiday accrues its full calendar time.
   d. `Total Return` = change in dirty price, so coupon income is counted once; `Price Return` = change in clean price (dirty price less the coupon accrued over the elapsed days).
   e. Compound cumulative `Close` and `Adj Close` levels starting at 100.
3. Splice VUSTX adjusted-close returns from the first available VUSTX return date through the day before TLT daily returns are usable.
4. Splice TLT adjusted-close returns from the first available TLT return date onward.
5. Normalize the full series: `Close` starts at 100 and compounds source price returns; `Adj Close` starts at 100 and compounds source total returns.
6. Mark each row with a source-specific quality flag.

The Fed model segment produces cumulative levels, not one-day relative values, before splicing. A regression test prevents regression to the earlier bug where the synthetic segment remained flat around 100.

## Required Future Upgrade

A true 1970+ constituent-level dataset should be built from CRSP/WRDS daily Treasury issue-level data:

1. Pull daily nominal U.S. Treasury issue records from 1970 onward (date, identifier, clean price, accrued interest, coupon, maturity, market value, issue type).
2. Exclude TIPS, Treasury bills, STRIPS, and non-standard issues.
3. Select bonds with at least 20 years remaining maturity on each date.
4. Compute each bond's daily holding-period total return from dirty-price change plus coupon cash flows on coupon dates.
5. Market-value weight eligible bonds to produce a daily 20+ year Treasury total-return index.
6. Validate post-2002 daily and cumulative behavior against TLT adjusted returns.

## Update Method

The ordinary update starts from the committed processed CSV, fetches a 14-calendar-day Yahoo overlap, preserves unchanged historical rows, and compounds only revised or new observations. It rewrites CSV, Parquet, interim CSV, and build metadata together. A full historical reconstruction remains available with `--full-rebuild`; it requires the documented historical sources. The live input is Yahoo TLT, with `Close` from price returns and `Adj Close` from adjusted-close returns. Fed/`^TYX`/VUSTX history is preserved from the committed baseline.

## Tests

`tests/validation/test_long_term_us_treasury_contract.py` covers:

- Yahoo-compatible schema and required column order.
- First observation date of `1969-12-31`.
- Unique sorted dates.
- Positive `Close` and `Adj Close` levels throughout.
- `Price Return` arithmetic from `Close`.
- `Total Return` arithmetic from `Adj Close`.
- Fed model segment is present, starts on `1969-12-31`, ends before `1986-05-20`, and has cumulative `Adj Close` growth above 150.
- `tests/automation/test_treasury_model.py` checks the shared par-bond model on unchanged curves.
- Exact daily `Total Return` match against raw Yahoo VUSTX adjusted-close returns for the VUSTX segment (>3,000 rows checked).
- Exact daily `Total Return` match against raw Yahoo TLT adjusted-close returns for the TLT segment (>5,000 rows checked).

## Caveats

- The pre-1986 segment is model-derived, not observed fund or constituent-level index history.
- For 1970–1977, the 10-year rate (SVENY10 or Svensson-fitted) is used as a proxy for the 25-year yield. In the flat/inverted yield curve environment of this period the two were within ~50 bps, but this overstates slightly the long-rate level when the curve was inverted (short rates > long rates). This produces a mild positive bias in total returns vs a true 25-year yield during periods of falling rates.
- For 1977–1985, `^TYX` (30-year yield index from CBOE) is used. This is observed market data, not a model extrapolation.
- VUSTX is only a proxy for TLT-like long Treasury exposure. Its benchmark and duration profile differ from TLT's.
- TLT includes ETF expense, tracking, premium/discount, and trading effects.
- A true 1970+ constituent-level dataset requires CRSP/WRDS daily Treasury issue-level data selecting bonds with 20+ years remaining maturity.
