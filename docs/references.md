# References

Rule: a reference enters method docs/UI only after its bibliographic data (authors, year, venue, DOI/ISBN/URL) has been checked against the publisher or an authoritative index. Verification is task T1.20 (Phase 1) and is repeated whenever a reference is added.

Status: **Verified** (date, source of the check) · **Pending** (not yet checked — do not cite in outputs).

Verification sources (2026-12-04): Crossref REST API (`api.crossref.org`, DOI metadata), arXiv API, OpenAlex (`api.openalex.org`, for items without DOI), Open Library (ISBN records), and direct HTTP fetch for URLs. Only metadata was checked, not the content of each work.

## Core references (R01–R23)

| # | Reference | Used for | Status |
|---|---|---|---|
| R01 | Kohavi, R., Tang, D., Xu, Y. (2020). *Trustworthy Online Controlled Experiments: A Practical Guide to A/B Testing*. Cambridge University Press. doi:10.1017/9781108653985 · ISBN 9781108724265 | Overall practice, SRM, duration, guardrails | Verified 2026-12-04 (Crossref, Open Library) |
| R02 | Imbens, G. W., Rubin, D. B. (2015). *Causal Inference for Statistics, Social, and Biomedical Sciences*. Cambridge University Press. doi:10.1017/CBO9781139025751 · ISBN 9780521885881 | Potential outcomes, randomization inference | Verified 2026-12-04 (Crossref, Open Library) |
| R03 | Pearl, J. (2009). *Causality: Models, Reasoning, and Inference* (2nd ed.). Cambridge University Press. doi:10.1017/CBO9780511803161 · ISBN 9780521895606 | DAGs, identification | Verified 2026-12-04 (Crossref, Open Library) |
| R04 | Hernán, M. A., Robins, J. M. (2020). *Causal Inference: What If*. Boca Raton: Chapman & Hall/CRC. ISBN 9781420076165 (free online edition maintained by the authors) | Identification, IPW, g-methods | Verified 2026-12-04 (Open Library ISBN record; OpenAlex-indexed review citing "2020"). Note: year was missing before; online edition is revised periodically — cite the revision used |
| R05 | Facure, M. (2023). *Causal Inference in Python: Applying Causal Inference in the Tech Industry*. O'Reilly Media. ISBN 9781098140250 | Applied methods | Verified 2026-12-04 (Open Library) |
| R06 | Deng, A., Xu, Y., Kohavi, R., Walker, T. (2013). Improving the sensitivity of online controlled experiments by utilizing pre-experiment data. *Proc. 6th ACM International Conference on Web Search and Data Mining (WSDM)*, 123–132. doi:10.1145/2433396.2433413 | CUPED | Verified 2026-12-04 (Crossref) |
| R07 | Wager, S., Athey, S. (2018). Estimation and inference of heterogeneous treatment effects using random forests. *Journal of the American Statistical Association*, 113(523), 1228–1242. doi:10.1080/01621459.2017.1319839 | Causal forest | Verified 2026-12-04 (Crossref) |
| R08 | Künzel, S. R., Sekhon, J. S., Bickel, P. J., Yu, B. (2019). Metalearners for estimating heterogeneous treatment effects using machine learning. *PNAS*, 116(10), 4156–4165. doi:10.1073/pnas.1804597116 | Meta-learners | Verified 2026-12-04 (Crossref) |
| R09 | Chernozhukov, V., Chetverikov, D., Demirer, M., Duflo, E., Hansen, C., Newey, W., Robins, J. (2018). Double/debiased machine learning for treatment and structural parameters. *The Econometrics Journal*, 21(1), C1–C68. doi:10.1111/ectj.12097 | DML | Verified 2026-12-04 (Crossref, seven authors) |
| R10 | Diemert, E., Betlei, A., Renaudin, C., Amini, M.-R., Gregoir, T., Rahier, T. (2021). A large scale benchmark for individual treatment effect prediction and uplift modeling. arXiv:2111.10106 | Criteo dataset | Verified 2026-12-04 (arXiv API: title, six authors, submitted 2021-11-19) |
| R11 | Fabijan, A., Gupchup, J., Gupta, S., Omhover, J., Qin, W., Vermeer, L., Dmitriev, P. (2019). Diagnosing sample ratio mismatch in online controlled experiments. *Proc. 25th ACM SIGKDD*, 2156–2164. doi:10.1145/3292500.3330722 | SRM | Verified 2026-12-04 (Crossref) |
| R12 | Johari, R., Koomen, P., Pekelis, L., Walsh, D. (2017). Peeking at A/B tests. *Proc. 23rd ACM SIGKDD*, 1517–1525. doi:10.1145/3097983.3097992 | Peeking, always-valid p-values | Verified 2026-12-04 (Crossref) |
| R12b | Johari, R., Koomen, P., Pekelis, L., Walsh, D. (2022). Always valid inference: Continuous monitoring of A/B tests. *Operations Research*, 70(3), 1806–1821. doi:10.1287/opre.2021.2135 | mSPRT (Phase 3) | Verified 2026-12-04 (Crossref) |
| R13 | Howard, S. R., Ramdas, A., McAuliffe, J., Sekhon, J. (2021). Time-uniform, nonparametric, nonasymptotic confidence sequences. *The Annals of Statistics*, 49(2), 1055–1080. doi:10.1214/20-AOS1991 | Confidence sequences | Verified 2026-12-04 (Crossref) |
| R14 | Lan, K. K. G., DeMets, D. L. (1983). Discrete sequential boundaries for clinical trials. *Biometrika*, 70(3), 659–663. doi:10.1093/biomet/70.3.659 | Alpha spending | Verified 2026-12-04 (Crossref) |
| R15 | Hoenig, J. M., Heisey, D. M. (2001). The abuse of power. *The American Statistician*, 55(1), 19–24. doi:10.1198/000313001300339897 | Against observed power | Verified 2026-12-04 (Crossref) |
| R16 | Austin, P. C. (2009). Balance diagnostics for comparing the distribution of baseline covariates between treatment groups in propensity-score matched samples. *Statistics in Medicine*, 28(25), 3083–3107. doi:10.1002/sim.3697 | SMD | Verified 2026-12-04 (Crossref) |
| R17 | Eldridge, S. M., Ashby, D., Kerry, S. (2006). Sample size for cluster randomized trials: effect of coefficient of variation of cluster size and analysis method. *International Journal of Epidemiology*, 35(5), 1292–1300. doi:10.1093/ije/dyl129 | Cluster DEFF | Verified 2026-12-04 (Crossref) |
| R18 | Newcombe, R. G. (1998). Interval estimation for the difference between independent proportions: comparison of eleven methods. *Statistics in Medicine*, 17(8), 873–890. doi:10.1002/(SICI)1097-0258(19980430)17:8<873::AID-SIM779>3.0.CO;2-I | Proportion-difference CI | Verified 2026-12-04 (Crossref) |
| R19 | Benjamini, Y., Hochberg, Y. (1995). Controlling the false discovery rate: A practical and powerful approach to multiple testing. *Journal of the Royal Statistical Society: Series B (Methodological)*, 57(1), 289–300. doi:10.1111/j.2517-6161.1995.tb02031.x | BH | Verified 2026-12-04 (Crossref) |
| R20 | Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*, 6, 65–70. No DOI; JSTOR stable id 4615733 | Holm | Verified 2026-12-04 (OpenAlex: title, author, year, volume, pages). JSTOR page blocks automated requests; issue number not confirmed |
| R21 | Efron, B. (1987). Better bootstrap confidence intervals. *Journal of the American Statistical Association*, 82(397), 171–185. doi:10.1080/01621459.1987.10478410 | BCa | Verified 2026-12-04 (Crossref DOI record) |
| R22 | Hillstrom, K. (2008). The MineThatData E-Mail Analytics and Data Mining Challenge. MineThatData blog, https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html · data: http://www.minethatdata.com/Kevin_Hillstrom_MineThatData_E-MailAnalytics_DataMiningChallenge_2008.03.20.csv | Hillstrom dataset | Verified 2026-12-04 (both URLs return HTTP 200; CSV header matches catalog columns). License terms still unclear — see catalog |
| R23 | Databricks Free Edition limitations — docs.databricks.com/aws/en/getting-started/free-edition-limitations | Infra planning | Verified (page exists, 2026-12-03) |

## Primary sources for methods implemented in Phase 1 (R24–R31)

| # | Reference | Used for | Status |
|---|---|---|---|
| R24 | Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association*, 22(158), 209–212. doi:10.1080/01621459.1927.10502953 | Wilson interval | Verified 2026-12-04 (Crossref) |
| R25 | Welch, B. L. (1947). The generalization of 'Student's' problem when several different population variances are involved. *Biometrika*, 34(1–2), 28–35. doi:10.1093/biomet/34.1-2.28 | Welch t-test | Verified 2026-12-04 (Crossref) |
| R26 | Woolf, B. (1955). On estimating the relation between blood group and disease. *Annals of Human Genetics*, 19(4), 251–253. doi:10.1111/j.1469-1809.1955.tb01348.x | Woolf log-OR CI | Verified 2026-12-04 (Crossref) |
| R27 | Haldane, J. B. S. (1956). The estimation and significance of the logarithm of a ratio of frequencies. *Annals of Human Genetics*, 20(4), 309–311. doi:10.1111/j.1469-1809.1955.tb01285.x | Zero-cell correction | Verified 2026-12-04 (Crossref) |
| R28 | Hedges, L. V. (1981). Distribution theory for Glass's estimator of effect size and related estimators. *Journal of Educational Statistics*, 6(2), 107–128. doi:10.3102/10769986006002107 | Hedges' g | Verified 2026-12-04 (Crossref) |
| R29 | Mann, H. B., Whitney, D. R. (1947). On a test of whether one of two random variables is stochastically larger than the other. *The Annals of Mathematical Statistics*, 18(1), 50–60. doi:10.1214/aoms/1177730491 | Mann–Whitney U | Verified 2026-12-04 (Crossref) |
| R30 | Hodges, J. L., Lehmann, E. L. (1963). Estimates of location based on rank tests. *The Annals of Mathematical Statistics*, 34(2), 598–611. doi:10.1214/aoms/1177704172 | Hodges–Lehmann shift | Verified 2026-12-04 (Crossref) |
| R31 | DiCiccio, T. J., Efron, B. (1996). Bootstrap confidence intervals. *Statistical Science*, 11(3), 189–228. doi:10.1214/ss/1032280214 | Bootstrap CI review | Verified 2026-12-04 (Crossref) |

## Multi-arm implementation references (Phase 3)

| # | Reference | Used for | Status |
|---|---|---|---|
| R32 | SciPy, `scipy.stats.f_oneway`, official API documentation. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.f_oneway.html | Classical/Welch ANOVA hypotheses, assumptions, reference implementation | Verified2026-12-07 (official documentation fetched; equal_var option and degeneracy policy inspected) |
| R33 | statsmodels, `statsmodels.stats.oneway.anova_oneway`, official API documentation and linked source. https://www.statsmodels.org/stable/generated/statsmodels.stats.oneway.anova_oneway.html | Welch correction, weights and denominator df | Verified2026-12-07 (official documentation/source inspected) |
| R34 | SciPy, `scipy.stats.kruskal`, official API documentation. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kruskal.html | Tie-corrected H and chi-square approximation limitations | Verified2026-12-07 (official documentation fetched) |
