# Validation

## Unattended publication gate

The daily GitHub Actions job must finish `src/update_all_datasets.py` (including
`tests/validation` and `tests/automation`) and then pass
`scripts/check_daily_diff.py` before it may stage a commit. The diff gate reads
all 14 committed CSV baselines from Git, checks sorted unique dates, positive
levels and return arithmetic, compares every CSV with its Parquet counterpart,
verifies metadata hashes and row counts, rejects deleted dates and changes
older than 21 calendar days (93 days for CPI monthly release revisions), and
checks the latest output and source freshness. It also compares the recent
output returns or CPI levels against the freshly fetched Yahoo or BLS/FRED source
responses. A weekend or holiday may add zero market rows, but the source and
output may be no more than five calendar days behind the requested end date;
CPI's daily output must reach the target date, with a monthly observation no
older than 90 days. The three FX datasets are checked against the saved ECB
reference-rate file instead of Yahoo: their last row must be the latest ECB
date on or before the target, and recent rates and dates must equal that file.
Any failure prevents the push.

For CPI, `src/cpi_sources.py` verifies the recorded delivery route instead of
assuming a BLS JSON file is always present. It accepts the BLS API, FRED's
standard CPIAUCNS CSV export, or FRED's public CPIAUCNS data table. The build
metadata must identify the expected provider, series, URL, raw path, target,
coverage, retrieval timestamp, and SHA-256. The saved response must match its
hash and have been retrieved within one day of the gate check, with at most
five minutes of future clock tolerance. The table route also verifies BLS
attribution, monthly frequency, seasonal adjustment, and index units.

A FRED response must include the latest committed monthly anchor and at least
three matching monthly observations, reproduce the complete observed-month
coverage of the committed overlap, and agree with every overlapping value
within `1e-9`. Previously unpublished months remain model-interpolated, while
missing committed observations, extra historical observations, or gaps between
new observations fail validation. The gate then recomputes the examined daily
CPI levels and flags from the accepted monthly data. A repeat update refreshes
the delivery evidence even when no daily values change. A stale cache or a
failed live request cannot satisfy this requirement.

The fallback is exercised by `tests/automation/test_cpi_source_fallback.py`,
including both FRED formats, existing unpublished months, mismatched or stale
data, source failures, tampered hashes/provenance, and publication checks.
See the [operations guide](operations/daily-refresh.md) for interpreting source
errors that are followed by successful recovery.

Gold's current-source checks compare both returns with Yahoo GLD. LBMA is
historical-only and is not requested by the unattended publication gate.

Historical raw-source tests may skip on hosted runners because the public
repository deliberately excludes those files. The publication gate therefore
requires the committed historical rows to remain unchanged outside the bounded
revision window and performs mandatory, unskipped checks on the current tail.
An unexpected skip in `tests/automation` or a missing current source response
must block publication. Changing historical sources or modeled history requires
the relevant raw-source validation and independent-source review. An ordinary
full GOLDPM build preserves its published pre-GLD model and reconstructs only
the observed GLD segment; it does not require a new LBMA retrieval.

## Acceptance Criteria

For fixed historical inputs, validate the cached source's required splice dates, minimum row count, date order, duplicates, and large gaps before reuse. Where a Yahoo chart is cached, also validate its symbol and positive finite levels. On an optional refresh failure, retain the last valid cache byte-for-byte. If no valid cache and no usable live source exist, fail the update. A dataset's current tail must still be fetched from its live source and checked against raw returns; historical cache availability alone never makes an update current. These rules apply to USLCAP, STT, ITT, LTT, CMDTY, and GLSTOCK; GLBOND/GLSTBOND have their established static cache path.

A processed dataset is backtest-ready only when:

- It follows the Yahoo-compatible schema.
- It starts at the first available trading observation at or immediately after `1970-01-01`, unless an exception is documented.
- It has no duplicate dates.
- It has no non-positive `Close` or `Adj Close` values where those fields are populated.
- Its return columns recompute from level columns within the documented tolerance.
- It has been compared against at least one independent source over an overlapping period.
- Any source splice, reconstruction, or missing OHLCV field is documented.

## Required Test Categories

### Schema Tests

- Required Yahoo-style columns exist and are ordered first.
- `Date` parses as datetime.
- Numeric columns parse as numeric or blank.
- Project-specific columns do not replace Yahoo-style column names.

### Coverage Tests

- First date is at or immediately after `1970-01-01` for trading-day datasets.
- Last date is not unexpectedly stale relative to the source retrieval date.
- Dates are unique and sorted ascending.

### Arithmetic Tests

- `Price Return` equals `Close / previous Close - 1` within tolerance.
- `Total Return` equals `Adj Close / previous Adj Close - 1` within tolerance when `Adj Close` is a true total-return level.
- For `USLCAP`, `Adj Close` must be populated from the first trading observation after the `1970-01-01` anchor, and `Total Return` may be blank only on the first row.
- Return calculations skip the first valid row and do not use calendar-day forward filling.

### Independent-Source Tests

- Compare overlapping `Close` values against an independent source such as FRED `SP500` for recent S&P 500 price-index levels.
- Use documented tolerances for source timing, rounding, and holiday differences.
- Log all mismatches above tolerance.
- The initial FRED fixture uses a `0.01` index-point tolerance because Yahoo stores more decimal places than the rounded values displayed by FRED.
- For the pre-`^SP500TR` USLCAP period, daily `Total Return` must match the raw Kenneth French / CRSP `Hi 30` daily return source exactly within rounding tolerance.
- For 1970-1987, annual compounded USLCAP adjusted returns should remain within a documented sanity-check band versus an external S&P 500 total-return annual reference. This is not an exact-match test because the source is a CRSP large-cap proxy, not official S&P 500 total return.
- For GOLDPM, preserve pre-GLD modeling and verify constant proportionality to GLD close and adjusted close on exactly its trading dates from 2004-11-18. The first ETF levels equal the prior modeled levels with zero splice returns. Check arithmetic, positivity, CSV/Parquet agreement, and GLD-only daily source validation. Modern Close is an ETF-linked index, not USD/oz. See [methodology](methodology_goldpm.md).
- For short-term U.S. Treasuries, the model-derived public dataset must start on the first trading observation after 1970, include a Federal Reserve yield-curve model segment at 2-year maturity with coupon carry, and match raw Yahoo VFISX/SHY adjusted-close daily returns within tolerance by observed fund segment. The Fed model segment must show substantial cumulative `Adj Close` growth (reflecting the high short-rate environment of the 1970s–80s). A future CRSP/constituent-level upgrade must additionally validate issue-level return calculations and compare post-2002 cumulative behavior against SHY.
- For intermediate-term U.S. Treasuries, the model-derived public dataset must start on the first trading observation after 1970, include a Federal Reserve yield-curve model segment at 8.5-year maturity with coupon carry, and match raw Yahoo VFITX/IEF adjusted-close daily returns within tolerance by observed fund segment. The Fed model segment must show cumulative `Adj Close` growth well above its starting level by the time VFITX begins. A future CRSP/constituent-level upgrade must additionally validate issue-level return calculations and compare post-2002 cumulative behavior against IEF.
- For long-term U.S. Treasuries, the model-derived public dataset must start on the first trading observation after 1970, include a Federal Reserve yield-curve model segment with coupon carry, and match raw Yahoo VUSTX/TLT adjusted-close daily returns within tolerance by observed fund segment. A future CRSP/constituent-level upgrade must additionally validate issue-level return calculations and compare post-2002 cumulative behavior against TLT.
- For the 3x U.S. large-cap (UPRO-like) `USLCAP3X` derived dataset, the series must start on the first trading observation after 1970 with `Close == Adj Close` (a single 3x daily-reset total-return NAV) and `Price Return == Total Return`. The synthetic segment must be exactly reproducible by recomputing the daily-reset model `lev_ret = 3*u - 2*((IRX/100 + spread)*days/360) - 0.0091*days/365` from the raw `USLCAP` total returns and raw `^IRX`, compounded continuously; the observed segment daily returns must exactly match raw `UPRO` adjusted-close returns. There must be exactly one synthetic→observed transition at UPRO inception. Independent validation recomputes the model over the UPRO live overlap and requires daily-return correlation > 0.99 and cumulative growth within 10% of actual UPRO; the calibrated borrowing spread targets a ~1.0 cumulative ratio. Validation cannot prove pre-2009 daily path accuracy — the leveraged series is model-derived and path-dependent, not observed UPRO history, and must never be treated as a simple 3x multiple of long-horizon S&P 500 returns.
- For the 3x long-term Treasury (TMF-like) `LTT3X` derived dataset, the series must start on the first trading observation after 1970 with `Close == Adj Close` (a single 3x daily-reset total-return NAV) and `Price Return == Total Return`. The synthetic segment must be exactly reproducible by recomputing the daily-reset model `lev_ret = 3*u - 2*((IRX/100 + spread)*days/360) - 0.0106*days/365` from the raw `LTT` total returns and raw `^IRX`, compounded continuously; the observed segment daily returns must exactly match raw `TMF` adjusted-close returns. There must be exactly one synthetic→observed transition at TMF inception (2009-04-16). Independent validation recomputes the model over the TMF live overlap and requires daily-return correlation > 0.99 and cumulative growth within 10% of actual TMF; the calibrated spread targets a ~1.0 cumulative ratio. Validation cannot prove pre-2009 daily path accuracy, and the most important caveat is the duration/exposure mismatch before 2002 (the `LTT` underlying is a Fed 25-year par model and VUSTX, not the ICE 20+ Year index TMF tracks). The leveraged series is model-derived and path-dependent, not observed TMF history, and must never be treated as a simple 3x multiple of long-horizon long-Treasury returns.
- For the 3x intermediate-term Treasury (TYD-like) `ITT3X` derived dataset, the series must start on the first trading observation after 1970 with `Close == Adj Close` (a single 3x daily-reset total-return NAV) and `Price Return == Total Return`. The synthetic segment must be exactly reproducible by recomputing the daily-reset model `lev_ret = 3*u - 2*((IRX/100 + spread)*days/360) - 0.0109*days/365` from the raw `ITT` total returns and raw `^IRX`, compounded continuously; the observed segment daily returns must exactly match raw `TYD` adjusted-close returns. There must be exactly one synthetic→observed transition at TYD inception (2009-04-16). The genuine 3x 7-10yr ETF is Direxion TYD (ProShares UST is a 2x fund). Independent validation recomputes the model over the TYD live overlap: because TYD is thinly traded with stale/illiquid Yahoo closes in 2014-2018, the calibration target is **cumulative** growth within 10% of TYD (robust to mean-reverting noise), the strict daily-correlation check (> 0.95) is applied to the clean recent era (2019+), and the full-overlap correlation need only exceed 0.85. The leveraged series is model-derived and path-dependent, not observed TYD history, and must never be treated as a simple 3x multiple of long-horizon intermediate-Treasury returns.
- For the 2x datasets `USLCAP2X`, `GLSTOCK2X`, `GLBOND2X`, `STT2X`, `ITT2X` and `LTT2X`, the series must start on the first trading observation after 1970, follow its base dataset's calendar, keep `Close == Adj Close` and `Price Return == Total Return`, and reproduce `lev_ret = 2*u - 1*((IRX/100 + spread)*days/360) - fee*days/365` from the base `Total Return` and raw `^IRX` on every synthetic row. Datasets with a live fund (SSO, WLDU, UST, UBT) have exactly one synthetic→observed transition, and observed returns must match raw adjusted-close returns. SSO, UST and UBT calibrations must match cumulative fund growth within 2% with daily correlation above 0.95; WLDU's overlap is too short to calibrate and uses the SSO spread. GLBOND2X and STT2X have no fund and must use the UST fee and spread on every row. See `tests/validation/test_leveraged_2x_contract.py`.
- For GOLD2X, verify the preserved synthetic model through UGL inception (2008-12-03), using pre-GLD GOLDPM spot returns, frozen original spot inputs through inception, and raw historical ^IRX financing. The calendar is LBMA before 2004-11-18 and GLD/NYSE afterward. Close equals Adj Close and Price Return equals Total Return. Subsequent observed UGL returns must match raw adjusted-close returns and maintain constant level proportionality; there must be no synthetic fills after inception. Missing UGL dates on the base calendar must be explicitly flat. Historical live-spot calibration is an optional raw-cache check, separate from the current Yahoo UGL publication gate. Modern GLD returns must not replace the fee-free historical model input. See [methodology](methodology_gold2x.md).
- For broad commodities, the dataset starts with the GSCI's 1969-12-31 base (100, zero 1970-01-02 return) and imports paired daily GSCI ER and TR through 1991-01-02. The pinned workbook's hash, size, schema, complete weekday grid, positive levels and 44 published reference gates must pass. Every selected Close and Adj Close must equal its normalized ER or TR source level; returns must use consecutive selected level dates. Preserve the existing calendar and flat rows. Label provider back-calculation before May 1, 1991 and possible weekday holiday fills. Daily ER/TR rounding may produce tiny negative TR-minus-ER spreads. Both splices compound ER and TR separately. Migration must preserve all later BCOM/DBC ratios and return fields from the versioned baseline within 1e-10 rounding tolerance. Three source flags and their counts must match metadata; CSV and Parquet must agree and their hashes must match. These checks corroborate the index history and processed transformation; they do not authenticate the original vendor extraction, create DBC-equivalent historical weights or grant redistribution rights.
- For CMDTY updates, ordinary DBC updates must preserve the early GSCI rows and provenance while refreshing counts and output hashes. A raw-source full rebuild requires valid BCOM/IRX caches covering both historical overlaps; failed forced refreshes preserve valid caches. The --migrate-gsci path uses the captured versioned processed baseline and no Yahoo requests. Migration-specific baseline comparisons apply to that path; raw-source builds use their corresponding source checks. Invalid inputs, concurrent baseline changes and staged-output failures must leave production untouched; final replacement failures roll back completed replacements, with recovery copies retained and reported if rollback fails.
- For CPI inflation, observed month-end `Close` values must match published BLS `CUUR0000SA0` observations, delivered directly or through the accepted FRED CPIAUCNS routes. Calendar-daily rows must be unique, sorted, and gapless from 1970-01-01; interpolated rows, including unpublished month starts, must remain model-derived, and latest-month carry-forward rows must be separately flagged. Historical raw-BLS comparisons and the mandatory current-source publication checks serve different roles. Validation must not describe the interpolated rows as observed daily inflation data.
- For global stocks (`GLSTOCK`), the early 1970-1989 model segment must compound to the documented MSCI World gross annual total return in each calendar year while remaining flagged as model-derived. The Fama/French developed-market segment must match raw `Mkt-RF + RF` daily returns exactly within tolerance, and the VT segment must match raw Yahoo VT adjusted-close daily returns exactly within tolerance. Tests must preserve the caveat that this is a public-source proxy, not licensed observed daily ACWI/FTSE All-World history.
- For unhedged global bonds (`GLBOND`), the JST-anchored early segment must compound to the recomputed GDP-weighted unhedged USD global government-bond basket return in each full calendar year (the per-year overlay invariant). The observed segment must match the raw adjusted-close blend of 45% BND and 55% BWX exactly within tolerance. Regression tests guard the build: the early segment must have many distinct daily returns per year (not the previous single constant value); its annualized volatility must fall in a realistic 3%-20% band; two unambiguous USD shocks must move the basket in the correct direction (Plaza Accord 1985-09-23 up; Carter dollar-rescue 1978-11-02 down), which also guards BIS FX orientation; the basket weights must be economically sane (US largest, four largest economies > 50%), guarding the comparable-real-GDP weighting against JST's inconsistent-unit nominal `gdp`; and the daily rate leg must cover the US (from 1970), Japan (from 1986) and UK (from 1979). Validation must preserve the caveat that the 1970-2007 segment is model-derived: the annual level is anchored to JST, the path uses daily FX throughout, and the rate leg is daily only for US/UK/Japan (≈62% of the basket from 1979) and monthly elsewhere.
- For unhedged global short-term bonds (`GLSTBOND`), both level columns must recompute from their own return: `Close`/`Price Return` is gross-of-fee and `Adj Close`/`Total Return` is net-of-fee. The net-of-fee drag over the model era must match the modeled representative rate (~0.26%/yr) and `Adj Close <= Close` everywhere. The observed segment (from 2009-01-30) must reproduce the GDP-weighted, annually-rebalanced net blend `w_us*SHY + (1-w_us)*mean(ISHG, BWZ)` exactly within tolerance, where `w_us` is the US share of developed-market real GDP. Unlike GLBOND there is no JST annual overlay (the series is built directly), so regression tests instead require: the early segment is genuinely daily (>100 distinct returns/year); its annualized unhedged volatility falls in a 3%-12% band (below the 10yr GLBOND); the Plaza/Carter USD shocks move it in the correct direction; basket weights are economically sane (US largest, G4 > 50%); and the daily 2yr rate leg covers US (1970), Japan (1974-09) and UK (1979). Validation must preserve the caveat that the 1970-2009 segment is model-derived, the 2yr yield is interpolated from the 3-month and 10-year rates where no true 2yr exists, and the observed blend is a GDP-weighted SHY+ISHG/BWZ proxy, not an official global short government-bond index.

### Anomaly Tests

- Detect duplicate dates.
- Detect missing values in required fields.
- Detect non-positive levels.
- Detect unusually large single-day moves for manual review.
- Detect discontinuities at source boundaries.
- For incremental updates, confirm the stitched dataset is still unique, sorted, and return-consistent after overlapping rows are replaced.

## Test Data Policy

Small fixtures may be committed under `tests/fixtures/` if licensing permits. Larger or restricted source files should remain outside version control and be represented by manifests under `sources/manifests/`.

## Full-Suite Refresh Validation

Use `python src/update_all_datasets.py` for a one-command refresh of every processed dataset. The script delegates to the per-dataset update scripts, then runs `python -m pytest -q tests/validation` by default after all updates succeed. If `--no-tests` is used, run the validation command manually before treating the refreshed outputs as current.
