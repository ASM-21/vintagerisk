# vintagerisk

[![DOI](https://zenodo.org/badge/1422661477.svg)](https://zenodo.org/badge/latest-doi/1422661477)

**Rule tested:** In housing, picking the right metro is what matters. **Verdict: Fails.**

**What survives when US housing folk wisdom is tested against public data.**

Twelve tracks, each answering one falsifiable question, on a 217,800-row
metro-month panel covering 906 metros from 2000 to 2024, assembled at runtime
from 76 hash-pinned public sources.

The name is the finding. In credit analysis, *vintage* means the cohort you
belong to by the date you bought, and vintage analysis asks how much of an
outcome is explained by that date rather than by anything the borrower chose.
Applied to housing, the answer here is: most of it. A 2006 buyer beat renting in
**4%** of metros and a 2015 buyer in **99%**. Across every attempt in this repo
to find a signal that would have told you which metro to pick, none worked out of
sample. The risk lives in the vintage.

Full results in **[FINDINGS.md](FINDINGS.md)**. Who in industry would use each
finding is in **[docs/PRACTITIONERS.md](docs/PRACTITIONERS.md)**; the closest
literature, gaps and candidate venues are in **[docs/ACADEMIC.md](docs/ACADEMIC.md)**.

## The caveat that governs everything below

**No finding here has demonstrated out-of-sample value for ordering metros.**
Fitting on data available at a past cutoff and predicting afterwards, track 10's
reversion beats a naive forecaster on levels in every split and has a
within-year R² of **-0.67**: worse than useless for the cross-metro comparison
people actually make. The within-year signal attenuates 4.0x between eras rather
than reversing, so a model trained on the strong period over-applies it. The
repo's most robust finding, track 3's ten-year reversion, is structurally
untestable on fifteen years of usable observations.

The in-sample relationships are real. What has not been shown is that any of them
would have helped anyone in advance.

## What it found

| Claim tested | Verdict | Headline number |
|---|---|---|
| "Buy under 15x annual rent" | **Decides, but only when prices fall** | 2006 buyers: 47% won below 15x vs **0%** above. 2015 buyers: 100% vs 97% |
| Buying beats renting | **Only in the regime tested** | 99% of metros for a 2015 buyer, **15%** for a 2022 buyer |
| Expensive-vs-local-incomes predicts reversion | **No: the income denominator does no work** | price-to-wage R² 0.13 vs price alone 0.11; wages worth 0.02, and swapping in median household income moves the slope by 0.003 |
| Ten-year reversion is a real property of housing | **Only before 1950, internationally** | replicates across 16 countries 1870-2015 (-0.021), but is **-0.078 pre-1950 and +0.012 post-1950** |
| Stretched metros mean-revert | **At 10 years yes; the 3-year momentum is a composition artifact** | -0.061 at 10y survives a balanced panel; +0.038 at 3y falls to +0.020 and crosses zero |
| Metros build when prices rise | **Yes, but the grouping is not about zoning** | elasticity 0.71 across 281 metros; proxy vs Wharton index rho ≈ 0 |
| Building slows rent growth | **Null in the full sample, detectable on a balanced one** | -0.005 CI spans zero; -0.0069, excluding zero, on metros observed every year |
| Affordability collapsed because of prices | **True over 20 years, false for 2021-2023** | price share 82% since 2003; rate effect beat price in **195 of 195** metros in 2021-23 |
| Housing is less affordable than ever | **Not on wage-adjusted data through 2021** | payment-to-wage peaked in **2006** (0.294) vs 0.189 in 2021; 2023 needs 4.8% wage growth to match it |
| Housing beats a 60/40 portfolio | **The leverage does, the asset barely does, and only in some cohorts** | 10.9% vs 9.8% for a 2015 buyer; housing *lost* for 2019 and 2022 buyers |
| HUD Fair Market Rent tracks market rent | **Yes, about three years late** | FMR vs same-year ACS rent growth -0.04; vs ACS three years earlier **0.32** (ZORI vs ACS: 0.20); track 8 moves at most 2.4 points on ACS rents |

**The rule is durable; the answer is not.** Extending the rent record back to
2006 with HUD Fair Market Rents (growth only, anchored to ZORI levels) let the
15x rule be tested through the 2008 crash, which reversed track 2's original
conclusion: the rule's win-rate gap averages 46 points in falling markets against
13 in rising ones. Track 12 re-ran those cohorts on ACS rent growth instead of
FMR's and no verdict moved. Recomputing every headline across
five purchase cohorts (`src/vintagerisk/synthesis.py`) shows all four level
statistics are regime-dependent and two flip sign outright. But the
price-to-rent rule's ability to *order* metros stays within 0.08 across all five
cohorts, while *which* metros are the good ones decays from 1.00 to 0.26. The
panel supports "cheap relative to rent tends to do better" and does not support
"these particular metros are the good ones."

The falsification track has now overturned two headlines: the 3-year momentum in
track 3 is carried by metros that entered Zillow's coverage late (late entrants
+0.141 versus +0.020 for metros present throughout), and the Case-Shiller sign
disagreement is about era rather than measurement.

Originally: Track 3's 3-year momentum result
flips sign on Case-Shiller data, and decomposing the disagreement shows the cause
is **era, not measurement**: restricting the metro set changes the coefficient by
0.003, restricting the era changes it by 0.089. That finding is now reported as
window-specific throughout, which it would not have been without the attack.

## Why you can trust the numbers

**Nothing upstream is committed.** All 76 source files are fetched at runtime from
pinned git commits and verified against recorded sha256 hashes. If a mirror
changes, moves, or relicenses, the build fails loudly instead of silently moving
a published number.

**Two genuinely independent price series.** Zillow's ZHVI is a hedonic model over
listings and assessments; Case-Shiller is repeat-sales on recorded deeds. Their
year-over-year growth rates correlate at a median of 0.947 across the 15 metros
both cover. That is a real cross-check, not a self-consistency check.

**The prose cannot drift from the results.** Beyond the 109 scalar claims,
every table in FINDINGS.md is generated from `results/` by
`scripts/generate_tables.py`, and CI runs it with `--check` so a stale cell fails
the build instead of misinforming a reader.

**Every headline number is pinned by a test that fails on drift.** 176 tests. The
statistical machinery is verified against naive implementations (the vectorised
expanding regression is checked against `polyfit` at multiple indices, the
fixed-effects demeaning against a planted coefficient), and `scripts/check_claims.py`
checks the 109 headline numbers it registers against the current results files.
Numbers elsewhere in the prose are not checked automatically; a January 2027
pass against `results/` corrected about 30 of them in FINDINGS.md.

**Findings are tested on three axes.** Regime (the calendar window moves),
composition (the metro set moves), and specification (analyst choices that were
never forced). Specification curves re-estimate each surviving finding across the
full grid of defensible alternatives, deliberately including settings rejected
elsewhere. Track 10 holds in sign across 36 of 36; track 3's ten-year reversion
holds across 18 of 18 once the measure is fixed on independent grounds, and 18 of
36 otherwise.

**Findings are tested for regime and composition too.** A result can be solid against
calendar regime and fragile against panel composition. Both are computed for
every headline: two of five findings change verdict when the metro set is held
fixed, and they change in opposite directions. Both fragile ones sit at a 3-5
year horizon; every 10-year result is unmoved.

**No parameter is silently disconnected.** `levers.py` perturbs every documented
parameter and asserts the output actually moves; anything inert must be
documented with a reason, and stale exemptions are reported. This exists because
four separate bugs here were levers that looked connected and were not, and each
one presented as a robust result.

**Nothing large goes missing silently.** `coverage.py` audits every analysis
frame for which of the top 100 metros it reaches and attributes each absence to a
cause; unexplained gaps and failed joins fail the build. This exists because five
separate join bugs, one of which dropped Los Angeles from every wage-based
result, passed the entire test suite: tests checked what was present, and a frame
with a metro quietly missing looks exactly like a frame without it.

**The estimator core is shared and checked.** Fixed-effect absorption iterates to
a tolerance and raises if it cannot reach one, rather than running a fixed
iteration count and hoping: a weakly-connected panel needs 194 iterations where
this one needs 9. Bootstrap draws re-absorb the fixed effects instead of treating
them as known. Every primitive is tested against the naive implementation it
replaced.

**Pseudo-replication is measured, not assumed away.** 45,000 regression rows
correspond to roughly 1,128 non-overlapping windows at a 3-year horizon and 373
at 5 years. Naive standard errors understate uncertainty by 3 to 8x; all
inference uses block bootstraps, and the naive figure is reported beside it to
show the size of the error.

**Scope changes are stated, not buried.** Three tracks could not answer their
original question because the data was unreachable. Each says so at the top of
its module, explains what replaced it, and explains why the substitute is not the
same question. No proxy is silently swapped in.

## Ask it about one metro

```bash
python scripts/metro.py "Austin, TX"          # evidence brief, markdown
python scripts/metro.py austin --json          # same, structured
python scripts/metro.py --list                 # every metro by size
python scripts/metro.py "San Jose" --down-payment 0.10 --invest-return 0.05
python scripts/metro.py --compare "Austin, TX" "Raleigh, NC" "Cleveland, OH"
python scripts/metro.py --screen --max-multiple 12
```

`--compare` attaches how much a metro ranking has historically persisted (a 2015
buyer's ranking explains 7% of a 2022 buyer's). `--screen` lists metros under a
price-to-rent threshold **and backtests the same rule**: the 15x screen separated
winners from losers by 47 points for a 2006 buyer and 3 points for a 2015 one, so
it discriminates when prices fall and barely at all when they rise.

Or from Python:

```python
from vintagerisk import metro_brief, metro_panel

print(metro_brief("Austin, TX").to_markdown())
panel = metro_panel()      # 218k validated metro-months
```

Each line in a brief carries its source track and its own weakness, because a
coefficient quoted without its R-squared turns a weak signal into a forecast.
Every brief ends with what it refuses to claim. Ambiguous names raise rather than
guess: `portland` lists both instead of picking one.

## Use the data elsewhere

```bash
python scripts/export_data.py     # tidy CSVs into exports/
```

Writes the cleaned, validated, gap-filled panels (monthly metro prices and rents,
the FMR-extended rent series, QCEW wages, permits, affordability, mortgage rates,
and the Zillow-to-CBSA crosswalk) so you can use them without rerunning anything.
Case-Shiller is deliberately excluded, being the one source here that is not
freely redistributable.

## Install and run

```bash
pip install -e ".[dev]"
python scripts/build_all.py        # fetch, run all tracks, write results/ and figures
python scripts/check_claims.py     # verify prose scalars against the results
python scripts/generate_tables.py  # regenerate FINDINGS tables from results
pytest                             # 176 tests
```

First run downloads about 62 MB. Full build takes roughly three minutes at 2000
bootstrap draws per estimate.

```bash
python scripts/build_all.py 2 3    # run selected tracks only
```

## Layout

```
src/vintagerisk/
  sources.py     pinned manifest: repo, commit, sha256, provenance, license per file
  fetch.py       hash-verified runtime fetching
  property.py    the shared metro-month schema every track reads
  ingest.py      all parsers, the CBSA crosswalk, gap handling
  validate.py    15 track-1 checks, each returning a pinnable number
  tracks/
    t02_rent_vs_buy.py        owner-vs-renter simulation, the 15x rule
    t03_stretch_reversion.py  expanding-window trend deviation, mean reversion
    t04_t05_supply.py         supply response to demand; effect of supply on rents
    t06_owner_returns.py      metro housing returns vs 60/40
    t07_falsification.py      five attacks on the above
    t08_crash_cohorts.py      the 15x rule through the 2008 crash (FMR-extended rents)
    t09_affordability.py      payment change decomposed into price and rate (Shapley)
    t10_price_to_wage.py      price-to-income mean reversion, on QCEW metro wages
    t11_international.py      16-country replication, 1870-2015 (JST macrohistory)
    t12_second_series.py      FMR and QCEW tested against ACS 1-year rent and income
  panelmath.py   fixed effects, OLS, block bootstrap: the shared estimator core
  synthesis.py   cross-track: which headlines are laws and which are regimes
scripts/
  build_all.py    run everything, write results/ and figures
  check_claims.py verify prose numbers against results
docs/
  PRACTITIONERS.md who in industry uses each finding, and how
  ACADEMIC.md      closest literature, gaps, candidate venues
```

## Data

| Series | Coverage | Publisher |
|---|---|---|
| ZHVI metro home values | 894 MSAs, 2000-01 to 2024-10 | Zillow Research |
| ZORI metro rents | 646 MSAs, 2015-01 to 2024-10 | Zillow Research |
| Case-Shiller city indices | 15 metros, 1987 to 2017 | S&P Dow Jones Indices |
| MORTGAGE30US | monthly, 2003-01 to 2023-07 | Freddie Mac via FRED |
| Building Permits Survey | metro annual, 2013 to 2024 | US Census Bureau |
| Population estimates | CBSA, 2020 to 2024 | US Census Bureau |
| Long-run market returns | monthly, 1871 to 2026 | Robert Shiller |
| Fair Market Rents | county annual, 2006 to 2015 | US HUD |
| WRLURI zoning index | 55 CBSAs, 2018 wave | Gyourko, Hartley & Krimmel |
| ACS gross rent + household income | 373 metros, ~2019 cross-section | US Census Bureau |
| ACS 1-year median gross rent + household income | 584 CBSAs, annual 2009-2023 (no 2020) | US Census Bureau |
| QCEW metro average annual pay | 375 metros, annual 2000-2021 | US BLS |
| JST macrohistory (house prices, rental yields) | 16 countries, 1870-2016 | Jordà, Schularick & Taylor |

Every file's exact commit, hash, and license terms are in
[`src/vintagerisk/sources.py`](src/vintagerisk/sources.py) and summarized in
[NOTICE](NOTICE). No upstream data is redistributed here.

## Known limits

- `price_per_sqft` and `inventory` are declared in the schema and populated by
  nothing. No reachable mirror carried them.
- The income denominator is QCEW average pay per covered worker, not median
  household income: a mean, per worker, excluding the self-employed. Track 12
  found median household income actually grew faster over 2009-2019, and that
  swapping it in changes nothing.
- Market rent (ZORI) begins 2015. Earlier rents are FMR growth (2006-2009) and
  ACS growth (2009+) anchored to ZORI, neither of which is market asking rent.
- ZHVI is a smoothed model output, so measured housing volatility (1.8%) is a
  lower bound and any risk-adjusted comparison built on it is an upper bound.
- Tracks 4 and 5 are descriptive, not causal. Permits and rents are jointly
  determined by demand shocks this panel does not observe.

## Related

Companion to [luckycentury](https://github.com/ASM-21/luckycentury), which covers
the household-level version of the same decisions (mortgage payoff vs invest,
safe withdrawal rates). That repo asks what one household should do; this one
asks what the market did. The two share a conclusion from opposite directions:
the era you were handed explains more of the outcome than the choices you made
inside it.

## Citing

Andrew Morrissey ([ORCID 0009-0004-8758-2687](https://orcid.org/0009-0004-8758-2687)).
Machine-readable metadata in [CITATION.cff](CITATION.cff).

## License

Apache-2.0 for the code, Copyright 2026 Andrew Morrissey. Upstream data remains
under its publishers' terms; see [NOTICE](NOTICE).
