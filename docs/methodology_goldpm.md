# GOLDPM — Gold (GLD price and total return, modeled history to 1970)

Dataset identifier: `gold`; compatibility alias: `GOLDPM`.

On 2026-09-30 the entire observed price segment switched to GLD from its earliest
available daily quote, **2004-11-18**, replacing live LBMA PM dependence. The alias
is retained for consumers; modern prices are no longer London PM fixings.

## Columns and sources

| Segment | Calendar | Close / Price Return | Adj Close / Total Return |
|---|---|---|---|
| 1969-12-31 | Base observation | 35.20 USD/oz, last 1969 London PM fixing (secondary transcription; see below) | Equal to Close; no return |
| 1970-01-02–2004-11-17 | Historical LBMA/London | Published LBMA PM USD/oz and spot returns | Published spot model less 0.40% annual GLD expense accrual, actual/365 |
| 2004-11-18 onward | GLD/NYSE trading dates | Constant multiple of Yahoo GLD market close and its daily returns | Constant multiple of Yahoo GLD adjusted close and its daily returns |

Observed levels are **indices, not USD-per-ounce quotes**. GLD's prices already
include fund expenses; no additional GLD fee is deducted. OHLC fields other than
Close, and Volume, remain blank because outputs are stitched indices.

## 1969-12-31 base observation

The LBMA feed behind the model refuses downloads (HTTP 403 on 2026-09-30 and
2026-12-16), so the base close comes from secondary sources and carries its own
flag, `secondary_lbma_pm_transcription_base_close`:

- **Base close 35.20 USD/oz.** It is the last 1969 London PM fixing in
  goldpriceoz.com's transcription of LBMA history, where it is listed for
  30-Dec-69 (the PM fixing on 29-Dec-69 was also 35.20). A second listing,
  sdbullion.com, shows 35.20 for 31-Dec-69 in search results but refused direct
  download (HTTP 403), so it is not relied on.
- **Transcription quality.** For 1970 the goldpriceoz PM prices equal this
  dataset's LBMA closes on 221 of 253 days; most differences are one cent. The
  site also omits some year-end fixings that LBMA has, including 1970-12-31, so
  its lack of a 31-Dec-69 row does not show that there was no fixing that day.
- **Independent cross-check.** The Bundesbank's Frankfurt fixing
  (`BBEX3.D.XAU.DEM.EA.AC.C01`, DM per kg) converted at BIS daily DEM/USD moved
  −0.281% from 1969-12-31 to 1970-01-02, implying a London base of 35.18. Over
  1970–71 Frankfurt and London daily returns correlate 0.77, with a median
  absolute difference of 0.12%, so it confirms the level but cannot replace it.

The 1970-01-02 price return is 35.08 / 35.20 − 1 = −0.341%, and the total return
deducts two days of GLD expense. Close prices are unchanged; every later Adj Close
carries the extra two days of drag (factor 0.99997808). Added by
`scripts/add_1969_base_rows_gold_cmdty.py` in December 2026.

## Stitch at GLD's first available quote

The downloaded full chart starts on 2004-11-18. Missing that quote is an error;
the splice must not move to a later date. With `C0` and `A0` the final modeled
levels on 2004-11-17, and `P0` and `Q0` the first GLD close and adjusted close:

```
Close[t]     = C0 * GLD_close[t] / P0
Adj Close[t] = A0 * GLD_adjusted_close[t] / Q0
```

Both first GLD levels equal the preceding modeled levels. Splice-date returns
are zero: no cross-instrument return from a London quote into the initial ETF
quote can be observed. From GLD's second quote onward, returns follow GLD exactly.
The previous adjusted-return series used this same first-quote anchor.

Pre-GLD rows remain unchanged. All observed dates follow GLD; UK holidays need
no LBMA fallback. `Close` retains historical spot units only before GLD; the
modern column has the documented ETF-index definition.

## Builds and daily updates

`python src/build_gold.py --end-date YYYY-MM-DD --root .` preserves the published
pre-GLD model from `data/processed/gold.csv`, retrieves full GLD history, and
rebuilds the entire observed segment. The committed dataset supplies the model
in a fresh checkout. LBMA is not requested.

`--refresh-historical-sources` explicitly requests LBMA to reconstruct the model;
that optional operation still requires historical source access. The failed
2026-09-30 endpoint is not bypassed or silently substituted.

`python src/update_gold.py --end-date YYYY-MM-DD` checks a recent Yahoo overlap
and compounds GLD price and adjusted returns. The publication gate checks both
returns against current GLD quotes. Neither ordinary updating nor the gate uses
LBMA. CSV, Parquet, and build metadata are kept together; source hashes, coverage,
the pre-GLD model hash, and the first-quote splice are recorded in metadata.

Outputs: `data/processed/gold.csv`, `gold.parquet`. Definitions:
`sources/manifests/gold.yml`; citations: `sources/citations/gold.md`.

Quality flags:

- `model_gld_tracking_lbma_pm_spot_minus_gld_expense`: historical model.
- `observed_gld_etf_price_and_adjusted_total_return`: both indices from GLD.

## GOLD2X dependency

GLD returns include its expenses and must not replace the fee-free underlying
of the historical leveraged model. GOLD2X retains pre-GLD spot returns plus
`sources/derived/gold_2x_historical_spot_returns.csv` for 2004-11-18–2008-12-03.
These 1,018 frozen observations come from the previously published GOLDPM data,
including its GLD-stepped UK holidays. They are not independent daily fixings.
Existing synthetic leveraged history and observed UGL history are preserved.

## Validation and limitations

Checks cover the exact inception date, continuous splice, both GLD scales,
trading dates, arithmetic, positive levels, CSV/Parquet agreement, unchanged
historical modeling, update repeatability, and unavailable-source protection.
Historical raw LBMA comparisons apply only to the model segment.

Pre-2004 is modeled GLD exposure. GLD's US-close timing and premium/discount can
differ from spot fixings. A constant multiple of GLD does not recover USD/oz,
because gold represented per share declines with expenses. Yahoo access and
redistribution terms remain an unresolved data-rights constraint; a client
library licence does not grant rights to the data.
