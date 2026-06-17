# Benchmark Design

## Scope

The benchmark is deliberately limited to a single cargo hold, three cargo classes, and three discharge stages. This gives the experiments a focused computational question: generate a three-dimensional breakbulk stowage layout that balances volume utilization, discharge order, support, local load, cargo compatibility, and center-of-gravity proxy metrics.

The scope avoids multi-vessel scheduling, multi-hold allocation, port-yard coordination, and class-approved loading-computer functions. That boundary makes the benchmark suitable for algorithm comparison rather than industrial certification.

## Cargo Mapping

`STEEL_COIL` represents heavy concentrated cargo. It is treated as non-fragile, non-stackable, bottom-preferred cargo with high local-load relevance.

`PIPE_BUNDLE` represents long steel pipes or section bundles. It is directionally constrained, prefers the ship-length direction, and can be stacked only in limited compatible conditions.

`MACHINERY_CASE` represents boxed machinery, palletized equipment, or fragile regular cases. It is stackable only within a low top-load threshold and should not carry steel coils or heavy cargo.

## Benchmark Families

`A_P1C012_3P_Time` and `A_P1C012_3P_Balanced` preserve the idea of P1-C012-style loading-point optimization while mapping the original multi-port logic into `P1/P2/P3`. The metadata records both port mapping and cargo-type mapping.

`B_SHB_3Cargo_Main` is the main synthetic benchmark. It supports `N030`, `N060`, `N100`, `N150`, and `N200`, loose/normal/tight volume pressure, four cargo mixes, three port mixes, and 20 random seeds for every combination.

`C_Stress_*` benchmarks isolate difficult structures: port conflict, heavy center loading, long cargo, fragile cargo mixture, and hatch-access pressure.

`D_ExactSmall_*` provides N008/N012/N015/N020 small instances for optimal or best-known verification and optimality-gap reporting.

`micro_cases` contains hand-checkable unit cases for constraint tests only. They are not performance benchmarks.

## Splits

`development` is used for implementation and debugging. `validation` is reserved for parameter and weight selection. `test` is reserved for final paper reporting. `stress` is for robustness analysis and must not be used for tuning. `exact_small` and `micro_cases` support verification. In the main benchmark, seeds `01-04` are development, seeds `05-08` are validation, and seeds `09-20` are test.

## Reproducibility

Each instance contains `cargo_items.csv`, `hold_config.json`, `zone_capacity.csv`, `cargo_type_rules.json`, `metadata.json`, and `generator_config.json`. The generator uses fixed random seeds and a fixed generator version. `created_at` is fixed by design so regeneration with the same seed is byte-stable in metadata. The full generator command materializes all main-grid combinations, all stress seeds, exact-small instances, and micro cases.

## SCI Support

The benchmark supports fair comparison because every algorithm receives the same instance format, the same constraint evaluator, the same output schema, and the same decoder-evaluation budget. Safety-related values are explicitly proxy metrics for pre-stowage research, not final stability, strength, or lashing certification.
