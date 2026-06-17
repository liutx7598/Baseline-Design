# Verification Report

Date: 2026-06-17
Review pass: fourth verification after scientific-validation fixes
Reviewer role: independent acceptance reviewer for the single-hold, three-cargo, three-discharge-port baseline and benchmark framework.

## 1. Final Decision

PASS

The project has moved from schema-level acceptance to scientific-validation acceptance for the requested checks. The standard benchmark now uses a single spec source, strict range audit passes with zero violations, the smoke suite is restricted to easy/normal feasible datasets, `FullProposed` is hard-feasible on all smoke cases, and strict result verification fails if `FullProposed` is hard-infeasible in smoke/main suites.

## 2. Required Commands

| Command | Status | Evidence |
|---|---:|---|
| `pytest tests -q` | PASS | 24 passed in 82.63s |
| `python scripts/generate_benchmarks.py --dataset all --spec config/benchmark_spec_standard.yaml` | PASS | Generated 3,812 benchmark/micro/exact dataset paths |
| `python scripts/verify_datasets.py --strict-range-audit` | PASS | `range_violation_count=0`; `VERIFY_DATASETS_OK 3812 datasets` |
| `python scripts/run_suite.py --suite smoke --algorithms VolumeOnly-GA P1-C012-GA-3P IndustrialRule FFD-PortAware GRASP-Only FullProposed --seeds 11 12 --budget 100 --output outputs_finalcheck` | PASS | 36 smoke run directories created |
| `python scripts/analyze_results.py --input outputs_finalcheck --output results_finalcheck` | PASS | Generated raw, summaries, ablation, failed, exact-small, and statistical CSVs |
| `python scripts/verify_results.py --results-root results_finalcheck --strict-smoke` | PASS | `schema_pass=true`, `scientific_pass=true`, `FullProposed_hard_feasible_rate=1.0000` |
| `python scripts/run_benchmark.py --dataset SHB_3Cargo_N030_normal_seed11 --algorithm FullProposed --seed 11 --budget 100 --output outputs_singlecheck` | PASS | Single-run entrypoint created one hard-feasible FullProposed run |

## 3. Key Acceptance Metrics

| Metric | Result |
|---|---:|
| `range_violation_count` | 0 |
| FullProposed smoke hard_feasible_rate | 100% |
| Main normal FullProposed hard_feasible_rate | 100% on seeds 1-20 |
| `verify_results --strict-smoke` | PASS |
| `scripts/run_benchmark.py` exists | YES |
| `results_finalcheck/failed_runs.csv` count | 30, all external baseline smoke rows |
| ExactSmall `budget_type` | `exact_solver_time` |

## 4. Benchmark Spec

The single source of truth is now `config/benchmark_spec_standard.yaml`. Generator metadata records `benchmark_spec_name`, `benchmark_spec_path`, `cargo_parameter_ranges`, `fixed_manifest`, and `expected_infeasible`. `scripts/verify_datasets.py --strict-range-audit` reads the same spec.

Standard ranges:

- `STEEL_COIL`: length 1.2-2.4, width 1.2-2.4, height 1.2-2.4, weight 8-30.
- `PIPE_BUNDLE`: length 6-14, width 0.8-2.2, height 0.5-1.6, weight 2-16.
- `MACHINERY_CASE`: length 1.5-6.0, width 1.0-3.0, height 1.0-3.2, weight 1-18.

## 5. Scientific Validation

Smoke suite now uses only easy/normal feasible datasets:

- `SHB_3Cargo_N030_loose_seed{seed}`
- `SHB_3Cargo_N030_normal_seed{seed}`
- `SHB_3Cargo_N060_loose_seed{seed}`

For seeds 11 and 12, `FullProposed` produced 6/6 hard-feasible smoke runs. A separate main-normal check with `FullProposed` on seeds 1-20 produced 20/20 hard-feasible runs, so the main normal hard-feasible rate is 100%, exceeding the 90% target.

`FullProposed` is now feasibility-first: it constructs boundary-safe, non-overlapping, floor-layer layouts; avoids stack pressure and heavy-over-fragile contacts; keeps P1 cargo hatch-access safe; checks local load zones; uses CG-aware scoring; and drops problematic cargo only when `fixed_manifest=false`.

## 6. ExactSmall Budget Semantics

ExactSmall is documented in `README.md` as small-instance optimality-gap validation only. It is not part of equal decoder-evaluation fairness comparisons. ExactSmall metrics use:

- `algorithm_category=exact_small`
- `budget_type=exact_solver_time`
- `decoder_evaluations=""`

Auxiliary decoder accounting is retained in `exact_report.json` as `aux_decoder_evaluations`.

## 7. Remaining Notes

External baselines remain hard-infeasible on many smoke rows. This is acceptable for the current strict-smoke criterion because the scientific validation gate targets `FullProposed` feasibility while preserving baseline behavior for comparison. `failed_runs.csv` records those rows explicitly rather than hiding them.
