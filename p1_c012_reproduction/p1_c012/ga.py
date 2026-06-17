from __future__ import annotations

import random
from dataclasses import dataclass

from .data import CargoPiece, Hold
from .packing import PlacementSolution, place_sequence


@dataclass(frozen=True)
class GeneticParameters:
    population_size: int = 80
    generations: int = 300
    seed: int = 12245
    crossover_rate: float = 0.9
    mutation_rate: float = 0.35
    alpha: float | None = None
    beta: float = 0.2


class GeneticAlgorithm:
    def __init__(self, hold: Hold, cargoes: list[CargoPiece], params: GeneticParameters):
        self.hold = hold
        self.cargoes = cargoes
        self.params = params
        self.random = random.Random(params.seed)

    def run(self) -> PlacementSolution:
        population = self._initial_population()
        best_solution: PlacementSolution | None = None

        for _ in range(self.params.generations):
            scored = [(self._evaluate(individual), individual) for individual in population]
            scored.sort(key=lambda pair: pair[0].objective, reverse=True)
            if best_solution is None or scored[0][0].objective > best_solution.objective:
                best_solution = scored[0][0]

            next_population = [scored[0][1], scored[1][1] if len(scored) > 1 else scored[0][1]]
            while len(next_population) < self.params.population_size:
                first = self._select(scored)
                second = self._select(scored)
                child = self._crossover(first, second) if self.random.random() < self.params.crossover_rate else list(first)
                if self.random.random() < self.params.mutation_rate:
                    child = self._mutate(child)
                next_population.append(child)
            population = next_population

        final_scored = [(self._evaluate(individual), individual) for individual in population]
        final_scored.sort(key=lambda pair: pair[0].objective, reverse=True)
        if best_solution is None or final_scored[0][0].objective > best_solution.objective:
            best_solution = final_scored[0][0]
        return best_solution

    def _initial_population(self) -> list[list[CargoPiece]]:
        base = sorted(self.cargoes, key=lambda cargo: (-cargo.port, -cargo.volume, cargo.piece_id))
        population = [base]
        by_volume = sorted(self.cargoes, key=lambda cargo: (-cargo.volume, -cargo.port, cargo.piece_id))
        population.append(by_volume)
        while len(population) < self.params.population_size:
            individual = list(base)
            self.random.shuffle(individual)
            population.append(individual)
        return population

    def _evaluate(self, individual: list[CargoPiece]) -> PlacementSolution:
        return place_sequence(individual, self.hold, alpha=self.params.alpha, beta=self.params.beta)

    def _select(self, scored: list[tuple[PlacementSolution, list[CargoPiece]]]) -> list[CargoPiece]:
        contenders = self.random.sample(scored, k=min(3, len(scored)))
        contenders.sort(key=lambda pair: pair[0].objective, reverse=True)
        return contenders[0][1]

    def _crossover(self, first: list[CargoPiece], second: list[CargoPiece]) -> list[CargoPiece]:
        size = len(first)
        start = self.random.randrange(size)
        end = self.random.randrange(start, size)
        child: list[CargoPiece | None] = [None] * size
        child[start : end + 1] = first[start : end + 1]
        used = {cargo.piece_id for cargo in child if cargo is not None}
        fill = [cargo for cargo in second if cargo.piece_id not in used]
        fill_index = 0
        for index, value in enumerate(child):
            if value is None:
                child[index] = fill[fill_index]
                fill_index += 1
        return [cargo for cargo in child if cargo is not None]

    def _mutate(self, individual: list[CargoPiece]) -> list[CargoPiece]:
        mutated = list(individual)
        first = self.random.randrange(len(mutated))
        second = self.random.randrange(len(mutated))
        mutated[first], mutated[second] = mutated[second], mutated[first]
        if self.random.random() < 0.4:
            start = self.random.randrange(len(mutated))
            end = self.random.randrange(start, len(mutated))
            segment = mutated[start : end + 1]
            segment.reverse()
            mutated[start : end + 1] = segment
        return mutated

