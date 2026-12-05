# Basic Simulation Lab — adapter specification (T2.17)

Defined before implementation. Reuses the validated Phase1 generators/scenarios
and [validation protocol](validation-protocol.md); no new inferential method.
Underlying test assumptions/references: [frequentist-mvp.md](frequentist-mvp.md),
[verified references](../references.md). Interpretation follows
[interpretation-rules.md](interpretation-rules.md).

Known truth is supplied prospectively. Binary simulations sample independent
Bernoulli control/treatment outcomes, with pT=pC+signed absolute effect, and call
the existing two-proportion z-test/Newcombe or Wald interval. Continuous scenarios
use the existing normal/lognormal/Poisson generators and explicit Welch/Student
mean tests. Normal uses historical mean/SD/SD ratio; lognormal uses positive mean,
log-scale sigma and treatment scale ratio with recentering/additive shift (it does
not guarantee positive shifted treatment values); the basic Poisson adapter requires strictly positive control/treatment means.
SD inputs are not interpreted as lognormal/Poisson variances. No automatic test
selection. Rank/bootstrap scenarios are outside this basic mean-coverage screen.

Engine SimulationResult exposes rejection rate (type I error when effect=0,
simulated prospective power under the chosen nonzero effect), CI coverage of the
known mean/rate difference, bias, and binary RMSE. Continuous RMSE is not supplied
by the existing engine and must not be invented. Each rate's MC standard error
is sqrt(phat*(1-phat)/R), and each mean's SE uses the replication SD/sqrt(R).
Engine target bands are validation tolerances, NOT effect CIs or posterior ranges.
Coverage target is1-alpha; null rejection target is alpha. Rates at0/1 can have
zero plug-in SE in a finite run; this is not certainty. Rare events, small arms,
skew and heteroscedastic Student assumptions must be described as limitations.

Peeking is an educational null-effect simulation of the unadjusted z-test at
fixed equally spaced looks, reporting any-look and final-only type I error. It
is not a supported stopping policy; valid sequential methods remain Phase3.
There is no data upload, experiment inference, confirmation or ship decision.
All inputs, storage, UI and results are labelled synthetic/non-confirmatory.

Basic web bounds:100…20000 replications,30…10000 units per arm, maximum5million
sampled units per job; peeking has2…20 looks, >=30 units at the first look and
<=100000 repeated tests. All numeric values finite and explicit, seeds are bounded
nonnegative integers. Identical seed/input/build yields the existing deterministic
engine summaries. One engine process per job; no nested worker pools.

Acceptance: validate boundaries and invalid combinations before enqueue; compare
adapter output to the unchanged engine at identical seeds; test all three scenario
types, rare-event notes, hash/build fencing, owner isolation, CSRF and atomic
publication. Numerical tolerances must not be relaxed. Browser tests must enqueue
and poll real worker jobs, show MC uncertainty and synthetic warnings, and retain
failure/pending states rather than fabricate outputs.
