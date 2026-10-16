# Roadmap

Ordered by how much each would change a current conclusion.

## Would change a finding

**A longer usable panel, for out-of-sample testing.** Track 3's ten-year
reversion is structurally untestable: with usable start years spanning only
2009-2014, no cutoff leaves a valid train/test split. Nothing short of a longer
price history fixes this, and it is now the single largest gap in the repo,
because the ten-year result is the one everything else rests on.

~~**Metro income as a time series.**~~ **DONE (track 10), and it produced a
null.** BLS QCEW county average annual pay, 2000-2021, rolled up to CBSA. The
original mean-reversion test now runs, and the wage denominator turns out to add
about 0.02 of R-squared over the price level alone. Remaining gap, now stated precisely: the
headline is provably invariant to any metro-specific *level* difference in the
denominator (rescaling each metro's wage by a random 0.5x-2x factor moves the
coefficient by 0.0). Only a denominator whose *growth rate* differs from QCEW's
in a metro-specific way could overturn the null. Mean-versus-median wage growth
is exactly such a difference, so annual ACS or CPS median household income
remains worth finding, but a series that merely fixes levels would be wasted
effort.

~~**A pre-2015 rent series.**~~ **DONE (track 8).** HUD Fair Market Rents
2006-2015 proved reachable and were spliced in growth-only, anchored to each
metro's own ZORI level. This reversed track 2's headline. Remaining gap: FMR
growth cannot be validated against market rent growth (one overlap year), and
the record still does not reach the 1990s. Census ACS gross rent (2005+) would
give a second pre-2015 series and let the FMR growth assumption finally be
tested against something.

**Transaction-level or unsmoothed price data.** Track 6's volatility number is
unusable because ZHVI is smoothed. Real transaction data would make a genuine
risk-adjusted comparison possible, which is the comparison that matters.

## Would extend coverage

**Permit approval timestamps.** Restores track 5's original design (does approval
*friction* constrain building, separately from approval *volume*). City open-data
portals carry these and are unreachable.

~~**A zoning-strictness dataset.**~~ **DONE, and it produced a null.** The
Wharton index (2018 wave) is reachable and covers 55 CBSAs. It correlates
-0.008 (p = 0.96) with permits per capita, so track 4's proxy carries no zoning
information at all. The 49-metro WRLURI sample is too small to estimate
elasticity by zoning group. Remaining need: an earlier WRLURI wave (2006) for
time variation, and broader metro coverage.

**`price_per_sqft` and `inventory`.** Declared in the schema, populated by
nothing. Zillow publishes both. Still the largest unfilled hole in the schema.

## Would strengthen what is here

~~**A wage series reaching past 2021, for track 9.** QCEW stops at 2021, one year
before the largest payment shock in the sample, so the 2023 affordability ratio
is bracketed rather than measured.

**Legacy: a metro wage series, for track 9.**~~ **DONE.** Track 9 now computes a real
payment-to-wage ratio with a three-way Shapley decomposition (price, rate, wage).
It changed the headline: the ratio peaked in 2005, not recently. Remaining gap:
QCEW ends 2021, so the 2022-2023 rate shock is bracketed rather than measured.

**More Case-Shiller metros or a longer ZHVI history.** The era-vs-measurement
decomposition in track 7 rests on a 5-year overlap window and 15 shared metros.

**A second independent rent series.** There is currently no rent-side equivalent
of the Case-Shiller cross-check, so every rent-dependent result rests on one
publisher's methodology.

**International comparison.** The 15x rule is quoted in markets with very
different tax and financing structures. Testing it against UK or Australian data
would separate the rule from the US mortgage deduction and 30-year fixed rate.
