# Findings

Eleven tracks testing US housing folk wisdom at the metro level against public
data. Every number below is produced by `python scripts/build_all.py`, pinned by
a test in `tests/test_findings.py`, re-verified against the prose by
`python scripts/check_claims.py`, and every table regenerated from the results by
`python scripts/generate_tables.py`.

Read the caveats. Most results here are weaker than the folk claim they test,
several are regime artifacts rather than laws, and the falsification track
overturned two headlines that a less paranoid build would have published. The
governing caveat is first, not last: nothing here predicts out of sample.

---

## The result that matters most: nothing here predicts out of sample

Every other section asks whether a coefficient is stable across ways of computing
it. None asks the question a reader actually has: **if you had fitted this
relationship using only what existed at the time, would it have helped
afterwards?** That is a strictly harder test, and it is the only one that cannot
be passed by overfitting.

Fitting on observations whose forward window closed before a cutoff and
predicting the ones that start after it:

| Finding | Beats the training mean | Orders metros correctly |
|---|---|---|
| Track 10: price-to-wage reversion, 5y | **100% of splits** (R² +0.42) | **0% of splits** (R² **-0.67**) |
| Track 3: trend reversion, 3y | 25% of splits | 50% of splits (R² -0.03) |
| Track 3: trend reversion, 10y | **structurally untestable** | **structurally untestable** |

**The apparent success is entirely a level effect.** Track 10 beats a naive
forecaster in every split, and that is real, but it comes from getting the
average right rather than from telling metros apart. Strip each test year's own
mean from both the prediction and the outcome, leaving only the ordering that
anyone choosing between cities would rely on, and the R² is **-0.67**. Using the
signal to rank metros would have been substantially worse than ignoring it.

**The mechanism is decay, not reversal.** The within-year slope does not flip
sign: it falls from -0.182 in 2000-2011 to -0.047 in 2012-2016, and the variance
it explains from 0.39 to 0.03, an attenuation of **3.9x**. A model carrying the
older, steeper slope over-predicts the spread between metros. That distinction
matters, because "the signal reversed" and "the signal weakened and was applied
too strongly" call for different responses.

**The most robust finding in the repo cannot be tested at all.** Track 3's
ten-year reversion survived every specification, a balanced panel, and an
independent price series. But a training row needs its forward window closed by
the cutoff and a test row needs a forward window that exists, and with usable
start years running only 2009-2014 no cutoff leaves enough on both sides. The
honest statement is not that it passed or failed, but that fifteen years of
usable observations cannot answer the question. Relaxing the windows to
manufacture a split would train the model on the period it is asked to predict.

**So: zero of three testable findings show out-of-sample cross-sectional skill.**
That does not make the in-sample relationships false. It means this panel has not
demonstrated that any of them would have been usable in advance, which is a
different and much weaker claim than the one a reader might otherwise take away.

## Synthesis: three axes of fragility

Findings here fail in three different ways, and a result can be solid on one axis
and fragile on another. **Regime** fragility means the number changes when the
calendar window moves. **Composition** fragility means it changes when the set of
metros moves. **Specification** fragility means it changes under analyst choices
that were never forced. All three are computed, not asserted.

Nothing in this repo has survived all three unqualified. The ten-year reversion
comes closest, and it needs an argument about measurement to get there.

### Specification: which findings survive the choices nobody had to make

A third axis, and the one an author is least able to see. Track 3's size cap,
minimum history, fixed effects and choice of measure were all defensible and none
was forced. Each surviving finding is re-estimated across the full grid of
alternatives, including settings rejected elsewhere, because a curve built only
from choices the author liked measures self-consistency rather than robustness.

| Finding | Specs | Same sign and significant | Beta range |
|---|---|---|---|
| Track 3: 10-year reversion | 36 | **50%** | -0.069 to +0.010 |
| Track 3, on the justified measure | 18 | **100%** | -0.069 to -0.044 |
| Track 10: 5-year price-to-wage reversion | 36 | **100%** | -0.234 to -0.061 |

**One choice carries the entire track 3 failure.** The measure moves the mean
coefficient by 0.057; every other setting moves it by at most 0.005. Using the
raw log trend gap gives -0.053; using the sigma-scaled version gives +0.004, a
sign flip. Restricted to the raw gap, **all 18 specifications agree in sign and
significance**.

That is only a defence because the sigma measure was independently shown to be
contaminated by sample age (1.81x more correlated with regression maturity, see
track 3 above). Ruling out half a specification curve on the strength of evidence
gathered for another purpose is legitimate; ruling it out because it disagrees
would not be.

**Track 10 is robust in sign across every specification** but not in magnitude:
requiring ten years of history before computing the expanding mean weakens the
coefficient from about -0.22 to -0.070. The direction is safe; the size is not.

### Composition: which findings survive holding the metro set fixed

<!-- table:composition -->
| Finding | Full panel | Balanced panel | Verdict survives |
|---|---|---|---|
| track 3: stretch predicts growth, 3y | +0.0377 | +0.0195 | **no** |
| track 3: stretch predicts growth, 10y | -0.0605 | -0.0639 | yes |
| track 4: permit elasticity | +0.7426 | +0.8590 | yes |
| track 5: permits vs rent growth (null) | -0.0047 | -0.0072 | **no** |
| track 10: price-to-wage reversion, 5y | -0.2172 | -0.2319 | yes |
<!-- endtable -->

Two of five change verdict, and they change in **opposite directions**: track 3's
three-year momentum disappears, and track 5's null becomes a detectable effect. A
null is fragile in exactly the way a positive result is, which is easy to forget
when a null feels like the conservative answer.

The pattern worth noticing is the horizon. Both fragile findings sit at a three
to five year window; every ten-year result and every decade-scale cohort outcome
is unmoved. Short-horizon housing results in this panel are, so far, mostly
statements about which metros happened to be in the sample.

## Regime: which of these are laws, and which are periods?

> Updated after track 8. The original version of this section saw only rising
> markets and concluded the price-to-rent rule "ranks but does not decide."
> Adding the 2006-2010 cohorts reversed that.

Computed in `src/vintagerisk/synthesis.py`, not asserted. Every headline is
recomputed across five purchase cohorts (2015, 2017, 2019, 2021, 2022) and, where
applicable, across eras.

**All four level statistics are regime-dependent, and two flip sign.**

| Statistic | Range across cohorts | Verdict |
|---|---|---|
| Owner win rate | 14.9% to 98.4% | varies >2x |
| Median owner advantage | -7.6% to +73.6% of price | **flips sign** |
| Unlevered housing minus 60/40 | -10.1pp to +1.1pp | **flips sign** |
| Metros beating 60/40 unlevered | 0.5% to 72.4% | varies >2x |

Track 6's headline (housing 10.9% vs 60/40's 9.8%) is a fact about the 2015
cohort and nothing more. The 2019 cohort's housing **lost** to 60/40 by 0.4pp,
and in the 2022 cohort **0.5% of metros** beat the benchmark. Track 3's stretch
coefficient is -0.051 in 2010-2014 and +0.105 in 2015-2021, a sign flip on the
same measure and the same panel.

**The interesting part is what the ranks do, because they split in two.**

| Rank statistic | Range | Verdict |
|---|---|---|
| Does the 15x rule keep ordering metros well? | rho -0.61 to -0.70 (range **0.10**) | **stable** |
| Are the same metros still the good ones? | 1.00 down to **0.27** by 2022 | decays sharply |

This is the finding that survived. The *rule* is durable: within any cohort,
cheap-relative-to-rent metros do better, about equally reliably in every period
tested. The *answer* is not: a 2015 buyer's metro ranking correlates only 0.27
with a 2022 buyer's, decaying monotonically in between (1.00, 0.92, 0.80, 0.64,
0.27).

So the panel supports "cheap relative to rent tends to do better" and does not
support "these particular metros are the good ones."

**And the rule discriminates precisely when the decision is expensive.** Across
all ten cohorts now available, the win-rate gap between buying below and above
15x averages **51 points in falling markets** against **13 points in rising
ones**, and the rank correlation is stronger in crashes (-0.82) than in booms
(-0.67). A valuation rule that looks useless in a boom is not a useless rule; it
is a rule being asked a question with only one answer.

### A correction this produced

The era split also showed that track 4's pooled permit elasticity (0.82) sits
**above both** subperiod estimates (0.25 for 2015-2019, with a CI spanning zero,
and 0.58 for 2020-2023). That is a pooling effect from the two-way fixed effects
using variation across the period boundary, not a stronger signal. The 0.82
headline should be read as an upper end, and the 2015-2019 subperiod on its own
says nothing distinguishable from zero. Flagged by
`test_synthesis_track4_pooled_estimate_exceeds_both_subperiods`.

---

## The one-paragraph version

Buying a house in a large US metro in mid-2015 beat renting in 98% of metros by
late 2024, and the "buy under 15x annual rent" rule ranked which metros did best
(Spearman rho = -0.61). But almost none of that is the rule working. A buyer in
mid-2022 won in **15%** of the same metros. What the 2015 cohort captured was a
3.98% mortgage rate followed by the largest US price run in forty years, applied
at five-to-one leverage. Unlevered, metro housing returned a median 10.9% a year
against 9.8% for a 60/40 portfolio over the same window; levered owner equity
returned 18.8%. The gap between those two numbers is the entire finding.

---

## Track 1: the shared metro panel

**217,800 metro-months, 906 metros, 2000-01 to 2024-10.** 15 of 15 validation
checks pass.

The check worth trusting is the independent one. Zillow's ZHVI is a hedonic model
over listings and assessments; S&P Case-Shiller is repeat-sales on recorded
deeds. Across the 15 metros both cover, their year-over-year growth rates
correlate at a **median of 0.947**, worst case Atlanta at 0.858. Two very
different methodologies see the same housing market.

Sanity anchors: Las Vegas fell **63.9%** peak to trough 2006-2012, Phoenix 56.4%,
Miami 52.1%, while Dallas fell only 10.6%. Median national price-to-rent is
**16.1**, sitting inside the 15-20x band the folk rule treats as normal.

### What the schema promises and does not

`price_per_sqft` and `inventory` are declared in the schema and **populated by
nothing**. Zillow publishes both; no reachable mirror carried them. They are kept
as explicit all-null columns and reported as empty in every coverage summary,
rather than being dropped so that a later reader assumes they were never wanted.

### Gaps are real, and are not a parse bug

Zillow omits a month when it cannot estimate one, including in large metros
(Dallas has no 2004-03, Phoenix no 2004-07 or 2004-08). 432 gap-months across 169
metros, longest run 5 months, **0.2% of price rows**. `regular_panel()`
interpolates them linearly, flags every filled cell, and extrapolates nothing
past a metro's observed range. No track may assume contiguity without it.

---

## Track 2: rent vs buy, and the 15x rule

**Scope change.** The original question was breakeven holding period by metro and
decade. ZORI begins 2015-01, so the record contains exactly one rent era.
Breakeven-by-decade is not computable, and reconstructing pre-2015 rents from
prices would manufacture the relationship the track exists to test. The answered
question is the cross-sectional one the rule actually makes: does the multiple at
purchase predict the realized owner-minus-renter outcome?

**Setup.** 185 metros, purchase June 2015 at the prevailing 3.98% 30-year fixed,
20% down, held to October 2024. Owner pays interest, principal, tax, maintenance,
insurance; renter pays market rent and invests the difference plus the down
payment at 7%. No mortgage interest deduction, no capital gains exclusion (see
Assumptions below).

| Result | Value |
|---|---|
| Metros where owning won | **98.4%** |
| Rank correlation, multiple vs advantage | **-0.61** (p < 1e-19) |
| Win rate below 15x | 100% |
| Win rate at or above 15x | 96.4% |
| Median advantage below 15x | 89.7% of purchase price |
| Median advantage at or above 15x | 58.4% of purchase price |
| Median months to breakeven | 20.5 |

**The rule ranks; it does not decide _in this cohort_.** A 3.6-point win-rate
gap is not a decision procedure. What the multiple predicts here is *how much*
you win by, not whether you win, because essentially everyone won.

**Track 8 later overturned the general form of this claim.** Once the rent
record was extended back to 2006, the same rule showed a 56-point win-rate gap
for buyers at the 2006 peak. "Ranks but does not decide" was an artifact of only
ever testing rising markets. See track 8.

### The number that matters most

| Purchase date | Rate | Held | Owner won |
|---|---|---|---|
| 2015-06 | 3.98% | 113 mo | **97.9%** |
| 2017-06 | 3.90% | 89 mo | 96.9% |
| 2019-06 | 3.80% | 65 mo | 96.4% |
| 2021-06 | 2.98% | 41 mo | 82.9% |
| 2022-06 | 5.52% | 29 mo | **14.9%** |

The 2015 result is a description of a regime, not a law of housing. Note that the
rank correlation stays near -0.6 to -0.7 in every cohort including 2022: the
*ranking* content of the multiple is stable even when the *level* of outcomes
inverts completely. That is the honest form of the finding.

### Sensitivity

Rho stays below -0.53 under every assumption tested (10% down, all cash, 5% or 9%
investment return, 2% maintenance, 3% selling cost, 24% interest deduction). The
win rate is more fragile: an all-cash purchase drops it to 92.4%, because the
renter's counterfactual portfolio is then far larger.

---

## Track 3: stretch and mean reversion

**Scope change.** The original question was price-to-income. No metro income
series was reachable. The one candidate repository advertising Census ACS income
fills the column with a value its own code labels a demo fallback; building
price-to-income on that would be fabrication. Replaced with deviation from a
metro's own **expanding-window** log-linear real price trend, plus a
price-to-rent version reported as suggestive only.

**The substitute does not stand in for what it replaced.** A single ACS income
cross-section later turned out to be reachable, which made the substitution
checkable rather than merely declared. Across 335 metros at end-2019, the
trend-stretch measure correlates with price-to-income at **rho = 0.18**
(p = 0.0008). The p-value is small because n is large, not because the measures
agree: they rank metros nearly independently.

So track 3's result is evidence about *deviation from a metro's own price
trend* and is **not** evidence about whether metros expensive relative to local
incomes mean-revert. That original question remains unanswered here, and one
income snapshot cannot answer it, because testing whether a stretched ratio
predicts future growth requires the ratio to vary over time.

**The methodological point.** Fitting the trend on the full sample and then
testing whether deviations predict returns guarantees mean reversion by
construction, because the trend line is defined to pass through the middle of the
data being predicted. Every value here uses only data available at that
observation's own date.

<!-- table:track3_horizons -->
| Horizon | Beta per log point | 95% CI | R² | n |
|---|---|---|---|---|
| 3 years | +0.0377 | [+0.020, +0.061] | 0.015 | 45,249 |
| 5 years | +0.0056 | [-0.014, +0.026] | 0.000 | 36,246 |
| 10 years | -0.0605 | [-0.073, -0.047] | 0.096 | 16,404 |
<!-- endtable -->

**Reversion at 10 years is robust. The 3-year momentum is not.** A metro 20%
above its own trend grew about 1.2pp/yr slower over the following decade, and
that holds under every attack in track 7. The apparent 3-year momentum does not:
it roughly halves and its interval crosses zero once the sample is restricted to
metros present throughout the panel. See "the momentum result is a composition
artifact" below.

<!-- table:track3_horizons -->
| Horizon | Beta per log point | 95% CI | R² | n |
|---|---|---|---|---|
| 3 years | +0.0377 | [+0.020, +0.061] | 0.015 | 45,249 |
| 5 years | +0.0056 | [-0.014, +0.026] | 0.000 | 36,246 |
| 10 years | -0.0605 | [-0.073, -0.047] | 0.096 | 16,404 |
<!-- endtable -->

**This explains almost nothing.** R² is 1.5% at the horizon where the folk claim
is loudest. "Priced out" is not a useless signal, it is a signal that moves
expected returns by fractions of a percentage point against a residual dozens of
times larger.

### The 3-year momentum result is a composition artifact

Zillow's metro coverage doubles across the sample, from 444 metros with a price
in 2000 to 894 by 2016. Because track 3 requires ten years of history before it
will use an observation, a metro that entered in 2008 contributes only to later
years, so the share of observations from late entrants climbs from **0% in 2009
to 31% in 2021**. Sample composition and calendar era are mechanically entangled.

Restricting to metros present from the start:

| Horizon | All metros | Balanced panel | Survives |
|---|---|---|---|
| 3 years | +0.038 [+0.020, +0.061] | **+0.020 [-0.000, +0.042]** | no |
| 5 years | +0.006 | -0.009 | yes (null either way) |
| 10 years | -0.061 [-0.074, -0.048] | **-0.064 [-0.076, -0.052]** | yes |

Splitting further separates entry timing from metro size, which are correlated:

| Subgroup | 3-year beta | n |
|---|---|---|
| Late entrants | **+0.141** | 8,252 |
| Early entrants | **+0.020** | 36,997 |
| Small metros (rank > 200) | +0.066 | 19,421 |
| Large metros (rank <= 200) | +0.023 | 25,828 |
| Early **and** small | +0.043 | 14,132 |

The entry-timing gap is **0.122** against a size gap of 0.043, so it is not
simply that small metros behave differently. Late-entering metros show seven
times the momentum of metros observed throughout.

**Does this overturn attack 1's "era, not measurement" verdict? Partly, and it
was worth checking.** That attack restricted to the 15 Case-Shiller metros, all
of which are early entrants, so it removed late entrants and the era at the same
time and could not separate them. Re-running the era split on a balanced panel
settles it:

| Window | All metros | Balanced panel |
|---|---|---|
| 2010-2014 | -0.051 | -0.056 |
| 2015-2021 | +0.105 | **+0.088** |
| Pooled | +0.038 | **+0.020** |

The era sign flip is real and survives balancing, so attack 1's verdict stands.
But composition amplifies the post-2015 coefficient by about 20%, and it is what
pushes the pooled estimate from indistinguishable-from-zero to apparently
positive. Both effects are present; neither alone explains the headline.

### Two traps, both caught

**Naive standard errors are wrong by 3 to 8x.** 45,000 rows are not 45,000
independent facts: metros move together and overlapping forward windows share
most of their outcome. Month-block bootstrap inference is reported throughout;
the naive figure is reported beside it purely to show the size of the error.

**Sigma-scaling contaminates the measure with sample age.** The initial
implementation divided the trend gap by the fit's residual sigma. Residual sigma
from a short expanding window is small, which inflates early-sample values.
Measured by `corr(|measure|, months_of_history)`, the sigma-scaled version is
**1.81x more contaminated** than the raw log gap (-0.382 vs -0.211): a
substantial part of what it reports is how young the regression is, not how
stretched the market is. Headline regressions use the raw log gap.

Worth recording how this was nearly missed. The first diagnostic tried was a
dispersion ratio (early-sample sd over late-sample sd), which gives 1.51 for the
sigma measure and 1.49 for the raw one. That is no separation at all, but it
*looked* like confirmation because 1.51 is above the threshold that had been
picked. The test now pins both the discriminating statistic and the fact that the
dispersion ratio does not discriminate, so the discarded diagnostic cannot be
re-derived later and mistaken for evidence.

---

## Track 4: does supply respond to demand?

**Scope change.** Metro rental vacancy was not reachable. Replaced with permits
per capita from the Census Building Permits Survey, which is the supply variable
vacancy was proxying for.

209 metros, 2015-2023, metro and year fixed effects, metro-block bootstrap.

**A 1pp increase in last year's price growth predicts 0.74% more permits per
capita**, across 280 metros. This one is robust to panel composition: on the 244
metros observed in every year it rises to 0.86 and stays clearly positive. Split
by realized building
intensity, elastic metros respond over three times as strongly as constrained
ones (+1.13 versus +0.31), and only the elastic group is distinguishable from
zero. Within-R² is small: prices are a detectable but minor part of what drives
building.

### Five coverage bugs, all silent, all found by asking who was missing

This track originally ran on 209 metros because it inner-joined a Census
population extract that turns out to carry only 275 of the roughly 390 MSAs,
silently omitting **San Diego, Tampa, Austin, Richmond and Honolulu** among
others: 14% of the largest metros. The omission was noticed only when a
per-metro brief for Austin came back with an empty supply section.

Four more surfaced once the question was asked systematically rather than one
blank cell at a time.

**Pre-2013 CBSA numbering in the county map.** HUD's 2015 FMR file uses the old
OMB numbering while Census permits use the current one, so metros renumbered in
2013 failed to join at all. That silently removed **Los Angeles, the second
largest metro in the panel**, along with Cleveland and Honolulu, from every
wage-based result. Fixing it moved the affordability peak from 2005 to 2006.

**The same bug again in the FMR rollup.** Fixing the county map left `fmr_metro`
untouched, so Los Angeles was still absent from the FMR-extended rent series and
therefore from every crash cohort in track 8. One bug, two locations, and fixing
the first made the second harder to see.

**Permit vintages change numbering mid-series.** Cleveland is CBSA 17460 through
2023 and 17410 in 2024. The crosswalk picked up the 2024 code, so the annual join
matched exactly one year and Cleveland dropped out of tracks 4 and 5 entirely.

**Census renames metros mid-series.** Honolulu became Urban Honolulu in 2014. The
crosswalk matched a single title per CBSA and so lost whichever metros Zillow
labels by the other one. It now matches against every title a CBSA has carried.

**A fixed splice month excluded late-starting rent series.** The FMR-to-ZORI
splice anchored every metro at 2015-01, but ZORI begins at different dates:
Springfield in 2015-02, Syracuse in 2016-01. Anchoring each metro at its own
first ZORI month recovered 12 metros; those whose rent record begins after FMR
ends are now excluded explicitly rather than by an unnoticed inner join.

### The audit that now prevents the next one

`src/vintagerisk/coverage.py` asks, for every analysis frame, which of the
largest metros are absent and why, attributing each absence to a cause:
`no_price_upstream` (Zillow publishes no ZHVI for Dayton or Poughkeepsie at all),
`no_rent_upstream`, `insufficient_history`, `failed_cbsa_join`, or
`unexplained`. The last two are always bugs. It runs in the build, is written
into the track 1 results, and a test asserts that no analysis drops a large metro
without an explanation.

This is the guard the test suite lacked. Every bug above passed the full suite,
because the tests checked what was present and a frame with Los Angeles quietly
missing looks exactly like a frame without it.

It was not innocuous. Falling back to QCEW covered employment as the denominator
where population is missing **recovers 71 metros** and moves the elasticity from
0.815 down to **0.718**, a 13% overstatement in the previously published figure.
Because a time-invariant denominator is absorbed by the metro fixed effects
anyway, this is purely a sample-coverage fix rather than a change of measure.

The grouping is labelled by what it measures (realized building intensity) rather
than by what it stands in for. A metro can permit little because it is legally
constrained, out of land, or unwanted. No zoning dataset was reachable to
separate those.

---

## Track 5: does building slow rents down?

**Scope change.** Permit-approval timing lives on city open-data portals, all
blocked, no mirrors found. Timing is dropped rather than proxied; what remains is
the question timing was evidence for.

**No detectable effect.** Regressing 3-year forward rent growth on lagged log
permits per capita, controlling for lagged price growth:

| Specification | Permits coefficient | 95% CI |
|---|---|---|
| No demand control | -0.0028 | [-0.008, +0.005] |
| With demand control | **-0.0032** | [-0.010, +0.004] |

Within-R² of 0.5%. The confounding correction is tiny (-0.0004), which is itself
informative: at annual frequency over 2015-2020, permits and lagged price growth
are less entangled than the standard story assumes.

This is a null result on a short window, not evidence that supply does not
matter.

**And the null is not robust.** Restricted to the 175 metros observed in every
year, the permit coefficient becomes **-0.0072 with a 95% interval of
[-0.0130, -0.0013]**, which excludes zero. Building more does predict slower
subsequent rent growth once the panel is balanced; the effect is small but
detectable.

This is the mirror image of what happened to track 3. There, balancing the panel
destroyed an apparently positive finding. Here it creates one out of an apparent
null. The honest reading of track 5 is "not detectable in the full sample", not
"evidence of no effect".

**Neither track 4 nor track 5 identifies a causal effect.** Permits and rents are
jointly determined by demand shocks the panel does not observe.

---

## Track 10: the price-to-income test, finally run, and it is a null

Track 3 could not build price-to-income and substituted trend deviation. The ACS
cross-section later showed the substitute ranks metros at rho = 0.18 against the
real thing, so the original question stayed open. BLS QCEW closes it: county
average annual pay rolled up to CBSA gives local income varying across metro
**and** year, 2000-2021, 272 metros.

**Headline, expanding-window (nothing sees its own future):**

<!-- table:track10_headline -->
| Horizon | Beta per log point | 95% CI | R² | n |
|---|---|---|---|---|
| 3 years | -0.1529 | [-0.170, -0.135] | 0.129 | 3,401 |
| 5 years | -0.2172 | [-0.231, -0.203] | 0.375 | 2,855 |
<!-- endtable -->

Reversion is real: a metro 10% above its own price-to-wage norm grows about
1.5pp/yr slower over three years. But three checks decide what this is worth.

### The wage denominator does essentially nothing

Replacing price-to-wage with the **log real price alone** gives -0.133 and -0.203
with R² of 0.109 and 0.353, against -0.154 and -0.220 with R² 0.129 and 0.378.
**Local pay is worth about 0.02 of R².**

So after chasing this series across three rounds and 22 pinned vintages, the
answer to "does being expensive relative to local incomes predict reversion" is:
what predicts reversion is being expensive relative to **your own past prices**,
and the income part adds almost nothing. The folk claim is about the wrong ratio.
That is the result, not a disappointment in it.

### Only a growth-rate objection could overturn this

The headline uses a deviation from each metro's own expanding mean, and that
construction removes any metro-specific constant exactly. So every objection of
the form "QCEW has the wrong income level for this metro" is provably incapable
of changing the result. Rescaling every metro's wage by its own random factor
between 0.5x and 2x moves the 5-year coefficient by **0.0**, to machine
precision, while imposing a metro-specific growth drift of plus or minus 2pp a
year moves it by 0.028.

That narrows what a better income series would have to be. Not a better level: a
denominator whose *growth rate* differs from QCEW's differently in different
metros. Mean-versus-median wage growth is exactly such a difference, so the null
is not safe, but the search should be aimed at growth rather than levels.

### Full-sample fixed effects were letting the future define the past

The first version of this track used metro fixed effects estimated over the whole
panel, which lets years after *t* decide what counted as normal at *t*. That is
precisely the error track 3 avoided with expanding windows, and it inflated the
3-year coefficient by **54%** and the R² from 0.129 to 0.333. The headline uses
expanding windows; the inflated version is reported beside it as the size of the
error.

### Two data traps, handled

**The 2021 QCEW vintage upstream is the file concatenated with itself**, with a
header row embedded mid-file. That made pandas type every column as strings, so
an integer filter silently dropped the entire year; deduplicating then doubled
national employment when the string bug was fixed. Both are now guarded, and a
test asserts no year-on-year employment cliff above 1.2x.

**2020 was not a wage boom.** Median metro average pay rose 7.2% while covered
employment fell 5.3%, because the jobs that vanished were disproportionately
low-wage. Across metros, wage growth and employment growth correlate -0.10 in
2020 against +0.24 in normal years: composition, not raises. Results are also
reported excluding 2020-2021.

### What the denominator actually is

QCEW average annual pay per covered **worker**: a mean not a median, per worker
not per household, excluding the self-employed. Since wage growth has been
top-heavy, it very likely grows faster than the median household's income, so the
ratio understates how stretched housing became for the typical household. It is
called price-to-**wage** everywhere for that reason.

---

## What the ACS cross-section did and did not unblock

The ROADMAP listed metro income as the highest-value missing series. One ACS
5-year cross-section (vintage ~2019, 373 metros) proved reachable. It settled one
question and left the other open.

**Settled:** track 3's substitute measure is not a stand-in for price-to-income
(rho = 0.18, above). That bounds what track 3 can be cited for.

**Also useful:** ACS median gross rent is a third independent rent series. It
ranks metros like ZORI (rho = 0.89) and sits at 0.99 of ZORI in 2019, which is
both a check on ZORI and how the ACS vintage was dated. The two are not the same
construct, since ACS gross rent includes utilities and covers sitting tenants
while ZORI is asking rent, so the level agreement is partly coincidence.

**Still open:** the original price-to-income mean-reversion test needs income
over *time*, and one snapshot has no time variation. It also cannot validate
track 8's FMR growth assumption, which needs two rent series overlapping across
many years, not one. That assumption remains bounded by stress test rather than
tested.

---

## Track 8: the 15x rule through the 2008 crash

Every rent-dependent result above describes 2015 onward, because ZORI begins
then. HUD Fair Market Rents reach back to 2006, so this track tests the rule in
the period that actually matters: buying into a collapse.

**How the rent series was extended.** FMR is an administrative 40th-percentile
estimate, not market rent. In the single overlapping year it runs at **0.84** of
ZORI, and the gap is metro-specific (New York 0.61, Philadelphia 0.91, p10-p90
spread of 0.28). Splicing FMR levels directly would corrupt exactly the
cross-metro ranking the rule is judged on. So each metro's pre-2015 rent is its
own FMR *path* rescaled to match its own ZORI level at the splice month, leaving
only FMR's growth rate load-bearing. The join is continuous to within 1.6%,
which is one month of implied growth rather than a level break.

**160 metros, 10-year holds, bought at the June of each year:**

<!-- table:track8_cohorts -->
| Cohort | Rate | Median multiple | Median drawdown | Owner won | Below 15x | At or above 15x |
|---|---|---|---|---|---|---|
| 2006-06 | 6.7% | 19.75x | -16.0% | 7.6% | 57.1% | 0.7% |
| 2007-06 | 6.7% | 19.45x | -18.2% | 7.6% | 54.5% | 0.7% |
| 2008-06 | 6.3% | 17.64x | -16.3% | 14.1% | 44.7% | 5.3% |
| 2009-06 | 5.4% | 15.57x | -10.4% | 48.8% | 78.5% | 23.1% |
| 2010-06 | 4.7% | 14.83x | -8.7% | 71.8% | 93.2% | 48.8% |
<!-- endtable -->

**The rule earns its reputation in exactly the period where it matters.** A 2006
buyer below 15x won 57% of the time; a 2006 buyer at or above 15x won **0.7%** of
the time, an 80-fold difference. Cheap metros also barely fell (median drawdown
-2.0%) while expensive ones collapsed (-20.3%), and the rank correlation between
multiple and drawdown is -0.74. Rho between multiple and outcome is **-0.92** in
2006 against -0.61 in 2015: the rule's ranking power is strongest when prices
fall, not weakest.

64 of 160 metros spent time with negative owner equity after selling costs.

### The assumption that cannot be tested, bounded instead

FMR growth cannot be validated against market rent growth, because the two series
overlap in one year and nothing else reachable covers the gap. Rather than assert
it is fine, `assumption_stress()` re-runs the 2006 cohort with the pre-2015 rent
path deliberately biased by up to plus or minus 2pp a year:

| FMR growth bias | Owner win rate | Rho |
|---|---|---|
| -2pp/yr | 6.9% | -0.92 |
| 0 | 8.1% | -0.92 |
| +2pp/yr | 8.8% | -0.93 |

The conclusion does not flip anywhere in that range. The untestable assumption is
not carrying the result.

---

## Track 9: was the affordability collapse a price shock or a rate shock?

"Housing has never been less affordable" is argued with a price chart and
rebutted with a rate chart. Both are claims about the wrong variable. What a
buyer faces is the monthly payment required to finance the median home, and that
moves with both at once.

The change between two dates does not split additively on its own, so this is an
exact Shapley decomposition: average the two orderings (price first, then rate
first), which splits the interaction evenly. A one-sided decomposition would let
the analyst choose the answer by choosing an order.

**195 metros, 20% down, 30-year fixed, median payment change per episode:**

<!-- table:track9_episodes -->
| Episode | Payment change | Price effect | Rate effect | Price share | Rate dominates |
|---|---|---|---|---|---|
| Bubble 2003-2006 | 46% | +$157 | +$127 | 59% | 66 / 174 |
| Crash 2006-2011 | -31% | -$91 | -$187 | 36% | 121 / 184 |
| ZIRP 2011-2021 | 40% | +$362 | -$138 | 157% | 3 / 195 |
| Tightening 2021-2023 | 79% | +$176 | +$504 | 26% | 195 / 195 |
| Full 2003-2023 | 153% | +$823 | +$176 | 82% | 0 / 174 |
<!-- endtable -->

**Both popular claims are right about different periods.** Over twenty years the
payment rise is 82% a price story. But the 2021-2023 collapse in affordability is
overwhelmingly a rate story, and uniquely so: **the rate effect exceeded the
price effect in every one of the 195 metros**, which no other episode in the
sample comes close to.

**The 2010s look different once you price the mortgage.** Falling rates offset
$138 a month of a $362 price effect, so the price share exceeds 100%. A decade
widely described as a runaway price boom delivered a payment increase about a
third smaller than the price increase implies. That offset is also why the
tightening hurt so much: it removed a subsidy buyers had come to treat as
permanent.

**Payments and prices do not peak together.** In the bubble era prices peaked in
2006-12 but the required payment peaked in 2007-07, seven months later, because
rates kept climbing after prices turned. A price index and an affordability
measure genuinely tell different stories about when the top was.

**Dispersion.** In the 2021-2023 tightening the rate share is tight across metros
(p10-p90 of 0.65 to 0.85), as a national shock should be, but the total payment
change is not (+66% to +94%). Naples rose 124% and Boise 50%. "It was a rate
shock" is true and still hides a two-fold spread.

### With a real denominator: three factors, and wages are the third

The tables above are the *numerator*. This track originally stopped there and
refused the payment-to-income version, because no metro income series was
reachable. QCEW closed that gap, so the ratio is now computed properly with local
pay varying by metro and year, and the decomposition becomes three-way: prices,
rates, and wages, split by an exact Shapley value across all six orderings.

Median annual payment as a share of average annual wage:

<!-- table:track9_ratio -->
| Window | Ratio start | Ratio end | Price | Rate | Wage |
|---|---|---|---|---|---|
| 2003-2006 | 0.246 | 0.298 | 0.051 | 0.008 | -0.030 |
| 2006-2011 | 0.291 | 0.158 | -0.032 | -0.055 | -0.024 |
| 2011-2019 | 0.157 | 0.183 | 0.061 | -0.005 | -0.031 |
| 2019-2021 | 0.183 | 0.188 | 0.041 | -0.015 | -0.021 |
| 2003-2021 | 0.246 | 0.190 | 0.142 | -0.077 | -0.118 |
<!-- endtable -->

**Wages are not a footnote.** Over 2003-2021 prices pushed the ratio up 0.139 and
wages pushed it down 0.118, with falling rates contributing another -0.077. Net,
the ratio **fell** from 0.246 to 0.190. A period universally described as an
affordability collapse was, on this measure and through 2021, a period in which
pay and rates together more than absorbed the price rise.

**Payment-to-wage peaked in 2006 and 2021 was far below it**, at 0.188 against
0.291. Within the 2003-2021 window where wages exist, the payment and the ratio
peak in the *same* year: dividing by pay changes the level of the burden a great
deal and the timing of its peak not at all.

That last point is a correction. An earlier version of this section claimed the
ratio moved the peak by sixteen years, which came from comparing the annual ratio
(ending 2021 with QCEW) against the monthly payment series (running to 2023). Two
different windows, so the comparison was meaningless. On the shared window they
agree, and the interesting question is entirely about what happened after 2021.

### The caveat that keeps that from being a soundbite

QCEW ends in 2021, immediately before the largest payment shock in the sample.
"2005 was less affordable than 2021" is true; the sentence a reader hears is "less
affordable than today", and 2021 is not today. Rather than assert where 2023
lands, `post_2021_bracket()` solves for the wage growth that would put 2023 level
with the 2006 peak: **5.7% a year over 2021-2023**. At zero wage growth the 2023
ratio is 0.323, well above the peak of 0.289. So the 2006-was-worse reading
survives only under wage growth at the very top of the plausible range, and
probably does not survive at all.

### What this track still does not claim

The denominator is average pay per covered **worker**: a mean, not a median, and
per worker rather than per household. It understates the burden on a typical
household, and it is named payment-to-wage everywhere for that reason.

---

## Track 4 revisited: the supply proxy carries no zoning information

Track 4 grouped metros by permits per capita and labelled the grouping a proxy
for supply elasticity, flagging that it could not separate "cannot build" from
"nobody wants to build here." The Wharton Residential Land Use Regulatory Index
turned out to be reachable, so that flag is now a measurement.

**Spearman correlation between WRLURI and mean permits per capita: 0.042
(p = 0.77), across 52 metros.** Tercile agreement is 26.9%, below the 33%
you would get by assigning groups at random. (On the pre-fix 49-metro sample this
was -0.008; recovering the omitted metros moved it a little and changed nothing
about the conclusion, which is the useful thing to know about it.)

The proxy carries no information about regulatory restrictiveness. Track 4's
four-fold elasticity contrast is a real difference between metros that build a
lot and metros that do not, and it is **not** a finding about zoning. The
WRLURI-based split, on 49 metros, cannot distinguish any group's elasticity from
zero.

WRLURI's own ordering has strong face validity (San Francisco, Providence, New
York and Seattle most restrictive; Wooster, Dayton and Kalamazoo least), so the
null is about the proxy, not about the index.

---

## Track 6: homeownership returns vs 60/40

185 metros, June 2015 to October 2024 (9.4 years), against a monthly-rebalanced
60/40 US equity/10-year Treasury benchmark from Shiller's series.

| | Annualized |
|---|---|
| 60/40 benchmark | **9.8%** |
| Median unlevered housing (appreciation + net rental yield) | **10.9%** |
| Median levered owner equity (20% down) | **18.8%** |
| Metros beating 60/40 unlevered | 72.4% |
| Metros beating 60/40 levered | 98.4% |
| P10 to P90, levered | 15.3% to 21.7% |

**The asset was ordinary; the leverage was not.** Unlevered housing beat a 60/40
portfolio by 1.1pp a year in one of the best housing decades on record. The 18.8%
figure people cite as proof that housing is a great investment is a five-to-one
levered bet on a single undiversifiable metro, and it works in both directions.

**And even the 1.1pp is cohort-specific.** Recomputed for a 2019 buyer, unlevered
housing *lost* to 60/40 by 0.4pp; for a 2022 buyer it lost by 10.1pp, with only
0.5% of metros beating the benchmark and one metro underwater at exit after
selling costs. See the synthesis section.

Spread matters: Boise returned 24.2% and Lafayette, LA returned 4.0%. You do not
buy the national housing market.

### The volatility number is not usable, and is pinned so it stays that way

Median measured unlevered housing volatility is **1.8%** against 8.4% for 60/40.
That would imply housing is four times less risky than a balanced portfolio,
which is false. ZHVI is a *smoothed* index of a *model's* output, not a series of
transaction prices, and smoothing suppresses measured volatility. Any
risk-adjusted ratio computed from it is an upper bound on housing's true
performance, not an estimate of it. `test_t6_measured_housing_volatility_is_implausibly_low`
pins the number specifically so it cannot be quietly promoted into a Sharpe
ratio.

---

## Track 7: falsification

Five attacks on tracks 2, 3, and 6. One found something real.

### 1. Independent price series: a sign reversal, diagnosed

Re-running track 3 on Case-Shiller instead of Zillow **reverses the sign** at 3
and 5 years:

| Horizon | Zillow | Case-Shiller | Same sign |
|---|---|---|---|
| 3y | +0.038 | -0.068 | no |
| 5y | +0.006 | -0.093 | no |
| 10y | -0.061 | -0.019 | yes |

Two things differ at once: metro coverage (376 vs 15) and era (2010-2021 vs
1997-2015). Matching both series to the same 15 metros over the same overlapping
window, **the signs agree**: Zillow -0.061 and Case-Shiller -0.118 at 3 years.

Decomposing which change matters:

| Specification | 3-year beta | n |
|---|---|---|
| All metros, full window | **+0.038** | 45,249 |
| Shared 15 metros, full window | +0.035 | 2,145 |
| All metros, 2010-2014 only | **-0.051** | 17,012 |
| Shared 15 metros, 2010-2014 | -0.061 | 915 |

**Era effect 0.089, metro-set effect 0.003.** Restricting the metro set changes
nothing; restricting the era flips the sign. The 3-year momentum finding is a
property of the post-2015 period, not a property of housing. It is reported as a
window-specific result throughout, which it would not have been without this
attack.

### 2. Independent price cut

Track 2 on the single-family-only ZHVI/ZORI files from a different mirror at a
different vintage: rho -0.538 vs -0.607, win rate 100% vs 98.4%. Reproduces.

### 3. Placebo

Shuffling stretch within year: placebo mean -0.0002, sd 0.0016, against a real
beta of 0.0377. The real coefficient is **23.7 sigma** above placebo noise. The
fixed-effects structure is not manufacturing the result.

### 4b. Panel composition

Covered in full under track 3 above. Ten-year reversion survives a balanced
panel; three-year momentum does not, and the fragility is driven by entry timing
rather than metro size.

### 6. Panel composition

Covered in full under track 3 above. Ten-year reversion survives a balanced
panel; three-year momentum does not, and the fragility is driven by entry timing
rather than metro size.

### 4. Alternative block structure

Re-clustering track 3 by metro instead of by calendar month leaves all three
verdicts unchanged (3-year CI [+0.021, +0.055] vs [+0.017, +0.056]).

### 5. Effective sample size

| Horizon | Regression rows | Independent metro-windows | Overstatement |
|---|---|---|---|
| 3y | 45,249 | 1,128 | **40x** |
| 5y | 36,246 | **373** | **97x** |
| 10y | 16,404 | 302 | 54x |

The 5-year result rests on roughly 373 genuinely non-overlapping windows, and
because metros are themselves correlated, even that is generous. This is the
number that should govern how much anyone believes track 3.

---

## Track 11: does anything here hold outside the US, or outside 2000-2024?

Every result above rests on a panel that begins in 2000. Twenty-five years
contains one boom, one bust, and one boom, so the question of whether these are
facts about housing or facts about one country in one quarter century cannot be
answered from inside the data. The Jorda-Schularick-Taylor Macrohistory Database
supplies 16 countries with rental yields from 1870 to 2015.

### Ten-year reversion replicates, and then does not

| Blocking | Horizon | Beta | 95% CI | R² |
|---|---|---|---|---|
| Country | 5 years | -0.023 | [-0.064, +0.003] | 0.015 |
| Country | 10 years | **-0.021** | **[-0.047, -0.002]** | 0.027 |
| Year | 10 years | **-0.021** | **[-0.039, -0.005]** | 0.027 |

The pattern matches the US: nothing at five years, reversion at ten, significant
under either blocking choice. On its face the one finding that survived every US
attack survives internationally too.

**Then split by era, which the US panel cannot do:**

| Era | Beta | 95% CI | n |
|---|---|---|---|
| Pre-1950 | **-0.078** | [-0.113, -0.044] | 598 |
| Post-1950 | +0.012 | [-0.023, +0.040] | 815 |
| Post-1970 | +0.002 | [-0.026, +0.022] | 553 |

**The international ten-year reversion is entirely a pre-1950 phenomenon.** In
the post-war period there is no detectable reversion at all, and this is not a
power problem: the post-1950 sample is *larger* (815 observations against 598)
and its interval is tight around zero.

That is a serious qualification of this repo's most robust result. The US
finding is estimated on post-2009 start dates, squarely inside the era where
international data shows nothing. Two readings are available and the data here
cannot separate them: either the US 2009-2024 window happens to contain reversion
that the post-war world generally does not, or the US estimate is picking up
something specific to the recovery from one unusually deep bust. Neither is
comfortable, and the honest summary is that the surviving finding survives
everything except being asked to hold in the era it was measured in, somewhere
else.

### The 15x rule is nearly extinct

Across 16 countries and 145 years the median price-to-rent multiple is **20.3**,
with a p10-p90 of 12.3 to 32.3. It has drifted upward for a century: 13.8 in the
1870s, 19.4 in the 1950s, 28.3 in the 2010s.

The consequence for the folk rule is stark. **30.7% of country-years before 1950
sat below 15x. Since 2000, 0.4% do.** A rule quoted as though 15 were a natural
constant has become a threshold that essentially no developed housing market
meets any more. Denmark, Sweden and Norway are the cheapest on this measure
historically; Italy, Portugal and the UK the dearest.

### What this track cannot do

Annual national indices, not monthly metro ones, so all the cross-metro variation
this repo is otherwise about is averaged away. Wartime years are interpolated in
several countries and index methodology differs across sources and eras. It tests
direction, not magnitude. Agreement across 145 years and 16 countries is worth
more than agreement across 24 years and one; disagreement, as found here, is
worth taking seriously rather than explaining away.

**Licensing note.** JST is CC BY-NC-SA 4.0, non-commercial and share-alike,
unlike every other source here. It is fetched at runtime, never redistributed,
and deliberately excluded from `scripts/export_data.py`.

## Disconnected levers

Four bugs in this repo were parameters that appeared connected and were not, and
every one of them reported success. The pattern is worth naming because a
disconnected lever is indistinguishable from a robust result: "changing this
setting does not move the answer" is exactly what a broken wire looks like.

- A crosswalk keyed on a metro's earliest title, so renamed metros never joined.
- A default argument bound at import, so a specification curve reported zero
  sensitivity to a setting it never varied.
- A regex whose empty match deleted three sections of this document.
- `BuyRentAssumptions.rent_growth_from_data`: declared, never read, and implying
  an alternative behaviour that did not exist.
- Track 6's carrying cost, a module constant maintained in parallel with the
  assumptions it was meant to share. Overriding maintenance moved the levered
  return and left the unlevered one exactly unchanged, so two numbers printed
  side by side answered different questions.

The last two were found by writing `src/vintagerisk/levers.py`, which
perturbs every documented parameter and asserts the output moves. Anything inert
must be listed with a reason, and an exemption that stops being true is itself
reported, because a wrong exemption hides a regression behind an approved label.
Fifteen parameters are audited and all fifteen are connected.

The track 6 bug corrupted no published number: the default assumptions produce a
carrying cost of exactly 0.026, which is what the constant said. It was latent
rather than harmless, though, since every sensitivity analysis that varied
carrying costs would have been silently wrong.

## Estimator core

Tracks 3, 4, 5 and the synthesis originally carried three near-duplicate
implementations of fixed-effect absorption and block bootstrapping. They now
share `src/vintagerisk/panelmath.py`, which fixed one real correctness risk
and made better inference affordable.

**The absorption did not check convergence.** It ran alternating projections a
fixed twelve times. On this panel twelve is enough, and the point estimates were
correct. But convergence speed depends on how well connected the panel's
unit-time graph is: a deliberately weakly-connected test panel, two clusters
joined by a single observation, needs **194 iterations** to reach the same
tolerance the real panel reaches in **9**. A bootstrap draw that isolated a
cluster would have been silently half-absorbed and estimated the wrong thing
while looking perfectly healthy. `demean_two_way` now iterates to tolerance and
raises if it cannot get there.

**The bootstrap rebuilt pandas objects inside the resampling loop**, at roughly
0.17s per draw. On integer code arrays it costs about 0.0013s, so draws went from
200 to 2000 while tracks 4 and 5 dropped from 115s to 17s and the synthesis from
126s to 23s. That matters for more than speed: at 200 draws the 2.5% percentile
rests on a handful of order statistics, and the interval moved visibly between
seeds. The point estimates are unchanged to 3e-16.

**Bootstrap draws now re-absorb the fixed effects.** Absorbing once on the full
sample and then resampling treats the estimated effects as known. Track 3's
intervals widen about 2% under the correct treatment and no verdict changes,
which `year_absorption_sensitivity()` records.

Every replacement is tested against the naive implementation it replaced rather
than against itself, and `regular_panel()` was verified bit-identical across
218,228 rows after vectorisation.

---

## Assumptions, declared

**Tax treatment**: no mortgage interest deduction, no capital gains exclusion, no
rent deduction, in the base case. Post-2017 standard deduction levels make the
interest deduction irrelevant to most buyers, and modelling it properly needs
household income the panel does not have. This biases mildly against owning; a
24% deduction variant is in the sensitivity table and moves the median advantage
from 73.6% to 82.8% of purchase price.

**Carrying costs**: 1.1% property tax, 1.0% maintenance, 0.5% insurance annually,
all of current value. Every one is a named parameter on `BuyRentAssumptions`, not
a literal in the simulation body.

**Transaction costs**: 2% buying, 6% selling.

**Renter's alternative**: 7% nominal, monthly compounded, on the down payment
plus closing costs plus any month the owner's outlay exceeded the rent.

**Population**: held at the 2020 Census vintage for all years, because reachable
estimates cover only 2020-2024. Metro fixed effects absorb the denominator; it
matters only for the cross-sectional grouping in track 4.

## What would change these conclusions

- **Metro income data** would restore the real price-to-income test and let track
  3 answer the question actually asked.
- **A pre-2015 rent series** would let track 2 test the 15x rule across regimes
  instead of within one.
- **Transaction-level price data** would fix track 6's volatility problem and
  make a real risk-adjusted comparison possible.
- **Permit approval timestamps** would restore track 5's original design.
- **A zoning-strictness dataset** would turn track 4's supply grouping from a
  realized-outcome proxy into a policy variable.
