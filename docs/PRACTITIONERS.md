# Who would use each finding, and what they would do differently

One short section per finding. Each names the people whose decisions the result
touches, what they typically assume today, and what the evidence here says they
should change. Numbers are the repo's own, verified against `results/` by
`scripts/check_claims.py`; see [FINDINGS.md](../FINDINGS.md) for the caveats
attached to each.

Nothing here is investment, lending or financial-planning advice. These are
descriptions of where public-data evidence bears on a professional practice.

---

## 1. The outcome lives in the vintage, not the metro

**Finding.** Whether buying beat renting is mostly explained by when you bought.
A 2006 buyer won in 4% of metros and a 2015 buyer in 99%; across every attempt
here, no metro-level signal ordered metros out of sample.

**Mortgage lenders and credit risk teams (vintage analysis).** Credit teams
already cut performance by origination vintage. The housing-side evidence says
the same cut explains collateral outcomes too, and more of them than geography
does. What changes: stress scenarios for a new origination vintage should be
built from the price path of comparable past vintages (peak-of-cycle versus
post-trough) before metro-level adjustments are layered on, and a model that
attributes collateral performance to metro characteristics should be checked for
whether vintage was the omitted variable.

**Financial planners advising on rent versus buy.** The usual worksheet compares
monthly costs at today's prices and an assumed appreciation rate. The evidence
says the assumed appreciation is where almost all of the answer is, and it is
set by a regime the client cannot choose. What changes: present the decision as
a range across historical purchase vintages (the repo's cohort tables give one
per year) rather than as one projected number, and say explicitly that the
client is choosing exposure to a vintage, not a metro's merits.

## 2. The 15x price-to-rent rule earns its keep in falling markets

**Finding.** Buying below 15x annual rent separated winners from losers by 47
points for 2006 buyers (46 on average across the 2006-2010 cohorts) and by 3
points for 2015 buyers. The rule's ranking power is strongest exactly when
prices fall. It protected rather than won: the median 2006 buyer below 15x still
finished 7.5% of the price behind renting, against 63% behind above 15x.

**Single-family-rental operators and REITs (acquisitions).** Acquisition
screens often use gross yield (rent over price) as one input among many and
weight it the same in every market phase. What changes: weight the yield screen
more heavily when the forward price path is the main risk (late-cycle, rising
rates) and less when nearly every market is appreciating, since in those regimes
it barely separates outcomes. Track 12 re-ran these cohorts on a second,
independent rent history and the rule's ranking survived, so the screen is not
an artifact of HUD's rent series.

**Financial planners.** The rule is worth teaching as a downside filter, not as
a predictor of who wins. A client buying above 15x into a falling market is the
case the evidence flags.

## 3. No signal orders metros in advance

**Finding.** Fitting on data available at a past cutoff, price-to-wage reversion
beats a naive forecast of the average but orders metros worse than ignoring it
(cross-sectional R² of -0.67), because the relationship weakened 4.0x between
eras.

**Proptech valuation and AVM teams.** Metro-level mean reversion features are a
common addition to price forecasts. What changes: validate any such feature on a
walk-forward split that scores the cross-sectional ordering separately from the
level, since a feature can improve level accuracy while making metro rankings
worse. Report the two separately in model documentation.

**SFR operators and REITs (market selection).** "Buy where prices are low
relative to history" is the same feature in a different form. What changes: a
market-entry model that leans on it should be backtested with the cutoff
discipline used here before capital is allocated on it.

## 4. Price-to-income adds almost nothing over price alone, with either income measure

**Finding.** In a metro's own history, being expensive relative to local pay
predicts slower growth about as well as being expensive relative to its own past
prices; the income term is worth about 0.02 of R². Track 12 replaced mean pay per
worker with median household income growth after 2009 and the slope moved by
at most 0.003.

**Housing affordability analysts and policy shops.** Price-to-income is the
standard affordability metric and is often read as a valuation signal ("prices
must come back to incomes"). What changes: keep it as an affordability measure,
but stop citing it as evidence that a specific metro will revert. For
forecasting, the income denominator is doing no work that a price-history
benchmark does not already do.

**AVM teams.** An income-normalised price feature is not worth its data cost
over a price-history feature at the metro level; spend that budget elsewhere.

## 5. Long-run reversion is a pre-1950 phenomenon outside the US

**Finding.** Across 16 countries 1870-2015, ten-year reversion is -0.078 before
1950 and +0.012 after. The 15x price-to-rent level, common historically, now
almost never occurs.

**Financial planners and long-horizon allocators.** Arguments that housing
"always reverts" usually lean on long international histories. What changes:
quote the post-1950 evidence, which shows no reversion, when setting long-run
housing return assumptions, and treat the 15x threshold as a number calibrated
to a different era.

## 6. Supply responds to prices; permits per capita is not a zoning measure

**Finding.** Permits respond to lagged price growth with an elasticity of about
0.71 across 281 metros, but permits per capita is uncorrelated with the Wharton
regulatory index (rank correlation 0.04 across 52 CBSAs).

**Housing policy shops and regional planners.** Permits per capita is often used
as shorthand for how restrictive a place is. What changes: use a direct
regulatory measure (WRLURI or a local equivalent) when the question is about
regulation; permits per capita measures building, which responds to demand as
much as to rules.

**Homebuilders (land acquisition).** The elasticity is descriptive, not causal.
Use it as a sanity bound on how much new supply a price run typically draws, not
as a forecast for a particular metro.

## 7. The recent affordability collapse was a rate shock

**Finding.** Over 2003-2023 the required payment rose mostly because of prices
(82% share), but in 2021-2023 the rate effect exceeded the price effect in every
one of 195 metros. Payment-to-wage peaked in 2006, not recently, through 2021.

**Mortgage lenders (product and pricing).** Affordability products designed for
a price problem (larger loans, longer amortisation) do little for a rate
problem. What changes: in a rate-driven squeeze, products that address the rate
(buydowns, assumable or portable structures where permitted) are the relevant
lever, and debt-to-income stress tests should vary the rate path, not only the
price path.

**Affordability analysts.** "Least affordable ever" claims should state the
denominator and the decomposition. On wage-adjusted data through 2021 the 2006
peak was higher, and the 2022-2023 reading is bracketed rather than measured
because metro wage data stop in 2021.

## 8. The leverage, not the asset, beat a 60/40 portfolio

**Finding.** Unlevered metro housing returned 10.9% a year against 9.8% for 60/40
for a 2015 buyer, and lost to it for 2019 and 2022 buyers. Levered owner equity
returned far more, which is the leverage.

**Financial planners.** Comparisons of "home equity returns" with a portfolio
usually compare a levered asset with an unlevered one. What changes: compare
like with like, and present the home purchase as a levered, undiversified bet on
one metro's price path, with a vintage-dependent outcome.

## 9. HUD Fair Market Rent growth reflects rents from about three years earlier

**Finding.** Track 12. Annual FMR growth is essentially uncorrelated with
same-year ACS rent growth across metros and correlates about 0.32 with ACS growth
three years earlier. A permutation placebo puts that far outside chance. Over
2009-2015, FMR also grew about 0.4 points a year slower than ACS rent on average,
with a metro-to-metro spread (standard deviation 1.4 points) that puts 15% of
metros outside +/-2 points a year.

**Public housing agencies and voucher program analysts.** Payment standards are
set from FMR. If FMR growth trails market rent growth by a few years, voucher
holders face the gap in exactly the years rents accelerate. What changes: in
fast-rising metros, analysts setting payment standards within the allowed band
around FMR should check current rent growth from a contemporaneous source before
assuming FMR reflects the market.

**SFR operators with voucher tenants.** Rent ceilings tied to FMR will lag the
market on the way up and on the way down. What changes: underwrite
voucher-tenant revenue against a lagged FMR path rather than assuming it moves
with market rents.

**Researchers and analysts using FMR as a rent series.** FMR is widely used as a
historical metro rent proxy because it is free and long. What changes: shift it
back by about three years before treating it as contemporaneous, or use it only
for growth over long windows where the timing error matters less.

## 10. The data hygiene is reusable

**Finding.** More than ten silent join failures were found and fixed here,
including CBSA codes renumbered between delineations (Los Angeles, Cleveland,
Honolulu, Santa Barbara, North Port and others) and cohort loops that quietly
re-dated a purchase when a metro's record started late.

**Anyone joining metro data across Census, HUD, BLS and Zillow (lenders, REIT
research, policy shops, AVM teams).** What changes: carry an explicit
retired-to-current CBSA map (the one in `src/vintagerisk/ingest.py` is a
starting point), and audit which large metros are absent from every joined
frame rather than only testing what is present. Each bug here passed a full test
suite and was found by asking who was missing.
