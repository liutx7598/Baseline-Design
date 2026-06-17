# P1-C012 Reproduction Program

This program reproduces the experiment environment from:

`P1-C012 Three-Dimensional Stowage Optimization of General Cargo Ships Considering Stevedoring Complexity in Multiple Ports`

It implements:

- the paper cargo hold environment;
- the eight cargo types and eight-port unloading table from Tables 1 and 2;
- loading-point based three-dimensional stowage with horizontal rotation;
- no-overlap and full-support constraints;
- recursive reloading-operation counting by unloading port;
- a genetic algorithm using the paper parameters by default: population size 80, generations 300, beta 0.2.

## Important Note On Hold Width

The extracted text of Table 1 may show a cargo hold width of `1400`, but the paper's reported utilization and `alpha = 1/37440000` are consistent with a hold volume of `3,744,000,000`, i.e. `2600 * 1800 * 800`.

This implementation uses `2600 x 1800 x 800` so the environment matches the reported results.

## Run

```powershell
python reproduce.py --generations 300 --population 80 --seed 12245
```

The default output is:

```text
output/p1_c012_solution.json
```

For a quick smoke run:

```powershell
python reproduce.py --generations 20 --population 20 --seed 2022 --out output/smoke_solution.json
```

## Test

```powershell
python -m unittest discover -s tests
```
