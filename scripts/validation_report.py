"""Run the Monte Carlo validation scenarios and write a Markdown report.

Scenarios, seeds and replication counts mirror packages/core/tests/montecarlo/ (the tests
are the gate; this script records the numbers). Output:
docs/reports/validation/mc-validation-<date>.md

Usage: uv run python scripts/validation_report.py
"""

import os
import platform
import subprocess
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from experimentlab import __version__
from experimentlab.contracts import SimulationResult
from experimentlab.power import sample_size_two_means, sample_size_two_proportions
from experimentlab.simulation import (
    BinaryScenario,
    ContinuousScenario,
    clustered_naive_simulation,
    peeking_simulation,
)

ROOT = Path(__file__).resolve().parents[1]
N_JOBS = min(8, os.cpu_count() or 1)


def _scenarios() -> list[tuple[str, str, SimulationResult]]:
    out: list[tuple[str, str, SimulationResult]] = []

    def add(label: str, criterion: str, res: SimulationResult) -> None:
        out.append((label, criterion, res))

    add(
        "z-test, p=0.10, n=2000/arm, Wald",
        "type I & coverage in ±3SE band",
        BinaryScenario(2000, 2000, 0.10, ci_method="wald").run(4000, 101, N_JOBS),
    )
    add(
        "z-test, p=0.10, n=2000/arm, Newcombe",
        "type I & coverage in ±3SE band",
        BinaryScenario(2000, 2000, 0.10, ci_method="newcombe").run(4000, 102, N_JOBS),
    )
    add(
        "z-test, p=0.10, 9000 vs 1000",
        "type I & coverage in ±3SE band (R=20k)",
        BinaryScenario(9000, 1000, 0.10).run(20_000, 103, N_JOBS),
    )
    d = sample_size_two_proportions(0.10, 0.02)
    add(
        f"z-test power at designed n={d.n_control}/arm",
        "power within ±0.019 of 0.80",
        BinaryScenario(d.n_control, d.n_treatment, 0.10, effect=0.02).run(4000, 104, N_JOBS, 0.8),
    )
    add(
        "Newcombe, rare events p_C=0.01, +0.01, n=200",
        "coverage ≥ 0.95 − 3SE (conservative)",
        BinaryScenario(200, 200, 0.01, effect=0.01, ci_method="newcombe").run(4000, 105, N_JOBS),
    )
    add(
        "Welch, n=200 vs 50, sd ratio 3",
        "type I & coverage in band",
        ContinuousScenario(200, 50, sd_ratio=3.0, method="welch").run(4000, 201, N_JOBS),
    )
    add(
        "Student, n=200 vs 50, sd ratio 3",
        "documented failure: type I > 0.08",
        ContinuousScenario(200, 50, sd_ratio=3.0, method="student").run(4000, 202, N_JOBS),
    )
    m = sample_size_two_means(0.3, 1.0, sd_treatment=1.5)
    add(
        f"Welch power at designed n={m.n_control}/{m.n_treatment}",
        "power within ±0.019 of 0.80",
        ContinuousScenario(
            m.n_control, m.n_treatment, effect=0.3, sd_ratio=1.5, method="welch"
        ).run(4000, 203, N_JOBS, 0.8),
    )
    add(
        "Welch, normal n=500/arm",
        "type I & coverage in band (R=20k)",
        ContinuousScenario(500, 500, method="welch").run(20_000, 204, N_JOBS),
    )
    add(
        "Mann–Whitney, lognormal σ=1.5, n=300",
        "type I in band",
        ContinuousScenario(
            300,
            300,
            distribution="lognormal",
            mean=10.0,
            lognormal_sigma=1.5,
            method="mann_whitney",
        ).run(4000, 205, N_JOBS),
    )
    add(
        "Welch, lognormal σ=1, n=2000",
        "type I in band",
        ContinuousScenario(
            2000, 2000, distribution="lognormal", mean=10.0, lognormal_sigma=1.0, method="welch"
        ).run(4000, 206, N_JOBS),
    )
    add(
        "Bootstrap BCa, lognormal σ=1, n=200",
        "pre-registered [0.93, 0.96] — FAILED, documented",
        ContinuousScenario(
            200,
            200,
            distribution="lognormal",
            mean=10.0,
            lognormal_sigma=1.0,
            effect=1.0,
            method="bootstrap_bca",
        ).run(2000, 207, N_JOBS),
    )
    add(
        "Welch, same skewed scenario n=200",
        "coverage in band (R=20k)",
        ContinuousScenario(
            200,
            200,
            distribution="lognormal",
            mean=10.0,
            lognormal_sigma=1.0,
            effect=1.0,
            method="welch",
        ).run(20_000, 209, N_JOBS),
    )
    add(
        "Bootstrap BCa, lognormal σ=1, n=1000",
        "pre-registered [0.9223, 0.9677]",
        ContinuousScenario(
            1000,
            1000,
            distribution="lognormal",
            mean=10.0,
            lognormal_sigma=1.0,
            effect=1.0,
            method="bootstrap_bca",
        ).run(10_000, 208, N_JOBS),
    )
    add(
        "Peeking: 10 unadjusted looks, n=1000/arm",
        "demonstration: any-look type I > 0.08",
        peeking_simulation(1000, 10, replications=4000, seed=301, n_jobs=N_JOBS),
    )
    add(
        "Naive Welch on clustered data, ICC 0.05, 20×50",
        "demonstration: type I > 0.15",
        clustered_naive_simulation(20, 50, 0.05, replications=2000, seed=302, n_jobs=N_JOBS),
    )
    return out


def _fmt(v: float | None) -> str:
    return "—" if v is None else f"{v:.4f}"


def main() -> None:
    t0 = time.time()
    rows = _scenarios()
    elapsed = time.time() - t0
    sha = (
        subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT
        ).stdout.strip()
        or "uncommitted"
    )
    cpu = next(
        (
            ln.split(":", 1)[1].strip()
            for ln in Path("/proc/cpuinfo").read_text().splitlines()
            if ln.startswith("model name")
        ),
        platform.processor(),
    )
    lines = [
        f"# Monte Carlo validation report — {datetime.now(UTC).date()}",
        "",
        "Synthetic data only. Acceptance criteria: docs/statistics/validation-protocol.md. "
        "Gate: `uv run pytest -m mc` (these numbers are recorded from the same scenarios and seeds).",
        "",
        "## Environment",
        f"- engine `experimentlab` {__version__}, git {sha}",
        f"- Python {platform.python_version()}, numpy {version('numpy')}, scipy {version('scipy')}, statsmodels {version('statsmodels')}",
        f"- {platform.system()} {platform.release()}, CPU: {cpu}, {os.cpu_count()} logical cores, workers={N_JOBS}",
        f"- wall time {elapsed:.0f} s",
        "",
        "## Results",
        "",
        "Band = generic nominal ± 3·SE_MC. Where the Criterion column states a scenario-specific rule (pre-registered bands, documented failures, demonstrations), that rule is the acceptance criterion. `rejection_rate` under a true effect is power; `ci_coverage` for Mann–Whitney refers to the Hodges–Lehmann shift interval.",
        "",
        "| Scenario | Criterion | R | seed | Estimate | Value | MC SE | Band |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for label, criterion, res in rows:
        for e in res.estimates:
            band = "—" if e.lower_band is None else f"[{e.lower_band:.4f}, {e.upper_band:.4f}]"
            lines.append(
                f"| {label} | {criterion} | {res.replications:,} | {res.seed} | {e.name} | {_fmt(e.estimate)} | {_fmt(e.mc_standard_error)} | {band} |"
            )
    out = ROOT / "docs" / "reports" / "validation" / f"mc-validation-{datetime.now(UTC).date()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} in {elapsed:.0f}s")


if __name__ == "__main__":
    main()
