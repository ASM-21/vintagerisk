# Where each finding sits in the literature

For each finding: the closest published work, the gap this repo fills, and
where a write-up would fit. Citations are to works whose existence and venue are
well established. Anything not checked against the published record is marked
**[unverified]** and should be confirmed before it is cited anywhere.

This is a map for a reader deciding whether a result is new, not a literature
review. "Gap" means what this repo adds, stated as narrowly as the evidence
allows; several findings here are replications, and they are labelled as such.

---

## 1. Vintage explains most of the buy-vs-rent outcome (tracks 2, 8, synthesis)

**Closest work.**
- Case, K. E. & Shiller, R. J. (1989). The efficiency of the market for
  single-family homes. *American Economic Review* 79(1), 125-137.
- Himmelberg, C., Mayer, C. & Sinai, T. (2005). Assessing high house prices:
  bubbles, fundamentals and misperceptions. *Journal of Economic Perspectives*
  19(4), 67-92. The user-cost framing that any rent-vs-buy comparison inherits.
- Poterba, J. M. (1984). Tax subsidies to owner-occupied housing: an
  asset-market approach. *Quarterly Journal of Economics* 99(4), 729-752.
- Beracha, E. & Johnson, K. H. (2012). Lessons from over 30 years of buy versus
  rent decisions: is the American dream always wise? *Real Estate Economics*
  40(2), 217-247. **[unverified: volume and pages]**
- Demyanyk, Y. & Van Hemert, O. (2011). Understanding the subprime mortgage
  crisis. *Review of Financial Studies* 24(6), 1848-1880. The credit-side use of
  loan vintage as the organising variable.

**Gap.** Rent-vs-buy work typically reports an average outcome or a breakeven
horizon. This repo instead holds the decision rule fixed and moves the purchase
date, then splits what varies by cohort into level statistics (which flip sign
across vintages) and rank statistics (which do not). The decomposition "the rule
ranks, the vintage decides" is the contribution; the simulation itself is
standard.

**Venues.** *Real Estate Economics* (the natural home for buy-vs-rent work and
where the closest prior paper sits); *Journal of Real Estate Finance and
Economics* (fits if framed as vintage risk for lenders).

## 2. The 15x rule discriminates in falling markets, barely in rising ones (track 8, synthesis)

**Closest work.**
- Gallin, J. (2008). The long-run relationship between house prices and rents.
  *Real Estate Economics* 36(4), 635-658.
- Davis, M. A., Lehnert, A. & Martin, R. F. (2008). The rent-price ratio for the
  aggregate stock of owner-occupied housing. *Review of Income and Wealth* 54(2),
  279-284.
- Campbell, S. D., Davis, M. A., Gallin, J. & Martin, R. F. (2009). What moves
  housing markets: a variance decomposition of the rent-price ratio. *Journal of
  Urban Economics* 66(2), 90-102.

**Gap.** The literature tests whether the aggregate price-to-rent ratio predicts
aggregate returns. The folk rule is a cross-sectional screen with a fixed
threshold. Testing the screen itself, by cohort, through the 2006 peak, and
showing its discrimination is regime-dependent (46 points in falling markets
against 13 in rising ones) is not something these papers report.

**Venues.** *Journal of Housing Economics* (short empirical papers on housing
valuation); *Real Estate Economics*.

## 3. No signal orders metros out of sample (holdout)

**Closest work.**
- Case, K. E. & Shiller, R. J. (1990). Forecasting prices and excess returns in
  the housing market. *AREUEA Journal* (now *Real Estate Economics*) 18(3),
  253-273. The in-sample predictability result this is the out-of-sample
  counterpart of.
- Welch, I. & Goyal, A. (2008). A comprehensive look at the empirical
  performance of equity premium prediction. *Review of Financial Studies* 21(4),
  1455-1508. The template: in-sample predictors that fail out of sample.
- Glaeser, E. L. & Nathanson, C. G. (2017). An extrapolative model of house
  price dynamics. *Journal of Financial Economics* 126(1), 147-170.

**Gap.** Housing predictability is usually shown in sample or as an aggregate
forecast. Separating level skill from cross-sectional ordering skill, and
showing the first succeeds while the second has an R² of -0.67 because the
within-year slope decays 4.0x between eras, is the Welch-Goyal exercise done for
metro selection. That framing does not appear in the housing papers above.

**Venues.** *Journal of Real Estate Finance and Economics* (forecasting and
pricing); *Real Estate Economics*.

## 4. Price-to-income reversion is price-level reversion; the income term adds ~0.02 of R² (tracks 10, 12)

**Closest work.**
- Gallin, J. (2006). The long-run relationship between house prices and income:
  evidence from local housing markets. *Real Estate Economics* 34(3), 417-438.
- Capozza, D. R., Hendershott, P. H., Mack, C. & Mayer, C. J. (2002).
  Determinants of real house price dynamics. NBER Working Paper 9262.
  **[unverified: whether a journal version exists and where]**
- Quigley, J. M. & Raphael, S. (2004). Is housing unaffordable? Why isn't it
  more affordable? *Journal of Economic Perspectives* 18(1), 191-214.

**Gap.** Gallin found little cointegration between local prices and incomes;
this repo reaches a compatible conclusion by a different route (expanding-window
deviations, a price-only control, and a proof that metro-specific denominator
levels cannot matter). Track 12 then closes the one objection left open: swapping
mean pay per worker for median household income growth after 2009 moves the
slope by at most 0.003, and with median income the ratio's R² gain over price
alone is 0.012 at three years and negative at five. A permutation check shows the
swap was a live test (scrambled income paths move the slope ten times more). The contribution is the falsification design, not the null itself.

**Venues.** *Regional Science and Urban Economics* (metro panels, measurement of
local income); *Journal of Housing Economics*.

## 5. Ten-year reversion is a pre-1950 phenomenon internationally (track 11)

**Closest work.**
- Knoll, K., Schularick, M. & Steger, T. (2017). No price like home: global house
  prices, 1870-2012. *American Economic Review* 107(2), 331-353.
- Jordà, Ò., Knoll, K., Kuvshinov, D., Schularick, M. & Taylor, A. M. (2019). The
  rate of return on everything, 1870-2015. *Quarterly Journal of Economics*
  134(3), 1225-1298.
- Jordà, Ò., Schularick, M. & Taylor, A. M. (2017). Macrofinancial history and
  the new business cycle facts. *NBER Macroeconomics Annual* 31, 213-263. The
  database citation.

**Gap.** This is a replication using their data, and it should be presented as
one. The narrow addition is the split by era: reversion of -0.078 before 1950
and +0.012 after, which says the long-run US-style reversion claim leans on a
regime that ended.

**Venues.** Better as a section of a larger paper than a standalone submission.

## 6. Supply responds to prices; the permits proxy carries no zoning information (tracks 4, 5)

**Closest work.**
- Saiz, A. (2010). The geographic determinants of housing supply. *Quarterly
  Journal of Economics* 125(3), 1253-1296.
- Glaeser, E. L., Gyourko, J. & Saiz, A. (2008). Housing supply and housing
  bubbles. *Journal of Urban Economics* 64(2), 198-217.
- Gyourko, J., Hartley, J. & Krimmel, J. (2021). The local residential land use
  regulatory environment across U.S. housing markets: evidence from a new
  Wharton index. *Journal of Urban Economics* 124, 103337.
- Glaeser, E. L., Gyourko, J. & Saks, R. (2005). Why have housing prices gone up?
  *American Economic Review* 95(2), 329-333.

**Gap.** Small. The elasticity of 0.71 is descriptive and the repo says so. The
useful negative result is methodological: permits per capita, a common
stand-in for regulatory tightness, has a rank correlation of 0.04 with WRLURI
2018 across 52 CBSAs.

**Venues.** A short note in *Journal of Housing Economics* if extended with the
2006 WRLURI wave; otherwise not standalone.

## 7. Affordability: a price story over 20 years, a rate story in 2021-2023 (track 9)

**Closest work.**
- Quigley & Raphael (2004), above.
- Himmelberg, Mayer & Sinai (2005), above, on why payment-based and
  price-based affordability measures diverge when rates move.

**Gap.** An exact three-way Shapley decomposition (price, rate, wage) of the
required payment, metro by metro, with the finding that the payment-to-wage ratio
peaked in 2006 rather than recently through 2021. Standard tools, a clean
result.

**Venues.** *Cityscape* (HUD's policy journal, which runs short empirical
affordability pieces); *Housing Policy Debate*.

## 8. HUD Fair Market Rent growth tracks ACS rent growth from about three years earlier (track 12)

**Closest work.** The literature that uses FMR as a rent proxy is large and
mostly applied; the methodological record is HUD's own FMR documentation, which
describes building base rents from survey data and trending them forward
**[unverified: the exact base-year and trending rules for each fiscal year
2006-2015]**. No peer-reviewed comparison of FMR growth with a second
metro-level rent series at annual frequency is known to this repo.

**Gap.** Annual FMR growth is essentially uncorrelated with same-year ACS rent
growth across metros (within-year correlation -0.04) and correlates 0.32 with
ACS growth three years earlier, against 0.20 for ZORI with same-year ACS. A
within-year permutation placebo puts the lag-3 figure far outside chance. So an
FMR series dated to its own fiscal year is a rent series displaced by roughly
three years, which matters for anyone using it as a contemporaneous rent
measure. For this repo the displacement is harmless: re-running every crash
cohort on an ACS-shaped history moves owner win rates by at most 2.4 points and
never flips the 15x rule's ranking.

**Venues.** *Cityscape*, specifically its Data Shop department, which publishes
short notes on federal housing data. This is the fit: the result is about a HUD
series, it is short, and its audience uses FMR.

## 9. Silent join failures as a methodological result (coverage audit, tracks 4, 10, 12)

**Closest work.**
- Leamer, E. E. (1983). Let's take the con out of econometrics. *American
  Economic Review* 73(1), 31-43.
- Simonsohn, U., Simmons, J. P. & Nelson, L. D. (2020). Specification curve
  analysis. *Nature Human Behaviour* 4, 1208-1214.
- Bertrand, M., Duflo, E. & Mullainathan, S. (2004). How much should we trust
  differences-in-differences estimates? *Quarterly Journal of Economics* 119(1),
  249-275. On standard errors that ignore serial dependence, which track 7
  measures directly.

**Gap.** Ten-plus join bugs here (CBSA renumbering, duplicated upstream files,
cohort loops that silently re-dated a purchase) each passed a full test suite.
An absence-attribution audit is a reusable practice rather than a finding, and
belongs in a methods appendix, not a standalone paper.

---

## Which finding is closest to a submittable short paper

**Finding 8, the FMR timing result, as a Cityscape Data Shop note.** It is
narrow, it is about a federal series the venue's readers use, the evidence is
already a triangle of three independent series with a placebo, and the
consequence is concrete (FMR dated to its fiscal year behaves like rent from
roughly three years earlier).

What it still needs before submission:

1. **HUD's own method, year by year.** The lag should be explained mechanically
   from the base-year and trend-factor rules HUD used for each fiscal year, not
   only inferred from correlations. Until that is documented the lag is an
   empirical regularity, not an explanation.
2. **Sampling error.** ACS 1-year estimates carry published margins of error that
   the pinned mirror does not include. Annual growth correlations are attenuated
   by that noise; a version using the MOEs (or an errors-in-variables correction)
   would turn "0.32 at lag 3" into a disattenuated figure.
3. **More vintages.** FMR here stops at FY2015. Extending through the 2020s
   would show whether the lag changed when HUD changed methodology, and would
   overlap ZORI directly so FMR could be compared with market rent without ACS
   in between.
4. **Fiscal-year labelling confirmed.** The analysis assumes the upstream file
   for year *t* is FY *t*. That is consistent with the file names but should be
   checked against HUD's published values for a handful of areas.
5. **Bedroom sizes.** Only the 2-bedroom FMR is used. The lag should be checked
   for 0-4 bedrooms.

**Runner-up: finding 1 or 2 for *Real Estate Economics*,** which needs a longer
rent history (the repo's largest gap) and a treatment of the mortgage interest
deduction before it is more than a careful descriptive result.
