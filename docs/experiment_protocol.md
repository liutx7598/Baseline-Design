# Experiment Protocol

## Commands

Generate smoke benchmarks:

```bash
python experiments/generate_benchmarks.py --benchmarks-root benchmarks --mode smoke
```

Generate the full benchmark grid:

```bash
python experiments/generate_benchmarks.py --benchmarks-root benchmarks --mode full
```

Run a single experiment:

```bash
python experiments/run_single.py --dataset B_SHB_3Cargo_Main/N060_normal_seed07 --algorithm FullProposed --budget 10000
```

Run external baselines:

```bash
python experiments/run_suite.py --suite main --algorithms all_external --seeds 1-20 --budget 10000
```

Run ablations:

```bash
python experiments/run_suite.py --suite ablation --dataset C_Stress_PortConflict/N060 --seeds 1-20 --budget 10000
```

Summarize:

```bash
python experiments/summarize_results.py --input outputs --output results
python experiments/statistical_tests.py --baseline all_external --proposed FullProposed
python experiments/validate_framework.py --benchmarks-root benchmarks --outputs-root outputs
```

## Metrics

The unified `metrics.json` reports loaded count, loaded ratio, volume utilization, weight utilization, reloading operations, blocking graph size and depth, support ratio, unsupported count, heavy-over-fragile count, stack pressure proxy violations, local-load proxy violations, LCG/TCG absolute errors, stage-wise CG errors, runtime, decoder evaluations, objective value, and hard feasibility.

## Statistical Analysis

The summary tables report mean, standard deviation, median, best, worst, runtime mean, and runtime standard deviation. `statistical_tests.py` runs a paired Wilcoxon signed-rank test between `FullProposed` and each selected external baseline for the key metrics.

## Reproducibility

Every synthetic instance has a fixed random seed, `metadata.json`, and `generator_config.json`. Algorithms that use randomness accept `--seed`. Outputs are written to `outputs/{run_id}/` with layout, metrics, warnings, stage report, blocking graph, and the actual config used.

The main benchmark split policy is seed-based: `01-04` development, `05-08` validation, and `09-20` test. This prevents accidental tuning on final test instances while retaining 20 seeds per main benchmark combination.

## Safety Proxy Interpretation

Support ratio, local deck load, heavy-over-fragile, LCG/TCG deviation, and stage-wise CG are pre-stowage proxy metrics. They are suitable for algorithm screening and comparative experiments. They are not substitutes for intact stability, structural strength, lashing, cargo securing, or class-approved loading calculations.

## System Boundary

This framework does not implement GAN/DRL, a full industrial loading computer, real lashing verification, real stability approval, multi-hold planning, multi-vessel routing, or terminal-yard coordination. The current goal is a reproducible baseline and benchmark framework suitable for computer-science review.
