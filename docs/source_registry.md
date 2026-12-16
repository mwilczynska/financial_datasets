# Source Registry

## Status Levels

- `approved`: usable for dataset production after licensing and retrieval details are recorded.
- `validation`: usable as an independent cross-check, but not necessarily as the production source.
- `candidate`: requires more review before use.
- `rejected`: reviewed and unsuitable for this project.

## Historical cache policy (2026-09-26)

Daily publication now uses each committed processed CSV as its historical baseline. Current approved sources are fetched over a bounded overlap; historical raw caches and historical endpoints are used only for deliberate full rebuilds. The publication gate checks the newly fetched responses and preserves all rows outside the permitted recent revision window. This matters while Yahoo `^BCOM` is unavailable: CMDTY can extend its observed DBC segment, but changing its historical source or benchmark remains a reviewed methodology decision. See [Dataset Update Source Policy](update_source_policy.md).

Full historical builders validate fixed inputs for source identity where available, required splice dates, minimum observations, sorted unique dates, finite positive levels where applicable, and gaps before reuse. USLCAP caches the Kenneth French/CRSP Hi 30 ZIP (1970-1988); STT and ITT cache the Fed curve and VFISX/VFITX; LTT caches the Fed curve, `^TYX`, and VUSTX; GLSTOCK caches the Fama/French developed-market ZIP and the 1969-1990 OECD share prices (with GLBOND's BIS FX and the JST workbook); CMDTY uses a pinned daily GSCI workbook and a preserved observation calendar, with validated BCOM/IRX charts required for raw-source full rebuilds. GLBOND and GLSTBOND use heavy JST/BIS/OECD/MoF/BoE historical inputs. Historical cache hashes and cache/fetch modes remain in full-build metadata. `--refresh-historical-sources` and `--refresh-static-sources` explicitly invoke historical builders. Source URLs, use, licensing, and validation caveats remain in the per-source entries below and the citation files.

The per-alias cache and live-fetch decisions are listed in [Dataset Update Source Policy](update_source_policy.md).

## U.S. Large-Cap Equities / S&P 500 Equivalent

### S&P Dow Jones Indices

- Status: `candidate`
- URL: https://www.spglobal.com/spdji/en/indices/equity/sp-500/
- Role: authoritative index owner and methodology source.
- Current finding: S&P DJI describes the S&P 500 as a leading large-cap U.S. equity gauge covering approximately 80% of available market capitalization.
- Caveat: licensing and redistribution terms must be reviewed before storing or publishing index history.

### FRED SP500

- Status: `validation`
- URL: https://fred.stlouisfed.org/series/SP500
- Role: recent official daily close-level validation source.
- Current finding: daily close index values sourced from S&P Dow Jones Indices.
- Caveats:
  - Price index only; it does not include dividends.
  - FRED currently exposes 10 years of daily history for S&P and Dow Jones series.
  - Copyright and reproduction restrictions apply.

### Yahoo Finance / yfinance

- Status: `candidate`; Yahoo Finance chart API is `active` for U.S. large-cap price-index and post-1988 total-return data.
- URL: https://pypi.org/project/yfinance/
- Chart endpoint: https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC
- Total-return chart endpoint: https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500TR
- Role: output compatibility reference and possible source for recent ETF/index-style series.
- Current finding: yfinance provides a Pythonic way to fetch Yahoo Finance-style market data.
- Caveats:
  - yfinance states it is not affiliated with, endorsed by, or vetted by Yahoo.
  - Yahoo terms of use must be reviewed before storing downloaded data.
  - Many ETF or fund tickers do not meet the `1970-01-01` coverage requirement.
  - For `^GSPC`, Yahoo `Adj Close` should not be treated as a dividend-reinvested total-return series.
  - Yahoo `^SP500TR` daily data starts in 1988, so it cannot by itself satisfy the 1970 total-return coverage requirement.

### Kenneth French Data Library / CRSP Size Portfolios

- Status: `active`
- URL: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/Portfolios_Formed_on_ME_daily_CSV.zip
- Role: daily U.S. large-cap/blend total-return source before Yahoo `^SP500TR` can supply daily returns.
- Current finding: the daily file is created from the CRSP database and contains value-weighted returns for size portfolios. `Hi 30` is used as the U.S. large-cap total-return proxy.
- Caveats:
  - This is a U.S. large-cap/blend proxy, not the official S&P 500 total-return index.
  - The source provides daily returns, not OHLCV price levels.
  - Use only as documented; do not describe pre-1988 `Adj Close` as official S&P 500 total return.

### Portfolio Visualizer Asset-Class Data Sources

- Status: `candidate_reference`
- URL: https://www.portfoliovisualizer.com/faq#marketData
- Role: reference for future asset-class source selection and terminology.
- Current finding: user identified this FAQ as a useful source list for asset-class returns.
- Caveats:
  - Treat as a methodology/source-reference page unless export rights and direct downloadable data access are confirmed.
  - Do not use Portfolio Visualizer as a raw dataset source without reviewing its terms and reproducibility.

### Bogleheads Simba's Backtesting Spreadsheet

- Status: `candidate_reference_unverified`
- URL: https://www.bogleheads.org/wiki/Simba%27s_backtesting_spreadsheet
- Role: possible reference list for future asset-class return data sources.
- Current finding: user identified this page as a potentially useful source reference.
- Caveats:
  - Direct fetch returned `403 Forbidden` during this session, so source details were not verified.
  - Likely annual-return oriented; do not use as a daily raw data source unless a linked daily source is separately verified.
  - Treat as a pointer to references, not as a canonical dataset.

### S&P 500 Annual Return Reference Table

- Status: `validation`
- URL: https://en.wikipedia.org/wiki/S%26P_500
- Role: independent annual sanity check for pre-1988 USLCAP adjusted returns.
- Current finding: includes annual S&P 500 total return including dividends.
- Caveats:
  - Secondary reference, not raw official data.
  - Annual frequency only; cannot validate individual daily rows.
  - Differences are expected because pre-1988 USLCAP is a CRSP large-cap/blend proxy.

### Robert Shiller Data

- Status: `rejected_for_daily_total_return_requirement`
- URL: https://www.econ.yale.edu/~shiller/data.htm
- Role: possible long-run monthly equity market data source for reconstruction and cross-checking.
- Current finding: direct access failed during initial research with `502 Bad Gateway`.
- Caveats:
  - Must be directly retrieved and documented before use.
  - Monthly data cannot be treated as raw daily data.
  - Not suitable for the current USLCAP adjusted-series requirement because the user explicitly required daily data and no estimates.

## Future Asset Classes

To be added after U.S. large-cap equities:

- U.S. nominal bonds.
- U.S. TIPS.
- Broad commodities.
- Cash or Treasury bills.
- Inflation/CPI series for real-return calculations. Initial CPI-U deflator is now implemented as
  `CPI`; future work may add alternative inflation measures.

## Short-Term U.S. Treasury / SHY-like 1-3 Year Government Bonds

### iShares SHY

- Status: `target_definition_and_validation`
- URL: https://www.ishares.com/us/products/239452/ishares-13-year-treasury-bond-etf
- Role: defines the target exposure and provides post-2002 public ETF return data.
- Current finding: iShares describes SHY as tracking an index of U.S. Treasury bonds with remaining maturities between 1 and 3 years. The benchmark is the ICE US Treasury 1-3 Year Bond Index.
- Caveat: inception is July 2002, so SHY cannot satisfy the 1970 coverage requirement by itself.

### Yahoo Finance / SHY and VFISX

- Status: `active_for_provisional_public_dataset`
- SHY endpoint: https://query1.finance.yahoo.com/v8/finance/chart/SHY
- VFISX endpoint: https://query1.finance.yahoo.com/v8/finance/chart/VFISX
- Role: public daily close and adjusted-close returns for the fund-backed dataset.
- Current finding: Yahoo chart data provides VFISX history from approximately 1991-10-29 and SHY history from 2002-07-30.
- Caveat: VFISX is a short-term Treasury fund proxy, not SHY's benchmark; Yahoo terms must be reviewed before redistribution.

### Federal Reserve Nominal Yield Curve (STT)

- Status: `active`
- URL: https://www.federalreserve.gov/data/nominal-yield-curve.htm
- CSV: https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv
- Role: primary public-source model input for the 1970-to-VFISX synthetic short Treasury segment.
- Current finding: the Federal Reserve provides daily estimated nominal yield curve parameters and smoothed yields from 1961 to the present.
- Caveats:
  - This is a Federal Reserve staff research product, not an official statistical release.
  - It provides fitted curves, not observed index total returns.
  - The pre-VFISX short Treasury segment is model-derived at 2-year maturity, with coupon carry computed by the project builder.

### CRSP US Treasury Database (STT)

- Status: `candidate_upgrade`
- URL: https://www.crsp.org/
- Role: preferred future source for a true constituent-level daily 1970+ SHY-like Treasury total-return index.
- Current finding: CRSP/WRDS Treasury issue-level data is the appropriate source class for daily prices/returns, coupon cash flows, maturities, and market values back before 1970.
- Caveat: likely requires licensed access through WRDS or another CRSP subscription.

## Intermediate-Term U.S. Treasury / IEF-like 7-10 Year Government Bonds

### iShares IEF

- Status: `target_definition_and_validation`
- URL: https://www.ishares.com/us/products/239456/ishares-710-year-treasury-bond-etf
- Role: defines the target exposure and provides post-2002 public ETF return data.
- Current finding: iShares describes IEF as tracking an index of U.S. Treasury bonds with remaining maturities between 7 and 10 years. The benchmark is the ICE US Treasury 7-10 Year Bond Index.
- Caveat: inception is July 2002, so IEF cannot satisfy the 1970 coverage requirement by itself.

### Yahoo Finance / IEF and VFITX

- Status: `active_for_provisional_public_dataset`
- IEF endpoint: https://query1.finance.yahoo.com/v8/finance/chart/IEF
- VFITX endpoint: https://query1.finance.yahoo.com/v8/finance/chart/VFITX
- Role: public daily close and adjusted-close returns for the fund-backed dataset.
- Current finding: Yahoo chart data provides VFITX history from approximately 1991-10-29 and IEF history from 2002-07-30.
- Caveat: VFITX is an intermediate-term Treasury fund proxy, not IEF's benchmark; Yahoo terms must be reviewed before redistribution.

### Federal Reserve Nominal Yield Curve (ITT)

- Status: `active`
- URL: https://www.federalreserve.gov/data/nominal-yield-curve.htm
- CSV: https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv
- Role: primary public-source model input for the 1970-to-VFITX synthetic intermediate Treasury segment.
- Current finding: the Federal Reserve provides daily estimated nominal yield curve parameters and smoothed yields from 1961 to the present.
- Caveats:
  - This is a Federal Reserve staff research product, not an official statistical release.
  - It provides fitted curves, not observed index total returns.
  - The pre-VFITX intermediate Treasury segment is model-derived at 8.5-year maturity, with coupon carry computed by the project builder.

### McCulloch-Kwon Month-End Zero Curves (ITT)

- Status: `active`
- URL: https://www.asc.ohio-state.edu/mcculloch.2/ts/mcckwon/mccull.htm (file `zeroyld1`)
- Role: month-end anchor for the 8.5-year model from 1970-01 to 1971-07, when the Fed curve publishes no yield beyond 7 years.
- Current finding (2026-12-16): month-end zero curves 1946-12 to 1991-02 (`zeroyld1` to 1985-08), continuously compounded, fitted on actual bond quotes. The Fed curve's extrapolated 8-year yield differs by +7.8 bp on average (sd 9.8 bp) over 1961-1971.
- Caveats: citation of McCulloch and Kwon (1993), Ohio State working paper 93-6, is required for reproduction; month-end only, so daily moves inside anchored months still come from the extrapolated Fed curve.

### CRSP US Treasury Database (ITT)

- Status: `candidate_upgrade`
- URL: https://www.crsp.org/
- Role: preferred future source for a true constituent-level daily 1970+ IEF-like Treasury total-return index.
- Current finding: CRSP/WRDS Treasury issue-level data is the appropriate source class for daily prices/returns, coupon cash flows, maturities, and market values back before 1970.
- Caveat: likely requires licensed access through WRDS or another CRSP subscription.

## Long-Term U.S. Treasury / TLT-like 20+ Year Government Bonds

### iShares TLT

- Status: `target_definition_and_validation`
- URL: https://www.ishares.com/us/products/239454/ishares-20-year-treasury-bond-etf
- Role: defines the target exposure and provides post-2002 public ETF return data.
- Current finding: iShares describes TLT as tracking an index of U.S. Treasury bonds with remaining maturities greater than twenty years. The benchmark is the ICE US Treasury 20+ Year Bond Index.
- Caveat: inception is July 2002, so TLT cannot satisfy the 1970 coverage requirement by itself.

### Yahoo Finance / TLT and VUSTX

- Status: `active_for_provisional_public_dataset`
- TLT endpoint: https://query1.finance.yahoo.com/v8/finance/chart/TLT
- VUSTX endpoint: https://query1.finance.yahoo.com/v8/finance/chart/VUSTX
- Role: public daily close and adjusted-close returns for the provisional fund-backed dataset.
- Current finding: Yahoo chart data provides VUSTX history from 1986-05-19 and TLT history from 2002-07-30.
- Caveat: VUSTX is a long-term Treasury fund proxy, not TLT's benchmark; Yahoo terms must be reviewed before redistribution.

### Yahoo Finance / ^TYX (30-Year Treasury Yield)

- Status: `active`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/%5ETYX
- Role: observed daily 30-year Treasury yield used as the primary yield input for the 1977-02-15 to 1985-11-24 sub-period of the Fed model segment.
- Current finding: Yahoo chart data provides daily ^TYX history from 1977-02-15 onward. Values are quoted in percent (e.g., 7.50 = 7.50%).
- Caveats:
  - Not a total-return index; it is a yield observation.
  - Daily yield is used to price a synthetic 25-year par bond; the bond pricing introduces a flat-yield curve assumption.
  - Yahoo terms must be reviewed before redistribution.

### Federal Reserve H.15 20-Year Treasury Constant Maturity

- Status: `active`
- URL: https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip (series `RIFLGFCY20_N.B`)
- Role: long-rate input of the LTT model for 1970-01-02 to 1977-02-14, replacing the Fed 10-year yield.
- Current finding (2026-12-16): the Federal Reserve's H.15 package downloads with a generic client (FRED's CSV route timed out); the series is daily from 1962-01-02. Only the extracted 20-year series is cached (`sources/raw/long_term_us_treasury_h15_20y_cmt.csv`).
- Caveats: a constant-maturity par yield on a bond-equivalent basis, converted to continuous compounding; early-1970s long Treasury quotes include low-coupon issues, so it is a yield estimate rather than a traded bond's return.

### FRED DGS30

- Status: `candidate_model_input`
- URL: https://fred.stlouisfed.org/series/DGS30
- Role: alternative to Yahoo ^TYX for the 1977–1985 sub-period; not used in the implemented model after the initial FRED CSV retrieval timed out. This endpoint was not reassessed during the later CPI delivery repair.
- Current finding: FRED documents DGS30 as a daily 30-year Treasury constant maturity yield sourced from Federal Reserve H.15.
- Caveats:
  - Treasury issued no 30-year bonds from 2002-02-18 to 2006-02-09; the H.15 30-year series nevertheless carries values for that period (1,250 daily observations in 2002-2006, H.15 package checked 2026-12-16).
  - A yield series is not a coupon-aware observed total-return index.
  - CSV retrieval timed out in this environment during initial implementation.

### Federal Reserve Nominal Yield Curve

- Status: `active`
- URL: https://www.federalreserve.gov/data/nominal-yield-curve.htm
- CSV: https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv
- Role: primary public-source model input for the 1970-to-VUSTX synthetic long Treasury segment; `SVENY10` used as a yield proxy for 1971–1977; `SVENY25`/`SVENY30` used for Nov 1985 to VUSTX start.
- Current finding: the Federal Reserve provides daily estimated nominal yield curve parameters and smoothed yields from 1961 to the present. `SVENY25` is `NaN` before November 1985, indicating the Svensson extrapolation is unreliable at that maturity for the early period.
- Caveats:
  - This is a Federal Reserve staff research product, not an official statistical release.
  - It provides fitted curves, not observed index total returns.
  - The Svensson BETA0 parameter is numerically ill-conditioned at very long maturities (25y+) in the early 1970s; direct Svensson extrapolation to 25 years is not used for this reason.

### CRSP US Treasury Database

- Status: `candidate_upgrade`
- URL: https://www.crsp.org/
- Role: preferred future source for a true constituent-level daily 1970+ TLT-like Treasury total-return index.
- Current finding: CRSP/WRDS Treasury issue-level data is the appropriate source class for daily prices/returns, coupon cash flows, maturities, and market values back before 1970.
- Caveat: likely requires licensed access through WRDS or another CRSP subscription.

## Gold (GLD-tracking) / GOLDPM

`GOLDPM` preserves the pre-GLD spot/expense model and follows both Yahoo GLD
price and adjusted close from its earliest quote, 2004-11-18. Modern Close is
an ETF index, not USD/oz. See [methodology](methodology_goldpm.md).

### LBMA Gold Price PM

- Status: `historical_only`; endpoint returned HTTP 403 on 2026-09-30.
- URL: https://prices.lbma.org.uk/json/gold_pm.json
- Role: original pre-GLD model. Published history is retained by ordinary builds.
- Neither daily updates nor publication validation requests LBMA.

### SPDR Gold Shares (GLD) — Yahoo chart API

- Status: `active_from_2004_11_18`
- URL: https://query1.finance.yahoo.com/v8/finance/chart/GLD
- Role: both observed indices; full coverage verified through 2026-09-29.
- Both columns anchor to prior modeled levels; splice-date returns are zero.
- Expenses are embedded. US-close timing and premium/discount differ from
  London spot. Yahoo access/redistribution rights remain unresolved.

### COMEX futures / Stooq — former replacement candidate

- Status: `not_selected`; GLD was selected on 2026-09-30 for the observed segment.
- Historical evaluation: Stooq returned a browser challenge; Yahoo `GC=F` supplied
  futures data rather than the requested spot fixing. Futures would require their
  own contract, roll, and observation-time methodology.

### LBMA Gold Price AM

- Status: `validation`
- URL: https://prices.lbma.org.uk/json/gold_am.json
- Role: same-administrator sanity reference.
- Caveat: useful for gross checks, but not independent from LBMA PM.

### goldpriceoz.com London gold fixing transcription (GOLDPM 1969-12-31 base)

- Status: `secondary_transcription`; used for one value.
- URL: https://www.goldpriceoz.com/historical-london-gold-fixing/1969.html (and `/1970.html` for checking), accessed 2026-12-16.
- Cached: `sources/raw/gold_goldpriceoz_london_fixing_1969.html` (SHA-256 `5909b48a5fd4957f9a89ca862f83d3f8facbdf43a80d4ddb77d32031e95e4a64`) and `_1970.html` (`9b645db28b01e26f881e87f7e2ae9a7bfe0703eb0c65fb351186ec417237ff4e`).
- Role: GOLDPM base close 35.20 USD/oz, the last 1969 London PM fixing listed (30-Dec-69).
- Checks: its 1970 PM prices equal GOLDPM's LBMA closes on 221 of 253 days, most others by one cent. It omits some year-end fixings LBMA has (1970-12-31).
- Caveats: secondary site; terms not reviewed. sdbullion.com lists 35.20 for 31-Dec-69 in search results but refused download (HTTP 403).

### Deutsche Bundesbank Frankfurt gold fixing (GOLDPM base cross-check)

- Status: `validation`.
- URL: https://api.statistiken.bundesbank.de/rest/data/BBEX3/D.XAU.DEM.EA.AC.C01?startPeriod=1968-06-01&endPeriod=1975-12-31&format=csv&lang=en, accessed 2026-12-16.
- Cached: `sources/raw/gold_bundesbank_frankfurt_fixing_1968_1975.csv` (SHA-256 `24cd99c27226ae339c1b2838d45b0b7bff8b92d64f85c164405e9fac88f0ff4e`); daily from 1968-06-18, DM per kg of fine gold.
- Role: converted at BIS DEM/USD, implies 35.18 for the 1969-12-31 London base (−0.281% to 1970-01-02).
- Caveats: Frankfurt fixing (not London); 1970–71 daily return correlation with London 0.77, median absolute difference 0.12%. The Bundesbank no longer serves the London USD fixings. Reuse with source attribution.

### FRED Gold PM

- Status: `candidate_validation_source`
- URL: https://fred.stlouisfed.org/series/GOLDPMGBD228NLBM
- Role: candidate validation source for London PM gold prices.
- Initial retrieval finding: FRED API metadata required an API key, and the graph CSV endpoint timed out. The working CPI download route does not establish current availability or usage rights for this gold series.
- Caveat: likely mirrors the same London PM benchmark, so it is not methodologically independent from LBMA.

### Nasdaq Data Link LBMA/GOLD

- Status: `blocked`
- URL: https://data.nasdaq.com/api/v3/datasets/LBMA/GOLD.csv
- Role: candidate mirror of LBMA gold data.
- Current finding: endpoint returned `403` from this environment.

## Broad Commodities / DBC-like Diversified Futures Total Return

### Goldman Sachs monthly GSCI workbook (CMDTY 1969-12-31 base)

- Status: `active_base_level`; cached at `sources/raw/cmdty_1970s_research/duke_gsci_0406.xls` (SHA-256 `ae7c428e26ba56c1fb433d75db58d8c51105d1a95b63eb2745e5eb7841f0b37a`).
- URL: https://people.duke.edu/~charvey/Teaching/BA453_2005/GSCI_0406.xls (Campbell Harvey's Duke course directory), accessed 2026-09-30.
- Role: sets GSCI spot, ER and TR to 100 at 1969-12-31, the level of the daily series on 1970-01-02, so CMDTY's base row is 100 and the 1970-01-02 return is zero. Its January 1970 returns (ER +1.15%, TR +1.78%) equal CMDTY's base-to-month-end returns.
- Caveats: copyright 2004 The Goldman Sachs Group; a course copy, not a vendor delivery.

### Direct daily GSCI ER/TR — Trading_Commo public workbook

- Status: `active_daily_gsci_redistribution_rights_unverified`.
- [Pinned source](https://raw.githubusercontent.com/yessinemx/Trading_Commo/f5ecf1507fb9cc98ffcc1f69c217793f5f9272a3/data/GSCI_Data.xlsx),
  commit `f5ecf1507fb9cc98ffcc1f69c217793f5f9272a3`, accessed 2026-09-30.
- SHA-256: `918e4046300180e0274781bfa6f1f5dcf2dc7df61b9229f9d4a9ea124da2a9f8`;
  442,834 bytes; ignored raw cache `sources/raw/broad_commodities_gsci_daily.xlsx`.
- Observed coverage: 14,609 complete weekdays, 1970-01-02–2025-12-31,
  sheet `Données GSCI`, with Spot, ER and TR.
- Use: paired ER into Close and TR into Adj Close through 1991-01-02,
  normalized independently on the preserved 5,255 CMDTY dates.
- Provenance: companion code supports an author-claimed Bloomberg
  `PX_LAST` extraction with previous-value fill on non-trading weekdays.
  Original terminal extraction is not authenticated. Holidays may carry levels.
  All imported history precedes the May 1, 1991 index launch and is provider
  back-calculation.
- Checks: 360 exact monthly 1970s Spot/ER/TR matches to an older Duke workbook;
  2,607 1970s TR matches to another public delivery; 22 annual TR and 22 SEC level
  rounding gates; 3,035 common dates with the user's Investing TR export.
  Delivery sources can share upstream history. Daily ER has less external
  daily corroboration than TR.
- Rights: no vendor or derived-publication grant verified. Public availability
  and code licensing do not establish data redistribution rights.
- [Research](research/cmdty_daily_1970s_followup.md),
  [research review](research/cmdty_full_history_astra_review.md),
  [implementation review](research/cmdty_daily_implementation_astra_review.md),
  [current methodology](methodology_cmdty.md).

### Preserved project baseline — BCOM/IRX/DBC migration inputs

- Status: `active_preserved_later_return_ratios`.
- Baseline Git commit: `20396a64b4203cb9d06b4d096e473f268a57684b`;
  CSV SHA-256 `d31df07d79f778ce48069c383342e2784d837c4d3dfbd58da921b4685f8856d7`.
- The implemented migration keeps every observation date and all 8,973 later return
  pairs, scaling ER and TR levels separately from the new GSCI endpoint.
  Both splice ratios are verified. Old full Yahoo caches are absent, so later
  vendor values were preserved from Git, not newly authenticated.
- The versioned baseline, identical ignored archive, scales and error checks are
  recorded in `sources/manifests/broad_commodities_build.json`.

### Yahoo BCOM and IRX — raw-source full builds

- [BCOM chart](https://query1.finance.yahoo.com/v8/finance/chart/%5EBCOM):
  excess-return proxy through 2006-02-06, with January 2, 1991 overlap.
  Type is inferred from annual-return behavior rather than official payload
  metadata. Its endpoint returned 404 in September 2026; full rebuilds require
  a valid permitted historical cache or another reviewed source.
- [IRX chart](https://query1.finance.yahoo.com/v8/finance/chart/%5EIRX):
  BCOM collateral only, using a forward-filled annualized percentage rate and
  `1 + IRX / 100 × days / 365` over the calendar days since the previous
  observation (per observation only, before December 2026). Direct GSCI uses its own TR.
- Required dates, index identity, row counts, ordering and gaps are validated.
  Optional failed refreshes preserve valid caches.

### Yahoo DBC — active ETF tail

- [DBC chart](https://query1.finance.yahoo.com/v8/finance/chart/DBC):
  ETF close and adjusted-close returns from 2006-02-07, using its February 6 overlap.
- Ordinary updates read the committed processed CSV and fetch only recent DBC.
  Earlier GSCI and BCOM history and provenance are preserved.
- DBC fund net returns reflect expenses, distributions and Yahoo adjustments.
  Its roll rules and weights differ from both GSCI and BCOM.

### Superseded and limited alternatives

MacroMicro's sparse TR anchor and Yahoo SPGSCI's daily spot overlay have been
replaced by the paired daily source. The World Bank monthly spot model and old
LBMA metals fill were superseded earlier. AQR's monthly long-run index is
equal-weighted. The historical statement that no public daily 1970s source was
found is superseded by the acquired workbook; the provider back-calculation and
redistribution qualifications still apply.

Licensed daily index feeds remain useful for upstream authentication and further
validation. The acquired individual futures archives do not themselves supply a
complete historical GSCI constituent reconstruction.

## 3x U.S. Large Cap (UPRO-like) / USLCAP3X

Derived leveraged dataset. The underlying exposure is the project's own `USLCAP` total-return
series; `^IRX` supplies the financing benchmark; `UPRO` is the live-overlap calibration and
post-inception return source.

### USLCAP base dataset (us_large_cap_sp500)

- Status: `active`
- Path: `data/processed/us_large_cap_sp500.csv`
- Role: underlying daily total return (`u`) for the 3x daily-reset model.
- Current finding: the `Total Return` column is S&P 500 daily total return (French/CRSP large-cap
  before `^SP500TR`, then `^SP500TR`) from 1970-01-02.
- Caveats: pre-1988 underlying is a CRSP large-cap proxy; the synthetic 3x series inherits that
  approximation.

### Yahoo Finance / ^IRX (financing benchmark)

- Status: `active`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/%5EIRX
- Role: financing-rate benchmark for the borrowed (2x) exposure, 1970-present.
- Current finding: 13-week T-bill annualized discount yield (percent), daily from 1970-01-02.
  A calibrated borrowing spread is added; financing accrues actual/360 on the `(L-1)` exposure.
- Caveats: `^IRX` is a T-bill proxy for the fund's swap/borrowing rate; the true rate is closer
  to the overnight/fed-funds rate plus a time-varying counterparty spread. Missing dates are
  forward-filled.

### Yahoo Finance / UPRO (observed ETF + calibration target)

- Status: `active_from_2009`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/UPRO
- Role: observed adjusted-close total returns from inception, and calibration target for the
  synthetic pre-inception model.
- Current finding: daily adjusted history from 2009-06-25. The calibrated model reproduces UPRO
  over the overlap at 0.998 daily correlation, ~3.2% annualized tracking error, and cumulative
  growth within ~0.01%.
- Caveats: Yahoo/yfinance data rights must be reviewed before redistribution; official ProShares
  NAV total-return history was not used.

### ProShares UPRO prospectus / fund page

- Status: `reference`
- URL: https://www.proshares.com/our-etfs/leveraged-and-inverse/upro
- Role: parameter reference (3x daily S&P 500 objective). The model keeps the 0.91% expense ratio of its calibration; the fund page listed 0.88% on 2026-12-15.

## 3x Long-Term Treasury (TMF-like) / LTT3X

Derived leveraged dataset. The underlying exposure is the project's own `LTT` total-return
series; `^IRX` supplies the financing benchmark; `TMF` is the live-overlap calibration and
post-inception return source.

### LTT base dataset (long_term_us_treasury)

- Status: `active`
- Path: `data/processed/long_term_us_treasury.csv`
- Role: underlying daily total return (`u`) for the 3x daily-reset model.
- Current finding: the `Total Return` column is TLT-like long-Treasury daily total return (Fed
  yield-curve 25-year par model before VUSTX, then VUSTX, then TLT) from 1970-01-02.
- Caveats: pre-2002 underlying is a Fed 25-year par model and VUSTX, not the ICE 20+ Year index
  TMF tracks — a documented duration/exposure mismatch the synthetic 3x series inherits.

### Yahoo Finance / ^IRX (financing benchmark)

- Status: `active`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/%5EIRX
- Role: financing-rate benchmark for the borrowed (2x) exposure, 1970-present (shared with
  USLCAP3X and the broad-commodities collateral model).
- Current finding: 13-week T-bill annualized discount yield (percent), daily from 1970-01-02.
  A calibrated borrowing spread is added; financing accrues actual/360 on the `(L-1)` exposure.
- Caveats: `^IRX` is a T-bill proxy for the fund's swap/futures financing rate. Missing dates
  are forward-filled.

### Yahoo Finance / TMF (observed ETF + calibration target)

- Status: `active_from_2009`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/TMF
- Role: observed adjusted-close total returns from inception, and calibration target for the
  synthetic pre-inception model.
- Current finding: daily adjusted history from 2009-04-16. The calibrated model reproduces TMF
  over the overlap at 0.997 daily correlation, ~3.7% annualized tracking error, and cumulative
  growth within ~0.04%. TMF's cumulative return over the rising-rate overlap is well below 1.0
  (large leverage decay).
- Caveats: Yahoo/yfinance data rights must be reviewed before redistribution; official Direxion
  NAV total-return history was not used.

### Direxion TMF prospectus / fund page

- Status: `reference`
- URL: https://www.direxion.com/product/daily-20-year-treasury-bull-bear-3x-etfs
- Role: parameter reference (3x daily ICE U.S. Treasury 20+ Year Bond Index objective; ~1.06% ER).

## 3x Intermediate-Term Treasury (TYD-like) / ITT3X

Derived leveraged dataset. The underlying exposure is the project's own `ITT` total-return
series; `^IRX` supplies the financing benchmark; `TYD` is the live-overlap calibration and
post-inception return source. Note: the genuine 3x 7-10 year Treasury ETF is Direxion **TYD**;
ProShares **UST** is a **2x** fund despite the backlog's "3x UST" label.

### ITT base dataset (intermediate_term_us_treasury)

- Status: `active`
- Path: `data/processed/intermediate_term_us_treasury.csv`
- Role: underlying daily total return (`u`) for the 3x daily-reset model.
- Current finding: the `Total Return` column is IEF-like intermediate-Treasury daily total return
  (Fed yield-curve 8.5-year par model before VFITX, then VFITX, then IEF) from 1970-01-02.
- Caveats: pre-2002 underlying is a Fed 8.5-year par model and VFITX, not the ICE 7-10 Year index
  TYD tracks.

### Yahoo Finance / ^IRX (financing benchmark)

- Status: `active`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/%5EIRX
- Role: financing-rate benchmark for the borrowed (2x) exposure, 1970-present (shared across the
  leveraged datasets and the broad-commodities collateral model).
- Current finding: 13-week T-bill annualized discount yield (percent), daily from 1970-01-02.

### Yahoo Finance / TYD (observed ETF + calibration target)

- Status: `active_from_2009`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/TYD
- Role: observed adjusted-close total returns from inception, and calibration target for the
  synthetic pre-inception model.
- Current finding: daily adjusted history from 2009-04-16. The calibrated model matches TYD's
  cumulative growth within ~0.02%, but full-overlap daily correlation is only ~0.88 (~10% ann.
  TE): correlation is 0.92-0.996 in 2009-2013 and 2019-2026 but collapses to 0.37-0.66 in
  2014-2018, reflecting TYD's thin trading and stale/illiquid Yahoo closes in that low-AUM period.
- Caveats: cumulative growth (robust to mean-reverting stale-price noise) is the calibration
  target; daily fidelity is validated on the clean recent era. Yahoo/yfinance data rights apply.

### Direxion TYD prospectus / fund page

- Status: `reference`
- URL: https://www.direxion.com/product/daily-7-10-year-treasury-bull-bear-3x-etfs
- Role: parameter reference (3x daily ICE U.S. Treasury 7-10 Year Bond Index objective; ~1.09% ER).

### ProShares UST (rejected — wrong leverage)

- Status: `rejected`
- URL: https://www.proshares.com/our-etfs/leveraged-and-inverse/ust
- Role: none for ITT3X. UST is ProShares Ultra 7-10 Year Treasury, a **2x** fund (not 3x); it is
  the reference fund for the separate `ITT2X` (2x) dataset below.

## 2x datasets / USLCAP2X, GLSTOCK2X, GLBOND2X, STT2X, ITT2X, LTT2X

Derived leveraged datasets built by `src/leveraged_2x.py`. Each uses its base dataset's `Total
Return` and Yahoo `^IRX` (as for the 3x datasets). Live-fund sources, checked 2026-10-31:

- Status: `active_from_2006`. Yahoo `SSO`, ProShares Ultra S&P500, 2x S&P 500, net expense ratio
  0.84% (gross 0.88%). https://www.proshares.com/our-etfs/leveraged-and-inverse/sso
- Status: `active_from_2026`. Yahoo `WLDU`, Leverage Shares 2x Long World Stock Daily ETF, 2x VT
  through total return swaps, total expense ratio 0.75%, inception 2026-03-10.
  https://leverageshares.com/us/etfs/leverage-shares-2x-long-world-stock-daily-etf/
- Status: `active_from_2010`. Yahoo `UST`, ProShares Ultra 7-10 Year Treasury, 2x ICE U.S. Treasury
  7-10 Year, net 0.95% (gross 1.24%). https://www.proshares.com/our-etfs/leveraged-and-inverse/ust
- Status: `active_from_2010`. Yahoo `UBT`, ProShares Ultra 20+ Year Treasury, 2x ICE U.S. Treasury
  20+ Year, net 0.95% (gross 0.98%). https://www.proshares.com/our-etfs/leveraged-and-inverse/ubt
- Status: `rejected`. Scalable MSCI AC World (2x) Leveraged Daily Swap Xtrackers UCITS ETF (SC2X,
  LU3386643970, 0.45%): newer than WLDU, not US-listed, and not referenced to VT.
- No 2x global bond or 2x 1-3 year Treasury fund was found (ProShares fund list, US issuers, UCITS
  listings). GLBOND2X and STT2X are modeled with UST parameters on every row.

## 2x Gold (UGL-like) / GOLD2X

Derived leveraged dataset. Historical modeling uses pre-GLD GOLDPM spot returns
and the frozen previously published spot input through UGL inception. `^IRX`
supplies financing; observed UGL supplies subsequent returns. GLD sets the
post-2004 base calendar and was a timing cross-check in the earlier study, but
its current ETF returns are not the fee-free leveraged-model input.

### GOLDPM base dataset (gold)

- Status: `active`
- Path: `data/processed/gold.csv`
- Role: underlying daily return (`u`) for the 2x daily-reset model.
- Input: unchanged pre-GLD GOLDPM spot returns plus frozen previously published
  spot returns in `sources/derived/gold_2x_historical_spot_returns.csv` through
  2008-12-03. Modern GOLDPM follows GLD and includes GLD expenses; it is not the
  fee-free leveraged-model input. The archive includes GLD-stepped UK holidays.
- Existing leveraged model and subsequent observed UGL history are preserved.

### Yahoo Finance / ^IRX (financing benchmark)

- Status: `active`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/%5EIRX
- Role: financing-rate benchmark for the borrowed (1x) exposure of the 2x fund, 1970-present.

### Yahoo Finance / UGL (observed ETF + calibration target)

- Status: `active_from_2008`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/UGL
- Role: observed adjusted-close total returns from inception, and calibration target.
- Current finding: daily adjusted history from 2008-12-03. The calibrated model matches UGL's
  cumulative growth within ~0.07%, but full-overlap daily correlation is only ~0.67 (~28% ann. TE),
  roughly constant across years — a timing basis, not a data problem.

### Yahoo Finance / GLD (timing-basis cross-check)

- Status: `validation`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/GLD
- Role: original diagnostic, not a GOLD2X return source. GLD now supplies the base
  trading calendar. In the earlier study, UGL daily returns vs 2x-GLD correlate at ~0.997 (both
  at US close), while LBMA PM-fix returns vs same-day GLD correlate at ~0.66 — proving the modest
  UGL-vs-model correlation is the LBMA-fix vs US-close clock offset, and the 2x model logic is right.

### ProShares UGL prospectus / fund page

- Status: `reference`
- URL: https://www.proshares.com/our-etfs/leveraged-and-inverse/ugl
- Role: parameter reference (2x daily Bloomberg Gold Subindex objective; 0.95% ER). Benchmark is
  futures-based; the model underlying is LBMA spot, with the calibrated spread absorbing roll/storage.

## U.S. CPI-U Inflation Index / CPI

Calendar-daily inflation deflator for real-return backtesting analysis. BLS is the
origin of the monthly observations; FRED is an approved alternative delivery
route during transient BLS API failures. Daily expansion and quality flags are
unchanged by the delivery route.

### BLS CPI-U / CUUR0000SA0

- Status: `active`
- Endpoint: https://api.bls.gov/publicAPI/v2/timeseries/data/
- Role: primary monthly CPI-U source.
- Current finding: monthly not seasonally adjusted CPI-U, all urban consumers, U.S. city average, all
  items, index 1982-84=100. Current daily coverage and the latest monthly observation
  are recorded in the README and `sources/manifests/cpi_inflation_build.json`.
- Caveats: BLS does not publish observed daily CPI. The processed daily dataset uses constant log
  interpolation between monthly observations and carries the latest monthly level forward after
  the last release. The incremental updater can recover from transient delivery
  failures through the approved FRED routes below; a malformed BLS payload or a
  non-transient HTTP error still fails. The explicit full historical builder
  continues to use BLS directly.

### FRED CPIAUCNS

- Status: `approved`
- URL: https://fred.stlouisfed.org/series/CPIAUCNS
- Deliveries: standard CSV export at `https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCNS`,
  then `https://fred.stlouisfed.org/data/CPIAUCNS` after a transient CSV failure.
- Role: validation/reference and transient-outage delivery fallback for BLS
  `CUUR0000SA0`. This is the same upstream BLS index, not an independently calculated CPI.
- Verified recovery: on 2026-10-24 both FRED formats matched all 20 committed
  observed months from January 2025 through September 2026, with the same
  unpublished October 2025 period. The standard export with an identifying
  application User-Agent succeeded after earlier request formats timed out;
  dates are filtered locally. The hosted daily publisher then used fresh FRED
  data successfully during the real BLS HTTP 503 outage.
- Acceptance: require the committed monthly anchor, at least three matching
  monthly observations, identical observed-month coverage in the overlap, and
  consecutive new monthly observations. Verify provider identity, finite positive
  levels, retrieval time, raw-response hash, target and coverage; reject stale
  or conflicting data. FRED republishing does not change interpolation or
  historical values. See the [source policy](update_source_policy.md#cpi-delivery-fallback)
  and [operations guide](operations/daily-refresh.md).

## Global All-World Stocks / GLSTOCK

Long-horizon global equity total-return proxy. The target style is VT / MSCI ACWI / FTSE
All-World. Public daily all-world total-return history back to 1970 was not available without a
licensed source, so the early history is model-derived and heavily caveated.

### MSCI World Annual Gross Total Returns

- Status: `active_model_input`
- Role: annual return anchor for the 1970-1989 model segment.
- Current finding: MSCI World has public annual gross total-return history from 1970.
- Caveats: annual returns are not daily observations. Months follow a GDP-weighted blend of
  USLCAP and an ex-U.S. path, days follow USLCAP, and a constant log overlay makes each calendar
  year match the annual MSCI World gross return.

### USLCAP Base Dataset

- Status: `active_model_input`
- Path: `data/processed/us_large_cap_sp500.csv`
- Role: within-month daily path and U.S. monthly leg for 1970-1990, including the 1990 gap.
- Caveats: the daily shape inside each month is U.S.; monthly co-movement comes from the blend.

### OECD Share Prices (`DF_FINMARK`, measure `SHARE`)

- Status: `active_model_input`
- URL: https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/.M.SHARE......?startPeriod=1969-01&endPeriod=1990-12&format=csvfilewithlabels
- Role: monthly ex-U.S. price path for 15 developed markets, 1969-1990, cached as
  `sources/raw/global_stocks_oecd_share_prices_1969_1990.csv`.
- Current finding (2026-12-16): monthly coverage from 1968 for Australia, Canada, France, Germany,
  Italy, Japan, the Netherlands, Switzerland, Sweden, Finland and the United Kingdom; Denmark 1983,
  Belgium and Spain 1985, Norway 1986.
- Caveats: national price indices, not total return; some are monthly averages. Converted with
  month-end BIS rates (GLBOND's cache), with JST `eq_dp` dividend yields added and JST real-GDP
  weights. OECD content published since July 2024 is CC BY 4.0. Over 1975-1990 the resulting
  ex-U.S. return correlates 0.85 monthly with French's EAFE-weighted international index.

### Kenneth French Data Library / Developed 3 Factors Daily

- Status: `active`
- URL: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/Developed_3_Factors_Daily_CSV.zip
- Role: daily developed-market total-return source from 1990-07-02 to the VT splice.
- Current finding: daily `Mkt-RF` and `RF`; the build uses `(Mkt-RF + RF) / 100`.
- Caveats: developed markets only; excludes emerging markets before VT.

### Yahoo Finance / VT

- Status: `active_from_2008`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/VT
- Role: observed Vanguard Total World Stock ETF adjusted-close total-return segment.
- Current finding: adjusted-close history starts on 2008-06-26; build uses observed VT returns from
  the next row onward.
- Caveats: ETF net returns include expenses, sampling/tracking differences, and Yahoo adjusted-close
  dependence.

### Licensed MSCI ACWI / FTSE All-World Daily Total Return

- Status: `candidate_upgrade`
- Role: preferred future replacement for the model-derived/public-source proxy chain.
- Caveats: requires licensed access and redistribution review.

## Unhedged Global Bonds / GLBOND

Long-horizon unhedged global bond proxy. The early-segment daily path is reconstructed from
observed daily FX (BIS) and observed monthly government-bond yields (OECD MEI), GDP-weighted
across 16 advanced economies, and rescaled so each calendar year matches the JST annual basket.
The observed segment uses a daily BND/BWX unhedged blend.

### Jorda-Schularick-Taylor Macrohistory Database

- Status: `active_model_input`
- URL: https://www.macrohistory.net/database/
- Role: annual level anchor + GDP weights for 1970-2007. Each calendar year of the early
  segment is rescaled to compound to the recomputed JST GDP-weighted unhedged USD basket.
  Weights use comparable real GDP (`rgdpmad` x `pop`), not nominal `gdp` (whose units are
  inconsistent across countries — see caveat).
- Current finding: annual government bond total returns, USD exchange rates, real GDP per
  capita (`rgdpmad`), population, and nominal GDP for 18 advanced economies since 1870;
  16 contribute valid data every year 1970-2007.
- Caveats: annual frequency; supplies the level anchor only, not the within-year path. Do
  not weight by `gdp / xrusd`: JST nominal `gdp` is in inconsistent local-currency units
  (US in billions, Spain in millions of pesetas), which mis-weights the basket toward small
  economies (US ~0.3%). Weight by real GDP instead. JST has
  non-commercial license terms; review before redistribution.

### BIS Daily Exchange Rates (`WS_XRU`, via DBnomics)

- Status: `active_model_input`
- Endpoint: https://api.db.nomics.world/v22/series/BIS/WS_XRU/D.<area>.<ccy>.A
- Role: genuine daily FX leg of the 1970-2007 path (local currency per USD), for all 16
  countries. Euro-legacy countries use the chained `.EUR.` series.
- Current finding: daily rates back to the 1950s-1971 (JPN from 1969-12, AUS/FIN from 1971-01);
  uniformly quoted as local currency per USD (same convention as JST `xrusd`). Key-less.
- Caveats: pre-1971 FX is fixed (Bretton Woods), so genuinely flat there; daily series sampled
  onto the U.S. trading-day grid by forward-fill.

### OECD MEI Long-Term Interest Rates (`IRLTLT01`, via DBnomics)

- Status: `active_model_input`
- Endpoint: https://api.db.nomics.world/v22/series/OECD/MEI/<ISO3>.IRLTLT01.ST.M
- Role: monthly 10-year government-bond yield leg for countries without a daily source. Each
  month a constant-maturity 10y par bond is repriced (price move + coupon carry), smoothed
  within month.
- Current finding: monthly yields from 1970 or earlier for 9 of 16 countries (US, Germany, UK,
  Canada, France, Netherlands, Switzerland, Belgium, Australia); Japan from 1989, Italy 1991,
  Spain 1980, Nordics in the 1980s. Key-less.
- Caveats: monthly frequency (not daily); countries without an early yield are basket-proxied on
  the bond-price leg until their data begins, but still carry daily FX.

### Swinkels international monthly government bond workbook (GLBOND Sweden and Norway legs)

- Status: `active_model_input`
- URL: https://dataverse.nl/api/access/datafile/512630 (DataverseNL doi 10.34894/YWT2IX; figshare doi 10.25397/eur.8152748)
- Role: month-end 10-year yields ("Yield 10Y") for Sweden (from 1919-12, Riksbank series) and Norway (from 1921-01, Norges Bank series), used in GLBOND before each country's OECD coverage (1986-12 and 1985-01).
- Caveats: CC BY 4.0; cite Swinkels, "Data: International Government Bond Returns Since 1947". Month-end yields join OECD monthly averages at the switch month.

### IMF MFS_IR government bond yields (GLBOND Italy and Spain legs)

- Status: `active_model_input`
- URL: https://api.imf.org/external/sdmx/2.1/data/IMF.STA,MFS_IR/ITA+ESP.S13BOND_RT_PT_A_PT.M
- Role: monthly government bond yields for Italy (from 1980-01) and Spain (from 1978-03), used in GLBOND before OECD coverage (1991-03 and 1980-01); one targeted request is cached as `sources/raw/global_bonds_imf_mfs_ir_bond_yields.csv`.
- Caveats: IMF content is reusable with attribution; automated bulk downloads need IMF permission, so only this static request is made, and only by deliberate full rebuilds. Sampling is not stated.

### MoF Japan historical JGB yields (`jgbcm_all.csv`)

- Status: `active_model_input`
- Endpoint: https://www.mof.go.jp/jgbs/reference/interest_rate/data/jgbcm_all.csv
- Role: genuine daily 10y JGB yield for the Japanese bond leg (daily par-bond TR).
- Current finding: daily yields for 1-40y maturities; the 10y column is continuous from
  1986-07-05 (sparse "-" before that). cp932-encoded, Japanese-era dates (S/H/R). Full file
  (~1.2 MB) cached to sources/raw.
- Caveats: 10y benchmark unavailable daily before 1986-07, so Japan stays basket-proxied
  1970-1986; ~4% scattered blanks after are forward-filled.

### Bank of England GLC nominal daily yield curve

- Status: `active_model_input`
- Endpoint: https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/glcnominalddata.zip
- Role: genuine daily 10y nominal spot gilt yield for the UK bond leg (daily par-bond TR).
- Current finding: zip of yearly Excel workbooks; the "4. nominal spot curve" sheet holds
  0.5y-step spot yields with the 10y column from 1979-01. Parsed manually (no openpyxl
  dependency). The 39 MB archive is fetched at build time but not committed; only the compact
  extracted 10y series (`global_bonds_boe_gilt_10y.csv`, ~140 KB) is persisted.
- Caveats: spot (zero-coupon) yields used as the par-model input (minor for a ~flat curve);
  daily from 1979 only.

### In-repo U.S. 7-10y Treasury total return

- Status: `active_model_input`
- Path: `data/processed/intermediate_term_us_treasury.csv`
- Role: genuine daily U.S. bond leg (1970+), reusing the project's Fed-yield-curve-derived
  intermediate Treasury total return rather than re-modelling US rates.
- Caveats: ~8.5y constant maturity (vs 10y for the par-model countries); immaterial and
  absorbed by the annual overlay.

### FRED CSV / stooq daily FX (initial retrieval findings)

- Status: `not_used`
- Initial finding: FRED and stooq daily-FX downloads failed in the build
  environment (connection reset / bot challenge), so BIS `WS_XRU` via DBnomics
  supplies the implemented daily FX leg. This remains a historical selection
  rationale. The later verified FRED CPIAUCSL download does not establish current
  availability, coverage, or suitability of these FX series.

### Yahoo Finance / BND

- Status: `active_segment`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/BND
- Role: U.S. bond component in the observed daily blend.
- Current finding: adjusted-close history from 2007-04-10.

### Yahoo Finance / BWX

- Status: `active_segment`
- Endpoint: https://query1.finance.yahoo.com/v8/finance/chart/BWX
- Role: international unhedged bond component in the observed daily blend.
- Current finding: adjusted-close history from 2007-10-11. BWX is local-currency international
  treasury exposure, so its USD adjusted-close returns include currency effects.

### Licensed Global Bond Index History

- Status: `candidate_upgrade`
- Role: preferred replacement for annual-smoothed model data.
- Candidate sources: FTSE World Government Bond Index total returns, Bloomberg Global Aggregate
  unhedged daily total return, or a constituent-level global sovereign reconstruction.

## Unhedged Global Short-Term (1-3yr) Government Bonds / GLSTBOND

Reuses the GLBOND FX (BIS) and JST inputs. Short-end-specific sources below; status keys as
elsewhere.

### Jorda-Schularick-Taylor (GDP weights + pre-OECD short-rate fallback)

- Status: `active_model_input`
- URL: https://www.macrohistory.net/database/
- Role: prior-year real-GDP (`rgdpmad` x `pop`) basket weights and US-vs-ex-US split; annual
  `stir`/`ltrate` (percent) interpolated to 2yr as the pre-OECD monthly-yield fallback. NB: no
  annual return overlay - `bond_tr` is a 10yr long-bond return, wrong for a 1-3yr series.

### OECD MEI 3-month interbank rate (`IR3TIB01` via DBnomics)

- Status: `active_model_input`
- Endpoint: https://api.db.nomics.world/v22/series/OECD/MEI/
- Role: short node of the 2yr interpolation (with `IRLTLT01`). Coverage varies (US/DEU/CAN from
  the 1960s; CHE from 1999, JPN from 2002), so JST fills the early gaps.

### OECD MEI 10-year rate (`IRLTLT01` via DBnomics)

- Status: `active_model_input`
- Role: long node of the 2yr interpolation; reused from GLBOND.

### MoF Japan historical JGB yields (2yr column)

- Status: `active_model_input`
- Endpoint: https://www.mof.go.jp/jgbs/reference/interest_rate/data/jgbcm_all.csv
- Role: genuine daily 2yr JGB yield. The 1-9yr nodes are continuous from **1974-09-25** -
  twelve years before the 10yr - giving Japan an early short-end daily rate leg.

### Bank of England GLC nominal daily yield curve (2yr node)

- Status: `active_model_input`
- Role: genuine daily 2yr nominal spot gilt yield from 1979 (parser selects the column nearest
  2.0y). Only the extracted 2yr series (`global_short_term_bonds_boe_gilt_2y.csv`) is persisted.

### In-repo U.S. 1-3yr Treasury total return (STT)

- Status: `active_model_input`
- Path: `data/processed/short_term_us_treasury.csv`
- Role: genuine daily US short bond leg (1970+), reusing the project's Fed-yield-curve-derived
  short Treasury rather than re-modelling US rates.

### Yahoo Finance / SHY, ISHG, BWZ

- Status: `active_segment`
- Endpoints: query1.finance.yahoo.com/v8/finance/chart/{SHY,ISHG,BWZ}
- Role: observed GDP-weighted blend. SHY (US 1-3yr Treasury, 2002-07) is the US leg; ISHG
  (iShares 1-3yr Intl Treasury, 2009-01-28) and BWZ (SPDR Short Term Intl Treasury, 2009-01-30)
  are averaged for the developed ex-US leg. Blend begins 2009-01-30.

### Market-cap (investable short sovereign debt) weighting

- Status: `candidate_upgrade`
- Role: preferred weighting basis for a bond fund (vs GDP). Candidate: BIS debt-securities
  statistics for outstanding short-maturity sovereign debt.

### Licensed Global Short Government Bond Index History

- Status: `candidate_upgrade`
- Candidate sources: FTSE WGBI Developed 1-3yr, Bloomberg Short Global Treasury unhedged daily
  total return, or daily per-country 2yr sovereign yields for the remaining markets.

## Spot Exchange Rates / AUDUSD, EURUSD, GBPUSD

Daily spot rates in USD per unit of foreign currency. Details, hashes and terms are in
`sources/citations/fx_rates.md` and [the FX methodology](methodology_fx.md).

### BIS bilateral exchange rates (`WS_XRU`, direct SDMX API)

- Status: `approved` (historical segment only)
- Endpoint: https://stats.bis.org/api/v2/data/dataflow/BIS/WS_XRU/1.0/D.<area>.<ccy>.A
- Role: daily rates for 1970-01-02 to 1998-12-31 (`D.AU.AUD.A`, `D.DE.EUR.A`, `D.GB.GBP.A`), inverted to USD per unit.
- Current finding (2026-11-14): GBP and the German series cover 1970 fully; AUD starts 1971-01-04. Whole-series requests
  arrived truncated, so the builder fetches decade chunks. BIS releases weekly and names the ECB as its primary source of
  recent daily data. The DBnomics mirror used by GLBOND ended on 2025-07-08.
- Caveats: fixing time of pre-1999 observations is not stated; the German series before 1999 is the Deutsche Mark at
  1.95583 per euro; 1970 AUD month ends are BIS end-of-period rates (`M.AU.AUD.E`) with days modeled from sterling. Terms require citing the BIS and restrict commercial use that adds a
  charge for users.

### ECB euro foreign exchange reference rates

- Status: `approved`
- Endpoint: https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip
- Role: every row from 1999-01-04 and the current source for daily updates. EURUSD is the published rate; AUDUSD and GBPUSD
  are crosses through the euro.
- Current finding (2026-11-14): coverage 1999-01-04 to 2026-11-13. The BIS AUD series equals the ECB cross at six decimals
  on all 7,133 common days since 1999, and all three pairs agree within 8.0e-7 relative on the 1999 overlap.
- Caveats: set around 14:10 CET (the ECB's daily concertation time; documented as 14:15 before December 2026), not at the U.S. close; published on TARGET business days for information purposes only;
  reuse requires citing the ECB (wording read from a page summary, not verbatim).

### FRED H.10 and RBA historical rates

- Status: `candidate` (validation)
- Finding: both downloads failed from the build machine on 2026-11-14 (FRED connection failure; RBA HTTP 403), so neither
  was evaluated. They remain the natural independent checks, particularly for AUD before 1984.
