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
    if not isinstance(tick, int) or not 0 <= tick <= total_ticks:
        raise ValueError('El instante de comparación está fuera del período simulado.')
    results = []
    for scenario, info in sorted(graph.scenarios.items()):
        simulator = Simulator(deepcopy(graph), scenario, total_ticks, delta_t_seconds)
        simulator.reset()
        for _ in range(tick):
            simulator.step()
        snapshot = simulator.history.tail_data()
        results.append(ScenarioComparison(
            scenario, info['intensity_mmh'],
            rational_method(graph.runoff_coefficient, info['intensity_mmh'], graph.drainage_area),
            snapshot.total_outflow, len(snapshot.critical_pipes()), len(snapshot.overloaded_pipes()),
            sum(state[1] for state in snapshot.node_states.values()),
        ))
    return results
