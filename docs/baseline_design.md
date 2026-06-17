# Baseline Design

## External Baselines

`P1-C012-GA` reproduces the literature-style idea of searching cargo loading sequences with a loading-point decoder. Its objective is loaded volume minus a reloading penalty.

`VolumeOnly-GA` uses the same GA framework but sets the reloading penalty to zero. It is a negative control for showing that pure volume maximization can increase discharge complexity.

`IndustrialRule` is a deterministic rule baseline. It places later-discharge cargo deeper and lower, keeps steel coils low and close to center, aligns long cargo with the hold length, protects machinery cases, and tries to reduce port/starboard imbalance.

`FFD-PortAware` is a first-fit decreasing baseline sorted by `P3 -> P2 -> P1`, heavy cargo, volume, and length. It uses the shared constraints but does not use SCF, blocking graph optimization, or safety scoring.

`GRASP-Only` builds solutions from restricted candidate lists and evaluates them with a simple local-search style loop.

`ALNS-Only` is an independent strong heuristic using destroy/repair moves. It does not call the full hybrid optimizer.

`ExactSmall` is used only for `N <= 20` exact-small verification and reports optimal or best-known solutions depending on budget.

## Ablation Variants

`GA-OriginalDecoder`, `GA-SCF`, `GA-SCF-Blocking`, `GA-SCF-Blocking-Safety`, and `FullProposed` are ablation variants. They are not external baselines because they add or remove components of the proposed method. In a paper they should appear in a separate ablation study table.

## Fair Budget

All metaheuristics use `fixed_decoder_evaluation_budget` by default. The supported budgets are 1,000, 5,000, and 10,000 decoder evaluations. A fixed wall-clock budget can also be passed through `--time-budget-seconds`, but decoder-evaluation budget is the default for paper experiments.

## Parameters

The shared support threshold is 0.68. The default reloading penalty is applied to all reloading-aware algorithms. Parameters must be tuned on validation instances only and must not be adjusted on the test split. `run_single.py` and `run_suite.py` support both fixed decoder-evaluation budgets and optional fixed wall-clock budgets.

## Why Ablations Are Separate

An external baseline must be an independently motivated comparison method. A model such as `GA + SCF + Blocking Graph` reuses components of the proposed approach and therefore measures contribution rather than external competitiveness. Mixing these categories would overstate the number of true baselines and weaken the experimental design.
