# GLSTOCK - Global All-World Stocks

Dataset identifier: `global_stocks`

Backtest alias: `GLSTOCK`

Status: complete model-derived public-source proxy

## Asset Definition

`GLSTOCK` is a long-horizon global all-world equity total-return proxy. The target exposure is similar to VT, MSCI ACWI, or FTSE All-World: broad global equities in USD with dividends reinvested.

- `Close`: normalized total-return proxy level.
- `Adj Close`: equal to `Close`.
- `Price Return` and `Total Return`: equal daily total-return proxy.

There is no separate observed price index for the full 1970-present chain, so this dataset is a total-return/NAV-style series.

## Output Files

| File | Path |
|---|---|
| CSV | `data/processed/global_stocks.csv` |
| Parquet | `data/processed/global_stocks.parquet` |
| Manifest | `sources/manifests/global_stocks.yml` |
| Citation notes | `sources/citations/global_stocks.md` |
| Build script | `src/build_global_stocks.py` |
| Update script | `src/update_global_stocks.py` |
| Test file | `tests/validation/test_global_stocks_contract.py` |

Coverage starts on `1969-12-31`, USLCAP's base observation; the first return is 1970-01-02.

## Update Method

The ordinary update starts from the committed processed CSV, fetches a 14-calendar-day Yahoo overlap, preserves unchanged historical rows, and compounds only revised or new observations. It rewrites CSV, Parquet, interim CSV, and build metadata together. A full historical reconstruction remains available with `--full-rebuild`; it requires the documented historical sources. The live input is Yahoo VT adjusted-close return; the earlier Fama/French and model segments are preserved.

## Source Chain

| Segment | Dates | Source | Quality flag |
|---|---|---|---|
| Early annual-anchored model | 1969-12-31 to 1989-12-29 | USLCAP daily path, monthly blend with a GDP-weighted ex-U.S. path, years anchored to MSCI World gross annual returns | `model_msci_world_annual_anchored_us_daily_exus_monthly_path` |
| Gap fill | 1990-01-02 to 1990-06-29 | Same monthly U.S. plus ex-U.S. blend, no annual anchor | `model_us_daily_exus_monthly_path_gap_until_ff_developed_daily` |
| Developed-market daily | 1990-07-02 to 2008-06-26 | Kenneth French Developed 3 Factors Daily, `Mkt-RF + RF` | `observed_fama_french_developed_market_total_return` |
| Observed all-world ETF | 2008-06-27 onward | Yahoo `VT` adjusted-close returns | `observed_vt_etf_adjusted_total_return` |

## Build Method

1. Load the existing `USLCAP` dataset as the early daily path.
2. Build an ex-U.S. monthly USD return for every month before the French developed-market daily series. For 15 developed markets (Germany, Japan, the United Kingdom, Canada, France, Australia, Italy, the Netherlands, Switzerland, Sweden, Spain, Denmark, Norway, Finland and Belgium), take the change in the OECD monthly share price index (`DF_FINMARK`, measure `SHARE`, CC BY 4.0), convert it at month-end BIS daily exchange rates, and add one twelfth of the country's JST dividend-price ratio for the year (the ex-U.S. mean where JST has none, which is Canada before 1990). Weight countries by prior-year JST real GDP among those with prices and exchange rates at both month ends; Belgium, Denmark, Spain and Norway enter when OECD coverage begins (1983-1986), and Australia and Finland when BIS rates begin (1971).
3. Blend each month: `W_m = w_US * (U_m - 1) + (1 - w_US) * X_m`, where `U_m` compounds USLCAP daily returns for the month, `X_m` is the ex-U.S. return, and `w_US` is the U.S. share of the same real-GDP total (0.41-0.45 over 1970-1990). A constant log overlay within the month keeps USLCAP's daily shape and makes the month compound to `W_m`.
4. For each calendar year 1970-1989, add a further constant daily log overlay so the year compounds exactly to published MSCI World gross annual total return. The first half of 1990 keeps the monthly blend without an annual anchor.
5. Fetch Kenneth French `Developed_3_Factors_Daily_CSV.zip`; compute daily developed-market total return as `(Mkt-RF + RF) / 100`.
6. Fetch Yahoo `VT`; from the first day after VT inception, use VT adjusted-close daily returns.
7. Compound all segments continuously from a normalized level of 100.

## Tests

Validation covers schema, 1970 coverage, unique sorted dates, positive levels, return arithmetic, segment sizing, exact annual matches for the early MSCI-anchored model, a monthly correlation with USLCAP below 0.95 for the early segment, exact daily matches to raw French developed-market returns, and exact daily matches to raw VT adjusted-close returns.

## Caveats

- 1970-1989 is not observed daily global equity history. Months follow a GDP-weighted U.S. plus ex-U.S. blend, days within a month follow USLCAP, and years are constrained to MSCI World annual returns. Before December 2026 the path was USLCAP alone, which gave the segment a 0.991 monthly correlation with U.S. stocks; the blended path gives 0.803, close to the 0.844 of the observed 1990-2008 segment.
- The ex-U.S. path is a GDP-weighted price index plus annual dividend yields, not a cap-weighted total-return index. Over 1975-1990 it correlates 0.85 monthly with the EAFE-weighted French international index (8.9% annual tracking error; that index is used only as a local check, not as an input). GDP weights put the U.S. at 41-45%, below its share of world market capitalisation in the 1970s and above it in the late 1980s, and some OECD indices are monthly averages, which smooths the path. The annual MSCI anchor fixes each year's level regardless.
- The first half of 1990 has no annual anchor; it follows the monthly blend until the French developed-market daily file starts on 1990-07-02.
- 1990-2008 is developed markets only; emerging markets enter only in the VT segment.
- The 2008 boundary changes from a gross/factor/index-style return source to a net ETF return source.
- A future upgrade should use licensed daily MSCI ACWI, FTSE All-World, or a constituent-level global equity database.
