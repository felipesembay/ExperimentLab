# Multi-arm omnibus inference — T3.1

Specification registered 2026-12-07 before code/tests. Post-hoc families are T3.2;
this increment covers independent groups with one scalar outcome per unit.
Public methods return AnalysisResult; choosing a method is explicit, never based
on Shapiro/Levene pre-tests. A global rejection does not identify a winning arm.

## Parametric hypotheses and calculations

H0: all k population means equal. H1: at least one population mean differs.
`one_way_anova(groups, equal_variances=False, alpha=0.05)` uses Welch by default.
Both tests use an upper-tail F probability; contract sidedness is two-sided to
express a nondirectional alternative about means, not a signed F contrast.

Classical ANOVA assumes independent normal observations and equal population
variances: grand mean weighted by n; SSB=sum n_j*(mean_j-grand_mean)^2;
SSW=sum (n_j-1)*s_j^2; F=(SSB/(k-1))/(SSW/(N-k)), df=(k-1,N-k).
Welch assumes independence, finite positive within-group variances, and normal
sampling distributions of means; variances may differ. With w_j=n_j/s_j^2,
W=sum w_j, mean_w=sum(w_j*mean_j)/W and
A=sum((1-w_j/W)^2/(n_j-1)),
F=[sum(w_j*(mean_j-mean_w)^2)/(k-1)]/[1+2*(k-2)*A/(k^2-1)],
df1=k-1, df2=(k^2-1)/(3*A). Welch is approximate; small skewed samples can be
poorly calibrated. Compute through the existing statsmodels oneway implementation
(no new dependency); validate against SciPy and the explicit formulas.

## Rank-based hypotheses and calculations

`kruskal_wallis(groups, alpha=0.05)` tests equality of independent outcome
distributions through pooled ranks, with sensitivity to location differences.
H0 is identical group distributions; this is not a general omnibus test sensitive
to every distribution difference. A median/location interpretation needs common
shape and scale (shift model); unequal spreads alone complicate that reading.
No test of mean differences or pairwise causal effect is implied.

For pooled average ranks R_ij, H0_stat=12/[N*(N+1)] * sum(n_j*mean_rank_j^2)
-3*(N+1). Divide by tie correction C=1-sum(t^3-t)/(N^3-N). Approximate upper-tail
chi-square probability uses df=k-1. SciPy supplies the tie-corrected computation.
The approximation is unreliable for very small groups (warn if any n<5);
all pooled observations identical makes C=0 and inference unavailable.

## Input and result policy

- Ordered mapping of at least 2 distinct nonblank string arm keys to 1-D numeric
  samples. Each arm needs at least 2 finite observations after excluding NaN.
  Reject infinities and multidimensional/empty/insufficient/non-numeric samples;
  do not silently flatten repeated-measures data. Input order is preserved.
- Count excluded missing outcomes per arm in diagnostics/provenance warnings;
  this is complete-case analysis, not imputation. Missingness can invalidate
  causal identification. Independence/ITT/randomization are assumptions, not
  certified by the function; one row per randomization unit is caller's duty.
- Welch with any zero sample variance, classical with zero pooled within variance,
  and rank tests with all pooled values tied return statistic/p_value=null and
  an explicit warning. Do not replace a requested method or fabricate p=1.
  Numerically non-finite summary/statistic/df likewise cannot become evidence.
- Per-arm n/mean/SD/median, method/reference, hypotheses, assumptions, alpha and
  missing counts are retained. F df1 lives in statistic.df, df2 in extra.df_denom.
  No omnibus pairwise CI/lift/effect/practical verdict is fabricated. The result
  does not authorize ship; pairwise families and decision integration come later.

## Validation registered before implementation

- Same-formula reference: rtol1e-10, atol1e-12 (validation-protocol section1),
  ANOVA vs scipy.stats.f_oneway; Welch vs SciPy (installed supports equal_var)
  and independent formula; Kruskal vs scipy.stats.kruskal including ties.
  Cross-check two-arm F=t^2 for the matching Student/Welch case.
- Unequal sizes, heterogeneous variances, skewness, ties, negatives, non-default
  alpha, missingness and degeneracy; malformed-input rejection, named/order
  preservation, JSON roundtrip and translation/scale invariance.
- Fixed seeds 301/302/303, respectively classical normal equal variances (n=100
  each), Welch normal means0 with n=(120,80,40), SD=(1,2,3), and rank test identical
  exponential(scale 1), n=100 each. R=4,000 fast / 20,000 full, child-independent
  seeded scenarios. For each, empirical null rejection at alpha 0.05 must fall
  within 0.05±3*sqrt(0.05*0.95/R), unchanged protocol section2. Record rates/MCSE;
  use actual public functions. No acceptance claim outside these regimes.

## Verified implementation references

- R32: SciPy `f_oneway` official documentation, classical and Welch hypotheses/
  assumptions; https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.f_oneway.html
- R33: statsmodels `anova_oneway` official documentation/source, Welch correction
  and Satterthwaite denominator df; https://www.statsmodels.org/stable/generated/statsmodels.stats.oneway.anova_oneway.html
- R34: SciPy `kruskal` official documentation, ties, chi-square approximation and
  minimum group size; https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kruskal.html

Verified directly 2026-12-07; tracked in docs/references.md. Rank hypotheses are
stated conservatively; median claims require the additional shift assumptions.

## Implementation outcome (2026-12-07)

Engine: `stats/multi_arm.py`, public exports in `experimentlab.stats`. All 80 new
unit/reference tests passed. Six fixed-seed MC runs passed unchanged criteria;
full 20k null rejection rates: classical 0.05180, Welch 0.04805, rank 0.05405.
[Validation report](../reports/validation/multi-arm-2026-12-07.md) records full
results, versions, MC uncertainty and tested source hashes. API/UI/post-hoc
integration is later work; no pairwise claim follows from these results.
