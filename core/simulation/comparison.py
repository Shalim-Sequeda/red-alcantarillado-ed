"""Cálculo de escenarios aislado de la presentación de escritorio."""

from copy import deepcopy
from dataclasses import dataclass

from core.model.hydrology import rational_method
from core.simulation.simulator import Simulator


@dataclass(frozen=True)
class ScenarioComparison:
    scenario: int
    intensity: float
    rainfall_flow: float
    sink_volume: float
    critical_count: int
    overload_count: int
    overflow_volume: float


def compare_scenarios(graph, total_ticks, delta_t_seconds, *, target_tick=None):
    """Compara copias de la red en el paso indicado o al final por defecto."""
    tick = total_ticks if target_tick is None else target_tick
    return ScenarioTimeline(graph, total_ticks, delta_t_seconds).extend(tick)[tick]


class ScenarioTimeline:
    """Avanza escenarios independientes y devuelve los resultados nuevos por instante."""

    def __init__(self, graph, total_ticks, delta_t_seconds):
        self.total_ticks = total_ticks
        self.next_tick = 0
        self.scenarios = []
        for scenario, info in sorted(graph.scenarios.items()):
            simulator = Simulator(deepcopy(graph), scenario, total_ticks, delta_t_seconds)
            simulator.reset()
            intensity = info['intensity_mmh']
            rainfall = rational_method(graph.runoff_coefficient, intensity, graph.drainage_area)
            self.scenarios.append((simulator, intensity, rainfall))

    def extend(self, tick):
        if not isinstance(tick, int) or not 0 <= tick <= self.total_ticks:
            raise ValueError('El instante de comparación está fuera del período simulado.')
        results = {}
        for step in range(self.next_tick, tick + 1):
            rows = []
            for simulator, intensity, rainfall in self.scenarios:
                snapshot = simulator.step() if step else simulator.history.tail_data()
                rows.append(ScenarioComparison(
                    simulator.scenario, intensity, rainfall, snapshot.total_outflow,
                    len(snapshot.critical_pipes()), len(snapshot.overloaded_pipes()),
                    sum(state[1] for state in snapshot.node_states.values()),
                ))
            results[step] = rows
            self.next_tick = step + 1
        return results
