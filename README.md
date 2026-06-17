# Single-Hold Breakbulk Benchmark Framework

This repository now contains a reproducible baseline and benchmark framework for the fixed research scope:

- one cargo hold only;
- three breakbulk cargo classes: `STEEL_COIL`, `PIPE_BUNDLE`, `MACHINERY_CASE`;
- three discharge stages: `P1 -> P2 -> P3`.

The framework is intended for SCI-style computational experiments and pre-stowage algorithm validation. It is not a class-approved loading computer, stability calculator, structural strength checker, lashing manual, or loading approval system.

## Quick Start

Generate the full benchmark set:

```bash
python scripts/generate_benchmarks.py --dataset all --spec config/benchmark_spec_standard.yaml
```

For a small development-only check:

```bash
python scripts/generate_benchmarks.py --dataset smoke --spec config/benchmark_spec_standard.yaml
```

Run one algorithm on one dataset:

```bash
python scripts/run_benchmark.py --dataset SHB_3Cargo_N030_normal_seed11 --algorithm FullProposed --seed 11 --budget 100 --output outputs_singlecheck
```

Run external baselines with the same decoder-evaluation budget:

```bash
python scripts/run_suite.py --suite smoke --algorithms VolumeOnly-GA P1-C012-GA-3P IndustrialRule FFD-PortAware GRASP-Only FullProposed --seeds 11 12 --budget 100 --output outputs_finalcheck
```

Run ablations on a stress benchmark:

```bash
python experiments/run_suite.py --suite ablation --dataset C_Stress_PortConflict/N060 --seeds 1-20 --budget 10000
```

Summarize and test significance:

```bash
python scripts/analyze_results.py --input outputs_finalcheck --output results_finalcheck
python scripts/verify_results.py --results-root results_finalcheck --strict-smoke
python scripts/verify_datasets.py --strict-range-audit
```

## Benchmark Spec

The main experiment uses `config/benchmark_spec_standard.yaml` as the single source of truth for cargo parameter ranges. The generator writes the spec name, spec path, `fixed_manifest`, and cargo ranges into benchmark metadata. The validator reads the same spec for range audits; `range_violation_count=0` is required for the standard benchmark.

The standard cargo ranges are:

- `STEEL_COIL`: length 1.2-2.4 m, width 1.2-2.4 m, height 1.2-2.4 m, weight 8-30 t.
- `PIPE_BUNDLE`: length 6-14 m, width 0.8-2.2 m, height 0.5-1.6 m, weight 2-16 t.
- `MACHINERY_CASE`: length 1.5-6.0 m, width 1.0-3.0 m, height 1.0-3.2 m, weight 1-18 t.

## Algorithm Groups

External baselines are in `baselines/`: `P1-C012-GA`, `VolumeOnly-GA`, `IndustrialRule`, `FFD-PortAware`, `GRASP-Only`, `ALNS-Only`, and `ExactSmall`.

Ablation and proposed modules are in `proposed/`: `GA-OriginalDecoder`, `GA-SCF`, `GA-SCF-Blocking`, `GA-SCF-Blocking-Safety`, and `FullProposed`.

All algorithms use the shared decoder, constraint validator, metrics schema, and output files.

`FullProposed` is feasibility-first: on easy and normal benchmark instances it first constructs a hard-feasible layout using boundary-safe floor placement, overlap avoidance, stack-pressure and heavy-over-fragile avoidance, port-order-safe placement, local-load checks, CG-aware scoring, and repair by dropping problematic cargo only when `fixed_manifest=false`.

`ExactSmall` is not part of the equal decoder-evaluation comparison. It is used only for small-instance optimality-gap validation. Its metric rows use `algorithm_category=exact_small` and `budget_type=exact_solver_time`; `decoder_evaluations` is left empty or treated as auxiliary accounting rather than as the fairness budget used for heuristic baselines.

## Benchmark Split Policy

For `B_SHB_3Cargo_Main`, seeds `01-04` are development, `05-08` are validation, and `09-20` are test. Stress benchmarks are stored under `benchmarks/stress` and are not used for tuning. Exact-small and micro cases are verification datasets.
