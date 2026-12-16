# Project Log

## 2026-12-16 — 1969-12-31 base rows for CMDTY, GOLDPM and GOLD2X

- CMDTY: Goldman Sachs' monthly GSCI workbook sets spot, ER and TR to 100 at
  1969-12-31, the level of the daily series on 1970-01-02. The base row is 100
  and the 1970-01-02 return is zero; no level changed.
- GOLDPM: the LBMA feed still returns HTTP 403. The base close is 35.20 USD/oz,
  the last 1969 London PM fixing in goldpriceoz.com's transcription (flagged
  `secondary_lbma_pm_transcription_base_close`). The Bundesbank Frankfurt
  fixing implies 35.18. The 1970-01-02 return is −0.343% after GLD fee; Close
  prices are unchanged and Adj Close scales by 0.99997808.
- GOLD2X: the 2x model step on that return with the 1970-01-02 ^IRX rate
  (−0.736%); later returns unchanged.
- Applied with `scripts/add_1969_base_rows_gold_cmdty.py`. Every dataset now
  starts on 1969-12-31.

## 2026-12-16 — Documentation drift

- ECB euro reference rates are set at the concertation around 14:10 CET (ECB
  reference-rate page, read 2026-12-16), not 14:15. Corrected in the FX
  methodology, README, registry, manifests, the `fx_rates.py` pair notes and the
  ECB rows' Source Notes (values unchanged).
- UPRO: ProShares listed a 0.88% gross and net expense ratio on 2026-12-15.
  USLCAP3X keeps the 0.91% of its calibration; the docs now say so instead of
  presenting 0.91% as the current fee.
- The H.15 30-year series carries 1,250 daily values in 2002-2006 even though
  Treasury issued no 30-year bonds from 2002-02-18 to 2006-02-09; the registry
  and LTT methodology no longer describe that period as a data gap.

## 2026-12-16 — GLBOND national yield legs and Canada

- Countries without an OECD yield fell back to the basket-average bond move.
  GLBOND now adds month-end Swinkels yields for Sweden (1919+) and Norway
  (1921+, CC BY 4.0), IMF government bond yields for Italy (1980+) and Spain
  (1978+), and Japan's daily MoF 9-year yield from 1974-09 (10-year from
  1986-07) before each country's previous coverage.
- JST R6 has no Canadian bond returns, so Canada had no weight. Its annual
  local return now comes from the 10-year par-bond model on OECD yields, giving
  it its real-GDP weight (about 4-5%). The anchor moves from 7.92% to 8.44% in
  1970 and by up to about 0.6 points in other years.
- Applied with `scripts/rechain_global_bonds.py --baseline-ref` (baseline
  agreement 1.7e-10); GLBOND2X follows.

## 2026-12-16 — Calibrated GLSTBOND 2-year interpolation

- GLSTBOND estimated a 2-year yield for countries without one as a straight
  line in maturity between OECD 3-month and 10-year rates (weight 0.179 on the
  10-year rate). Fitting the weight on observed monthly 2-year yields of the
  U.S., U.K. and Japan against the same OECD inputs (1970-2008) gives 0.50,
  0.64 and 0.07, pooled 0.518; 0.52 cuts the pooled error of the 2-year estimate
  from 82 to 57 bp. The model path was rebuilt against its published baseline
  (agreement 1e-10) and only the difference applied
  (`scripts/rechain_global_short_bonds.py`); decade returns rise by
  0.07-0.11 points a year.

## 2026-12-16 — CMDTY collateral over calendar days

- CMDTY's BCOM segment (1991-01-03 to 2006-02-06) accrued ^IRX collateral as
  IRX/100/365 per observation, so weekends and holidays earned nothing. It now
  accrues over calendar days. Each published row's rate was recovered from its
  total and excess returns (two- or three-decimal ^IRX quotes, recovery error
  under 4e-6) and 821 multi-day steps were re-accrued by
  `scripts/fix_cmdty_collateral_days.py`. The segment's total return rises from
  6.35% to 7.64% a year; excess return and GSCI and DBC returns are unchanged.

## 2026-12-16 — Observed 1970 AUD month ends

- AUDUSD's 1970 rows were BIS daily sterling divided by the 1971 peg ratio.
  BIS publishes end-of-period AUD rates for every 1970 month (equal to its daily
  rate on the last business day in 1971), so each 1970 month end is now that
  observed rate and the days in between follow sterling with a constant daily
  adjustment (`fx_rates.anchor_to_month_ends`). Month ends range from USD 1.110
  to 1.121; the first daily quote, 1971-01-04, is 0.21% below 1970-12-31.
- The full builder reproduced every later published row exactly; only the
  1970 rows and the 1971-01-04 return changed. New flag:
  `model_sterling_peg_path_anchored_to_bis_month_end_aud_usd`.

## 2026-12-16 — CPI deflator: unrevised series, month-end placement

- The daily CPI used seasonally adjusted CPI-U (`CUSR0000SA0`) placed on the
  first day of each month, so a month-end value was the next month's CPI (a
  one-month look-ahead when deflating month-end prices), and the February
  revision of five years of seasonal factors would have failed the updater's
  recent-revision rule. It now uses not seasonally adjusted CPI-U
  (`CUUR0000SA0`, FRED fallback `CPIAUCNS`), which is not revised, places each
  month on its last day, and begins with December 1969 on 1969-12-31.
- Rebuilt from BLS: 20,803 calendar days to 2026-12-14; November 2026 (336.04)
  sits on 2026-11-30 and is carried forward. October 2025, unpublished, is
  interpolated between September and November month ends.

## 2026-12-16 — 1969-12-31 base observations

- Market datasets began on 1970-01-02 without a return, so January 1970 missed
  the move from the last 1969 close. USLCAP, STT, ITT, LTT, the three FX pairs,
  GLSTOCK, GLBOND, GLSTBOND and the nine leveraged model datasets built on them
  now begin with a 1969-12-31 base observation and publish the 1970-01-02
  return; the builders start there too. Normalized indexes restart at 100 on
  1969-12-31, so their levels move by a constant factor; published returns are
  unchanged except January 1970 for ITT (whose McCulloch-Kwon month is now
  complete), 1970 for GLSTOCK and GLBOND (annual anchors now include the first
  day) and the leveraged series built on those.
- CMDTY (the GSCI workbook starts on 1970-01-02), GOLDPM and GOLD2X (LBMA history
  is no longer freely downloadable) keep their 1970-01-02 start; calendar-daily
  CPI is unchanged here.
- Builders convert Yahoo timestamps without `datetime.fromtimestamp`, which
  rejects pre-1970 times on Windows. `scripts/add_1969_base_rows.py` performed
  the migration from cached inputs plus the ^GSPC 1969-12-31 close and the
  French/CRSP 1970-01-02 Hi 30 return. The current French file differs from the
  published 1970-1988 USLCAP returns on 28 days in 1984-1986 by 0.0001
  (an older CRSP vintage); those returns were left as published.

## 2026-12-16 — LTT long-rate inputs

- LTT's 25-year model used the Fed 10-year yield for 1970-01-02 to
  1977-02-14. It now uses the Federal Reserve H.15 20-year constant-maturity
  yield (daily from 1962, downloaded from the Fed's H.15 package).
- Observed par yields (H.15 and ^TYX) are converted from bond-equivalent to
  continuous compounding before pricing; treating them as continuous had
  overstated income by 20-36 basis points a year in 1979-1985.
- Each step now uses the highest-priority yield series quoted on both days, so
  series changes no longer book level gaps as price moves (previously -4.9% on
  1977-02-15 and -5.9% on 1985-11-25).
- LTT compounds at 7.23% a year over 1971-1985 (CRSP-based 20-year returns:
  7.55%); 1973 is -8.97% and 1985 +33.46%. LTT2X and LTT3X follow.

## 2026-12-16 — ITT before published 8-10 year Fed yields

- The Fed curve publishes no yield beyond 7 years before 1971-08-16, so ITT's
  8.5-year model extrapolated the fitted curve for 405 rows. The extrapolation
  is unbiased against McCulloch-Kwon month-end curves (+7.8 bp, sd 9.8 bp at 8
  years over 1961-1971) but noisy month to month. Each month from 1970-01 to
  1971-07 now compounds to an 8.5-year par bond on McCulloch-Kwon curves, with
  the Fed curve's daily shape; 1971-08-02 to 1971-08-13 stays extrapolated.
  Both are flagged. ITT moves from 16.40% to 17.15% in 1970 and 9.07% to 9.25%
  in 1971; ITT2X, ITT3X and GLBOND follow via `scripts/rechain_treasury_models.py`.

## 2026-12-16 — Ex-U.S. path in GLSTOCK 1970-1990

- GLSTOCK's 1970-1989 segment used USLCAP's daily path scaled to MSCI World
  annual returns, so its months moved with U.S. stocks (0.991 monthly
  correlation), and the 1990 gap was plain USLCAP. Each month now compounds to
  a real-GDP-weighted blend of USLCAP and a 15-country ex-U.S. USD return built
  from OECD monthly share prices (CC BY 4.0), month-end BIS exchange rates and
  JST dividend yields; days keep USLCAP's shape and years keep the MSCI anchor.
  The 1970-1989 correlation with U.S. stocks is now 0.803 (observed 1990-2008:
  0.844); 1990 changes from -9.50% to -11.03%.
- The ex-U.S. path correlates 0.85 with French's EAFE-weighted international
  index over 1975-1990 (a local check only; French data is not an input).
  `scripts/rechain_global_stocks.py` rebuilt the segment and GLSTOCK2X without
  refetching Fama/French or VT data. New flags:
  `model_msci_world_annual_anchored_us_daily_exus_monthly_path` and
  `model_us_daily_exus_monthly_path_gap_until_ff_developed_daily`.

## 2026-12-16 — Official yen rate in the GLBOND anchor

- JST R6 keeps Japan on black-market exchange rates through 1970 (380 yen per
  USD in 1970 against the 360 parity), which inflated Japan's 1971 USD bond
  return to +28.9%. `build_global_bonds.jst_basket` now uses the official
  parity for Japan in 1949-1970. The GLBOND anchor falls from 20.57% to 19.65%
  in 1971 and rises from 7.77% to 7.92% in 1970; GLBOND2X follows.
- `scripts/rechain_global_bonds.py` rebuilt the path from cached static inputs
  with and without the override and applied only the difference; the baseline
  rebuild reproduced the published model returns within 1e-10.

## 2026-12-16 — Treasury model accrual correction

- The STT, ITT and LTT model segments advanced each trading-day row by one
  calendar day, added one day of coupon carry and moved only the final cash
  flow. STT counted most income twice (11.81% a year over 1970–1991, now
  9.32%); LTT missed weekends and holidays (6.16% a year over 1970–1986, now
  8.40%); ITT moved 0.16 points a year. The three builders now share
  `src/treasury_model.py`, which rolls every cash flow by calendar days and
  takes total return from the dirty price; `tests/automation/test_treasury_model.py`
  checks unchanged-curve invariants.
- `scripts/rechain_treasury_models.py` regenerated STT, ITT, LTT, their five
  leveraged variants, GLSTBOND and GLBOND without refetching observed fund
  data; all observed fund returns are unchanged. Corrected STT matches
  Stocker's observed 1–3-year Treasury returns over 1970–1982 (8.48% against
  8.46% a year). See the [correction note](docs/operations/2026-12-16-treasury-model-correction.md).

## 2026-11-14 — Daily spot exchange rates (AUDUSD, EURUSD, GBPUSD)

- Added three spot-rate datasets in USD per unit of foreign currency, built by
  `src/fx_rates.py`: BIS `WS_XRU` daily rates for 1970-01-02 to 1998-12-31 and
  ECB euro reference rates from 1999-01-04 (`EURUSD` as published; `AUDUSD` and
  `GBPUSD` as crosses). First build covers 1970-01-02 to 2026-11-13 with 14,444
  (AUD), 14,452 (EUR) and 14,456 (GBP) rows. `Adj Close` equals `Close`; no
  interest carry is modeled and the series are outside the cash companions.
- Two segments are not plain observations. `EURUSD` before 1999 is the BIS
  German series, the Deutsche Mark at 1.95583 per euro. BIS has no daily AUD
  before 1971-01-04, so the 251 `AUDUSD` rows for 1970 are the observed daily
  sterling rate divided by the median AUD/GBP ratio of January-June 1971
  (2.1514), when the AUD was pegged to sterling.
- ECB replaced BIS from 1999 because BIS releases weekly (last observation
  2026-11-10 on 2026-11-14) and would breach the five-day publication limit.
  The BIS AUD series equalled the ECB cross at six decimals on all 7,133
  common days since 1999; the builder enforces agreement on the 1999 overlap.
- Daily updates read only the ECB history file; the publication gate rechecks
  the saved file. The suite of datasets is now 23. FRED H.10 and RBA history
  were unreachable and are not yet used as independent validation.

## 2026-10-31 — 2x daily-reset datasets

- Added six 2x datasets built by `src/leveraged_2x.py`, matched to current funds
  checked on 2026-10-31: `USLCAP2X` (ProShares SSO, net 0.84%), `GLSTOCK2X`
  (Leverage Shares WLDU, 2x VT, 0.75%), `ITT2X` (ProShares UST, net 0.95%) and
  `LTT2X` (ProShares UBT, net 0.95%). Synthetic history uses
  `2*u - (IRX/100 + spread)*days/360 - fee*days/365`; observed fund returns
  follow inception. Calibrated spreads: SSO 0.80%, UST -0.33%, UBT -0.35%.
  The Treasury spreads are negative mainly because the base datasets are net of
  IEF/TLT fees that 2x leverage doubles. WLDU (from 2026-03-10) is too new to
  calibrate and uses SSO's spread.
- No 2x global bond or 2x 1-3 year Treasury fund exists. `GLBOND2X` and `STT2X`
  are modeled on every row with UST's fee and spread and refresh daily from
  their base dataset and `^IRX`; the publication gate recomputes those rows.
- SSO, WLDU, UST and UBT joined the USD cash companions (19 assets, 18 source
  funds). New fund models extend the frozen payout parameters without refitting
  existing ones, so the 13 existing companions kept identical values (only
  their model version label changed). WLDU borrows SSO's payout model until it
  has complete years; the fundless series use UST's payout model as a proxy.

## 2026-10-24 — CPI outage recovery and current refresh flow

- [PR #6](https://github.com/mwilczynska/financial_datasets/pull/6) added the
  BLS to FRED CPIAUCSL CSV/data-table delivery fallback, source-evidence checks,
  preserved unpublished monthly gaps, and refreshed provenance for repeat CPI
  runs. Both workflows now use checkout/setup-python v7 on Node.js 24 while
  retaining Python 3.11 for the dataset pipeline.
- The [recovery run](https://github.com/mwilczynska/financial_datasets/actions/runs/40121836703)
  used fresh FRED data while BLS still returned HTTP 503. All 14 datasets advanced
  from October 22 to October 23 with one new row each and zero historical revisions.
  Validation passed with 174 tests and 36 expected historical-source skips;
  the gate, README synchronization, and publication passed. Data commit: `8247847`.
- The [operations guide](docs/operations/daily-refresh.md),
  [source policy](docs/update_source_policy.md), and
  [validation guide](docs/validation.md) describe the current flow. Dated entries
  below record their original source choices and are not current source lists.

## 2026-09-26 — Synchronize published README dates

- Added a deterministic README date updater that reads the first and last `Date`
  in each of the 14 processed CSVs and checks every published table row and
  output link. The daily workflow runs it after the publication gate and stages
  `README.md` with validated dataset changes. Hosted validation fails if the
  committed README dates are stale.
- Updated the displayed market-data end dates to 2026-09-25 and the CPI end date
  to 2026-09-26, matching the first hosted incremental publication.

## 2026-09-26 — Incremental daily publication

- Changed all 14 ordinary `update_*.py` paths to extend the committed processed
  CSV with a bounded recent source overlap. The full `build_*.py` programs remain
  explicit historical rebuilds. This lets a clean GitHub runner update data
  without excluded historical raw files or Yahoo's unavailable `^BCOM` endpoint.
- Current observations come from Yahoo's chart API
  (`https://query1.finance.yahoo.com/v8/finance/chart/`), LBMA Gold PM
  (`https://prices.lbma.org.uk/json/gold_pm.json`), and BLS CPI-U
  (`https://api.bls.gov/publicAPI/v2/timeseries/data/`), retrieved on
  2026-09-26 for the local catch-up check. The approved source definitions,
  redistribution caveats, and transformations remain in `docs/source_registry.md`,
  `docs/update_source_policy.md`, and the per-dataset methodology files.
- The recent Yahoo adjusted-close returns continue each observed ETF segment;
  GLBOND and GLSTBOND retain their documented blends and fee treatment. GOLDPM
  uses LBMA spot `Close` and GLD adjusted returns. CPI interpolates newly
  bracketed monthly observations and carries forward the latest release.
- A clean processed baseline ending around 2026-07-22 was extended through
  2026-09-25 for market datasets and 2026-09-26 for CPI. The resulting recent
  dates, quality flags, and returns were compared with the independently run
  local historical builders; all dates and flags matched. Most recent return
  differences were zero at stored precision; the two global bond blends differed
  by at most about 1e-7 in daily return after separate Yahoo retrievals. The local
  validation suite had 116 passes and 36 historical-raw skips; the new diff
  gate checks the unchanged history and mandatory recent source responses.
- Added a 09:17 America/New_York GitHub Actions refresh with pinned direct
  dependencies. It commits only validated processed outputs and build metadata.
  Failures create or update an issue assigned to the repository owner; no
  automated source or methodology repair is attempted.
