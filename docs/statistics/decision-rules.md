# MVP decision policy v1 (T2.10)

Defined before implementation tests. This is a deterministic business screen over
already computed frequentist results, not a new test or an automatic method selector.
Numerical validation tolerances remain in validation-protocol.md.

A decision refers to one completed run and its frozen plan, dataset and mapping.
Invalid quality gives invalid_experiment. Non-confirmatory, exploratory,
observational, incomplete, superseded-plan or non-estimable inputs give inconclusive.
A failed/unfinished workflow cannot receive a persisted decision.

For ship, v1 supports a single control-vs-treatment primary comparison using
additive-difference intervals from z/Newcombe-or-Wald, Welch or Student methods.
Omnibus, rank, OR, bootstrap/permutation and multiple-treatment simultaneous
practical decisions are inconclusive until their estimand/interval policy is
explicitly supported. Results remain visible; tests are never switched.

Express benefit in the declared direction: increase uses [L,U], decrease uses
[-U,-L]. MDE is the positive absolute value from the plan or relative value times a
positive historical baseline, never an observed estimate. Rejection uses the
stored declared-family adjusted p-value at plan alpha. Intervals remain pointwise;
no simultaneous interval or posterior probability is claimed.

Every planned guardrail must have the expected treatment comparison, additive
interval, explicit nonnegative absolute harm tolerance and an estimable result.
A significant harmful upper benefit bound below minus tolerance gives do_not_ship.
Otherwise ship requires every lower benefit bound >= minus tolerance. Missing
bounds/tolerances or incompatible estimands give inconclusive; possible harm not
excluded gives iterate. Non-significant harm alone is not a safety guarantee.
This is an individual-interval clearance screen, not a formal equivalence claim.

After safety checks, for the primary:
1. Significant harm (upper benefit bound < 0): do_not_ship.
2. Upper benefit bound < MDE: do_not_ship (effects >= planned MDE excluded).
3. Adjusted p > alpha/undefined: inconclusive, not proof of no effect.
4. Lower benefit bound >= MDE with rejection and cleared guardrails: ship.
5. Otherwise: iterate (practical benefit remains uncertain).

Recommendations include versioned reason codes and numeric evidence. User notes
are recorded separately; a client cannot override the derived recommendation.
Decisions are appended and audited. Old records remain historical when plans
change. Database ship guards independently reject unsafe primary/guardrail inputs.

Underlying estimands, interval assumptions and verified references are specified
in [frequentist-mvp.md](frequentist-mvp.md) and [references.md](../references.md).
Reporting follows [interpretation-rules.md](interpretation-rules.md). Policy
boundary tests: [test_decision_policy.py](../../apps/api/tests/test_decision_policy.py).
Database/lifecycle verification:
[test_experiment_http.py](../../apps/api/tests_db/test_experiment_http.py).
