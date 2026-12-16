# CPI - U.S. CPI-U Inflation Index

Dataset identifier: `cpi_inflation`

Backtest/utility alias: `CPI`

Status: complete model-derived daily deflator from monthly CPI

## Asset Definition

`CPI` represents U.S. CPI-U, all urban consumers, U.S. city average, all items, not seasonally adjusted (`CUUR0000SA0`). Each month's index is placed on the last day of that month, so a month-end value is that month's CPI, the usual convention for deflating month-end prices.

- `Close`: CPI-U index level, 1982-84=100.
- `Adj Close`: equal to `Close`.
- `Price Return` and `Total Return`: daily inflation rate implied by the CPI level.

This is not observed daily inflation data. BLS publishes this CPI series monthly; daily rows are a derived deflator for daily backtesting analysis.

## Output Files

| File | Path |
|---|---|
| CSV | `data/processed/cpi_inflation.csv` |
| Parquet | `data/processed/cpi_inflation.parquet` |
| Manifest | `sources/manifests/cpi_inflation.yml` |
| Citation notes | `sources/citations/cpi_inflation.md` |
| Build script | `src/build_cpi_inflation.py` |
| Update script | `src/update_cpi_inflation.py` |
| Test file | `tests/validation/test_cpi_inflation_contract.py` |

Coverage starts on `1969-12-31`, December 1969's CPI. The README dataset table and build metadata record the current coverage and latest monthly observation.

## Production Source

- BLS public API, series `CUUR0000SA0`: monthly CPI-U not seasonally adjusted, index 1982-84=100. Unlike the seasonally adjusted series, it is not revised after publication.
- During a transient BLS API outage, FRED `CPIAUCNS` may deliver the same BLS monthly observations. Build metadata records the actual delivery route and response hash.
- FRED delivery first tries its CSV download, then its public data table after a transient CSV failure. The table's source, series ID, frequency, seasonal adjustment, and units must match the dataset definition. FRED requests use a short retry budget with bounded connection/read timeouts.
- FRED requests identify this application. The CSV request uses the standard complete-series export and filters the recent monthly window locally.

## Validation Source

- FRED `CPIAUCNS` republishes the same not seasonally adjusted BLS CPI-U series and serves as the external validation reference and outage fallback.

## Build Method

1. Fetch BLS `CUUR0000SA0` in 10-year chunks and store the raw JSON under `sources/raw/`.
2. Place each monthly observation on the last day of its month.
3. Emit exact month-end CPI rows with `observed_bls_monthly_cpi_u_level`.
4. Fill days between adjacent monthly observations by constant log interpolation and flag them `model_daily_log_interpolated_monthly_cpi_u`.
5. Carry the latest published CPI level forward after the most recent observation and flag those rows `carried_forward_latest_monthly_cpi_u_level`.
6. Set `Close == Adj Close`; compute daily return columns from the level.

These steps describe the explicit full historical builder, which still needs
BLS access. The FRED delivery fallback belongs to the incremental updater.

## Update Method

The ordinary update starts from the committed processed CSV and requests recent BLS `CUUR0000SA0` monthly observations, using BLS directly or its approved FRED delivery fallback. A new release replaces the previously carried-forward days with documented log-interpolated levels from the preceding monthly anchor, then appends through the requested calendar day. Earlier history is preserved. The full historical builder remains available with `--full-rebuild`.

After BLS connection/time-out errors, exhausted retries, or transient HTTP errors, the updater can fetch FRED `CPIAUCNS`. It requires the latest committed monthly anchor, at least three matching committed monthly observations, identical observed-month coverage in the overlap, consecutive new monthly observations, and a latest observation no more than 90 days before the target. Every overlapping monthly observation must agree with the committed BLS data within 1e-9. Existing unpublished months, such as October 2025, retain the established daily interpolation. Any overlap disagreement blocks the fallback instead of revising history through a secondary delivery route. A BLS data-contract error also blocks publication.

The publication gate independently checks the saved response against its recorded SHA-256, provider, series ID, requested date, coverage, retrieval time, and committed overlap, then recomputes daily tail levels and flags. The response must have been retrieved within one day of the gate check. A repeat update that changes no daily rows still refreshes this delivery evidence. If no approved live delivery route validates, CSV, Parquet, and build metadata remain unchanged and the workflow does not publish. The [operations guide](operations/daily-refresh.md) describes the route-specific evidence files and recovery procedure.

## Tests

Validation checks schema, calendar-daily coverage, unique sorted dates, positive levels, `Close == Adj Close`, return arithmetic, observed month-end matches to BLS values, and interpolation/carry-forward quality flags. Historical raw-BLS checks run when their cache is available; the publication gate always verifies the accepted current BLS/FRED response. Automation fixtures cover provider failures, both FRED formats, existing unpublished months, overlap disagreement, stale or malformed data, unchanged repeat runs, and source-evidence tampering.

## Caveats

- Before December 2026 the dataset used the seasonally adjusted series (`CUUR0000SA0`) placed on the first day of each month. Sampling it at a month end therefore returned the next month's CPI, a one-month look-ahead for month-end deflation, and the February revision of five years of seasonal factors would have broken the recent-window update rule. The not seasonally adjusted series is unrevised and keeps the published monthly levels exactly; it carries the seasonal pattern.

- Daily CPI rows are a model-derived plotting deflator, not observed daily CPI.
- Constant log interpolation uses both monthly endpoints, so it is appropriate for historical real-return display, not for real-time point-in-time inflation nowcasting.
- After the latest monthly release, the level is carried forward until the next build.
