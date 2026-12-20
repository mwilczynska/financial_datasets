# Financial Datasets

[![Validation](https://github.com/mwilczynska/financial_datasets/actions/workflows/validation.yml/badge.svg)](https://github.com/mwilczynska/financial_datasets/actions/workflows/validation.yml)

Long-horizon daily asset-class datasets for Python portfolio backtesting.

This repository publishes generated CSV and Parquet outputs for a set of
long-history asset-class proxies. The public data lives under data/processed/
Every dataset begins with a base observation on 1969-12-31, the last trading
day of 1969, so its first return is 1970-01-02. CMDTY's base is the GSCI's
December 1969 index base, and GOLDPM's is the last 1969 London PM fixing from a
secondary transcription, cross-checked against the Frankfurt fixing. CPI is calendar-daily and begins on 1969-12-31 with
December 1969's index; each month's not seasonally adjusted CPI-U sits on the
last day of that month.
The table below reports the first observation in each published processed CSV.

Maintainer: mwilczynska
Public repository: https://github.com/mwilczynska/financial_datasets

![Long-horizon growth of selected asset-class total-return proxies](docs/assets/asset-class-growth.png)

The 1920 × 1080 chart compares six unlevered total-return proxies over their
common published history, 1969-12-31–2026-12-14. Levels are rebased to 100 and
shown on a logarithmic scale; modeled and source-spliced periods remain subject
to each dataset's methodology. The commodity curve includes the daily GSCI
replacement described below.

## Quick start

Load a published Parquet file and calculate daily total returns from its
Yahoo-compatible adjusted-close column:

```python
import pandas as pd

prices = pd.read_parquet(
    "data/processed/us_large_cap_sp500.parquet",
    columns=["Date", "Adj Close"],
).set_index("Date")
daily_total_return = prices["Adj Close"].pct_change()
```

USD cash distributions are published separately under
[`data/processed/distributions/`](data/processed/distributions/) for all 19
investable assets and the exact funds used by the daily updater. The layer
includes native fund payouts, synthetic USD-unit entitlements and payment
timing, with observed/inferred/modeled evidence kept explicit. CSV and Parquet
use lossless decimal strings. Read the
[distribution contract and methodology](docs/methodology_distributions.md)
and run `python examples/usd_distributions.py --fund SHY --shares 100 --start
2025-01-01 --end 2025-12-31` for a consumer example.
## What this project does

The pipeline extends short live histories into long-horizon daily research
series. Where observed history is unavailable, it uses a documented source
chain, reconstruction, or model. Every row carries provenance-oriented fields
such as Source and Quality Flag where the dataset contract supports them.

These files are research datasets, not claims of official index history. Read
the methodology before interpreting a model-derived or source-spliced segment.
In particular, reconstructed total return must not be treated as raw observed
total-return index data.

## Published datasets

Each row below links directly to the public CSV and Parquet files and to the
dataset methodology. The CSV and Parquet versions contain the same processed
dataset in different formats.

| Alias | Dataset | Start date | End date | CSV | Parquet | Methodology |
|---|---|---|---|---|---|---|
| USLCAP | U.S. large-cap equity / S&P 500-like series | 1969-12-31 | 2026-12-18 | [CSV](data/processed/us_large_cap_sp500.csv) | [Parquet](data/processed/us_large_cap_sp500.parquet) | [USLCAP](docs/methodology_uslcap.md) |
| USLCAP3X | 3x daily-reset U.S. large-cap series | 1969-12-31 | 2026-12-18 | [CSV](data/processed/us_large_cap_3x_sp500.csv) | [Parquet](data/processed/us_large_cap_3x_sp500.parquet) | [USLCAP3X](docs/methodology_uslcap3x.md) |
| STT | Short-term U.S. Treasury, SHY-like | 1969-12-31 | 2026-12-18 | [CSV](data/processed/short_term_us_treasury.csv) | [Parquet](data/processed/short_term_us_treasury.parquet) | [STT](docs/methodology_stt.md) |
| ITT | Intermediate-term U.S. Treasury, IEF-like | 1969-12-31 | 2026-12-18 | [CSV](data/processed/intermediate_term_us_treasury.csv) | [Parquet](data/processed/intermediate_term_us_treasury.parquet) | [ITT](docs/methodology_itt.md) |
| ITT3X | 3x daily-reset intermediate-term Treasury, TYD-like | 1969-12-31 | 2026-12-18 | [CSV](data/processed/intermediate_term_us_treasury_3x.csv) | [Parquet](data/processed/intermediate_term_us_treasury_3x.parquet) | [ITT3X](docs/methodology_itt3x.md) |
| LTT | Long-term U.S. Treasury, TLT-like | 1969-12-31 | 2026-12-18 | [CSV](data/processed/long_term_us_treasury.csv) | [Parquet](data/processed/long_term_us_treasury.parquet) | [LTT](docs/methodology_ltt.md) |
| LTT3X | 3x daily-reset long-term Treasury, TMF-like | 1969-12-31 | 2026-12-18 | [CSV](data/processed/long_term_us_treasury_3x.csv) | [Parquet](data/processed/long_term_us_treasury_3x.parquet) | [LTT3X](docs/methodology_ltt3x.md) |
| GOLDPM | Gold — GLD price and total return with modeled history | 1969-12-31 | 2026-12-18 | [CSV](data/processed/gold.csv) | [Parquet](data/processed/gold.parquet) | [GOLDPM](docs/methodology_goldpm.md) |
| GOLD2X | 2x daily-reset gold, UGL-like | 1969-12-31 | 2026-12-18 | [CSV](data/processed/gold_2x.csv) | [Parquet](data/processed/gold_2x.parquet) | [GOLD2X](docs/methodology_gold2x.md) |
| CMDTY | Broad commodities, DBC-like | 1969-12-31 | 2026-12-18 | [CSV](data/processed/broad_commodities.csv) | [Parquet](data/processed/broad_commodities.parquet) | [CMDTY](docs/methodology_cmdty.md) |
| CPI | U.S. CPI-U daily model-derived deflator | 1969-12-31 | 2026-12-19 | [CSV](data/processed/cpi_inflation.csv) | [Parquet](data/processed/cpi_inflation.parquet) | [CPI](docs/methodology_cpi.md) |
| GLSTOCK | Global all-world stocks proxy | 1969-12-31 | 2026-12-18 | [CSV](data/processed/global_stocks.csv) | [Parquet](data/processed/global_stocks.parquet) | [GLSTOCK](docs/methodology_glstock.md) |
| GLBOND | Unhedged global bonds proxy | 1969-12-31 | 2026-12-18 | [CSV](data/processed/global_bonds.csv) | [Parquet](data/processed/global_bonds.parquet) | [GLBOND](docs/methodology_glbond.md) |
| GLSTBOND | Unhedged global short-term government bonds proxy | 1969-12-31 | 2026-12-18 | [CSV](data/processed/global_short_term_bonds.csv) | [Parquet](data/processed/global_short_term_bonds.parquet) | [GLSTBOND](docs/methodology_glstbond.md) |
| USLCAP2X | 2x daily-reset U.S. large-cap series, SSO-like | 1969-12-31 | 2026-12-18 | [CSV](data/processed/us_large_cap_2x_sp500.csv) | [Parquet](data/processed/us_large_cap_2x_sp500.parquet) | [USLCAP2X](docs/methodology_uslcap2x.md) |
| GLSTOCK2X | 2x daily-reset global all-world stocks, WLDU-like | 1969-12-31 | 2026-12-18 | [CSV](data/processed/global_stocks_2x.csv) | [Parquet](data/processed/global_stocks_2x.parquet) | [GLSTOCK2X](docs/methodology_glstock2x.md) |
| GLBOND2X | 2x daily-reset unhedged global bonds, modeled with UST-style fees (no 2x fund exists) | 1969-12-31 | 2026-12-18 | [CSV](data/processed/global_bonds_2x.csv) | [Parquet](data/processed/global_bonds_2x.parquet) | [GLBOND2X](docs/methodology_glbond2x.md) |
| STT2X | 2x daily-reset short-term Treasury, modeled with UST-style fees (no 2x fund exists) | 1969-12-31 | 2026-12-18 | [CSV](data/processed/short_term_us_treasury_2x.csv) | [Parquet](data/processed/short_term_us_treasury_2x.parquet) | [STT2X](docs/methodology_stt2x.md) |
| ITT2X | 2x daily-reset intermediate-term Treasury, UST-like | 1969-12-31 | 2026-12-18 | [CSV](data/processed/intermediate_term_us_treasury_2x.csv) | [Parquet](data/processed/intermediate_term_us_treasury_2x.parquet) | [ITT2X](docs/methodology_itt2x.md) |
| LTT2X | 2x daily-reset long-term Treasury, UBT-like | 1969-12-31 | 2026-12-18 | [CSV](data/processed/long_term_us_treasury_2x.csv) | [Parquet](data/processed/long_term_us_treasury_2x.parquet) | [LTT2X](docs/methodology_ltt2x.md) |
| AUDUSD | Australian dollar spot rate, USD per AUD | 1969-12-31 | 2026-12-18 | [CSV](data/processed/fx_aud_usd.csv) | [Parquet](data/processed/fx_aud_usd.parquet) | [AUDUSD](docs/methodology_fx.md) |
| EURUSD | Euro spot rate, USD per EUR | 1969-12-31 | 2026-12-18 | [CSV](data/processed/fx_eur_usd.csv) | [Parquet](data/processed/fx_eur_usd.parquet) | [EURUSD](docs/methodology_fx.md) |
| GBPUSD | Pound sterling spot rate, USD per GBP | 1969-12-31 | 2026-12-18 | [CSV](data/processed/fx_gbp_usd.csv) | [Parquet](data/processed/fx_gbp_usd.parquet) | [GBPUSD](docs/methodology_fx.md) |

The daily workflow regenerates these start and end dates from the processed
CSVs after validation and commits the README alongside changed datasets.
End dates are the latest observations currently included in the processed
files. They can be updated through the documented update scripts as soon as
the underlying sources publish newer observations, often immediately for daily
sources, but later for delayed, monthly, or static sources. End dates may
therefore differ across datasets and from the date on which an update is run.

Gold (`GOLDPM`) follows GLD from its first daily quote, **2004-11-18**, stitched
to the preserved earlier model. Modern `Close` is a scaled GLD price index,
not a USD-per-ounce spot quote; GLD expenses are already included. Daily gold
updates use Yahoo GLD only. [Gold methodology](docs/methodology_goldpm.md)
documents the join and the historical spot inputs preserved for `GOLD2X`.

Broad commodities (`CMDTY`) uses paired **daily GSCI excess-return and
total-return levels from 1970-01-02 through 1991-01-02**, replacing the sparse
anchor reconstruction and spot-shape overlay. The migration preserves all
observation dates and later BCOM/DBC return ratios. `Close` tracks excess return
before DBC; `Adj Close` tracks total return. The GSCI segment is provider
back-calculated history preceding the index's May 1991 launch, and source
holidays may carry prior levels. The [CMDTY methodology](docs/methodology_cmdty.md)
records source checks, benchmark changes, rights caveats, and the independent
Astra Max research and implementation reviews.

Exchange rates (`AUDUSD`, `EURUSD`, `GBPUSD`) are daily spot rates in USD per
one unit of foreign currency: BIS daily rates through 1998, then ECB reference
rates. They carry no interest income and follow the source calendars, not the
U.S. trading calendar. `EURUSD` before 1999 is the Deutsche Mark at the fixed
euro conversion rate. `AUDUSD` in 1970 uses observed BIS month-end rates, with
the days in between modeled from sterling because the Australian dollar was
pegged to it. ECB rates are set around 14:10 CET,
hours before the U.S. close. See the [FX methodology](docs/methodology_fx.md).

Leveraged 2x datasets follow current 2x funds: `USLCAP2X` (ProShares SSO),
`GLSTOCK2X` (Leverage Shares WLDU, 2x VT), `ITT2X` (ProShares UST) and `LTT2X`
(ProShares UBT). Each is a daily-reset model of its base dataset before the
fund existed, with financing at `^IRX` plus a calibrated spread and the fund's
current net expense ratio, then the fund's observed returns. No 2x global bond
or 2x short-term Treasury fund exists, so `GLBOND2X` and `STT2X` are modeled on
every row with UST's fee and spread. WLDU began trading in March 2026, so its
model uses SSO's spread. See the individual methodologies, for example
[ITT2X](docs/methodology_itt2x.md).

## Dataset methodology

The Methodology link in the table above points to the corresponding document
under [docs/](docs/). It explains how each dataset was built, including its
asset definition, start date, source chain, transformations, update path,
validation checks, and known caveats. Shared output and return conventions
are described in [docs/methodology.md](docs/methodology.md), and the complete
methodology index is [docs/dataset_methodologies.md](docs/dataset_methodologies.md).

## Output contract

The preferred leading columns are Date, Open, High, Low, Close, Adj Close,
and Volume, followed by project-specific fields such as Price Return, Total
Return, Source, Quality Flag, and Source Notes.

Close represents the price-return level or the best available close-level
proxy. Adj Close represents total return when that interpretation is
defensible. For model-derived datasets, the methodology file defines the
precise meaning. Open, High, Low, and Volume may be empty for reconstructed
index-level segments.

## How the files were created

1. Source acquisition: build scripts fetch approved public or primary-source
   inputs and save local downloads under sources/raw/ for reproducibility.
2. Normalization: source-specific parsers convert dates, levels, returns,
   calendars, and missing values to the project contract.
3. Source chaining: older modeled or proxy segments are joined to later
   observed fund, ETF, index, or API segments without resetting levels at
   boundaries. Quality Flag identifies the segment where available.
4. Output writing: each build writes processed CSV/Parquet outputs and
   build metadata under sources/manifests/. Interim artifacts are local-only and not published.
5. Validation: tests check schema, date coverage, level positivity, return
   arithmetic, duplicate dates, segment behavior, and independent-source
   agreement.

The public release includes the generated outputs and small validation
fixtures. Downloaded source caches under sources/raw/ are intentionally kept
out of the public file set unless their source terms explicitly permit
publication. Full builders fetch them when needed; ordinary updates use the
committed processed files as their baseline and fetch only recent observations.

## How to update the datasets

Install dependencies:

    python -m pip install -r requirements.txt

Refresh the complete dependency graph. The end date is inclusive:

    python src/update_all_datasets.py --end-date YYYY-MM-DD

This extends all 23 datasets from their committed processed CSVs. Market
datasets use a 14-calendar-day overlap to check revisions and append new days;
CSV/Parquet are rewritten together when observations change. CPI fetches a recent
monthly window and can revise recently carried-forward daily values when BLS
releases a new monthly observation. The normal path does not reconstruct
history or require pre-existing historical raw caches. It saves fresh recent
responses under `sources/raw/incremental/` for the publication gate. Use
`--full-rebuild` only for a deliberate historical reconstruction with its
required raw sources.

During a transient BLS API outage, CPI can use FRED's delivery of the same
not seasonally adjusted BLS series, first through its standard CSV export and then
its public data table after a transient CSV failure. The fallback must match the
committed monthly overlap and pass the same daily expansion and publication
checks. Its provider, retrieval time, and raw-response hash are recorded in build
metadata, including repeat runs with unchanged CPI rows. If no approved live delivery route
validates, the refresh stops without publishing.

Useful targeted commands:

    python src/update_all_datasets.py --only USLCAP GOLDPM GOLD2X
    python src/update_all_datasets.py --skip GLBOND GLSTBOND
    python src/update_all_datasets.py --refresh-static-sources

Use `--refresh-static-sources` only for a deliberate GLBOND/GLSTBOND full
rebuild. A market dataset may end before the requested date when the market is
closed or its source is delayed. CPI is calendar-daily and must reach the target
date; its latest monthly observation is carried forward until a new release.

The [daily GitHub Actions workflow](.github/workflows/daily-refresh.yml) runs
at 09:17 New York time, targeting the previous calendar day. It runs the update,
validation tests, and [publication diff gate](scripts/check_daily_diff.py)
before committing an explicit list of processed CSV/Parquet and build metadata
files to `main`. A failure leaves `main` untouched and opens or comments on a
failure issue assigned to the repository owner. For email, watch this repository
and set GitHub **Settings → Notifications → System → Actions** to **Email** and
**Only notify for failed workflows**. This is a GitHub account setting for
watched repositories; the issue is the durable alert.
Both workflows use `actions/checkout@v7` and `actions/setup-python@v7` on the
Node.js 24 action runtime, while the dataset pipeline runs on Python 3.11.
Use the workflow's manual **Run workflow** action with an optional `end_date`
on `main` to catch up using the current workflow definition. See the
[daily refresh operations guide](docs/operations/daily-refresh.md) for fallback
messages, provenance fields, failure diagnosis, and recovery checks.
A delayed or missed scheduled run is caught up by the next run,
but GitHub cannot send a failure email for a run that never started. Monitor
the workflow externally if missed-run alerts are required.

To rebuild one dataset deliberately, run its build script. Its update script
performs the ordinary incremental path:

    python src/build_gold.py --end-date YYYY-MM-DD --root .
    python src/update_gold.py --end-date YYYY-MM-DD --root .

After an update, inspect the changed files and run:

    python -m pytest -q tests/validation tests/automation

For a local publication check after fetching new observations:

    python scripts/check_daily_diff.py --end-date YYYY-MM-DD

To regenerate the 1920 × 1080 (1080p) README chart and the 1280 × 640
social-preview asset from the current processed CSVs:

    python -m pip install -r requirements-visuals.txt
    python src/create_readme_chart.py
    python src/create_social_preview.py

## Repository map

- [src](src/): build and update scripts.
- [data/processed](data/processed/): final public CSV and Parquet outputs.
- [docs/dataset_methodologies.md](docs/dataset_methodologies.md): methodology index.
- [docs/source_registry.md](docs/source_registry.md): source classification and provenance.
- [docs/validation.md](docs/validation.md): validation requirements and caveats.
- [sources/manifests](sources/manifests/): machine-readable source and build metadata.
- [sources/citations](sources/citations/): human-readable source notes.
- [tests/validation](tests/validation/): contract and regression tests.
- [tests/automation](tests/automation/): incremental update, outage recovery, and publication regression checks.
- [docs/operations/daily-refresh.md](docs/operations/daily-refresh.md): scheduled refresh and recovery procedure.

## Data rights

There is no blanket data license. MIT applies to original source code only.
Published outputs can incorporate third-party data, and model-derived files
can inherit restrictions from their inputs. Review [DATA_LICENSE.md](DATA_LICENSE.md),
the relevant manifest, and the relevant citation note before redistributing
or using any output commercially.

For CMDTY's daily GSCI source, vendor and derived-output redistribution rights
remain unverified. Public availability of the workbook and this repository's
code license do not establish those rights; see the
[source notes](sources/citations/broad_commodities.md).

## Privacy and security

The public project identity is the GitHub handle mwilczynska. Do not add
personal email addresses, real-name identities, local filesystem paths,
credentials, private project references, or private profile details. See
[SECURITY.md](SECURITY.md).
