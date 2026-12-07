"""Adaptador entre la interfaz Qt y el motor académico existente."""
from pathlib import Path

from core.model.loader import load_graph, validate_graph
from core.simulation.simulator import Simulator


class SimulationController:
    def __init__(self):
        self.graph = None
        self.simulator = None
        self.snapshot = None
        self.path = None
        self.completed_runs = []

    def load(self, path):
        graph=load_graph(str(path))
        if not validate_graph(graph):
            raise ValueError('La red no supera la validación de conectividad y ciclos.')
        sim=Simulator(graph,scenario=3,total_ticks=120,delta_t_seconds=60)
        sim.reset()
        self.archive_run()
        self.graph,self.simulator,self.snapshot,self.path=graph,sim,sim.history.tail_data(),str(path)

    def load_default(self):
        root=Path(__file__).resolve().parents[2]
        self.load(root/'DataSetBicentenario.xlsx')

    def reset(self,scenario,duration,interval):
        if duration<=0 or interval<=0 or duration*60%interval:
            raise ValueError('La duración debe ser positiva y divisible por el intervalo.')
        sim=Simulator(self.graph, scenario=scenario,total_ticks=duration*60//interval,delta_t_seconds=interval)
        self.archive_run()
        sim.reset(); self.simulator=sim; self.snapshot=sim.history.tail_data()
        return self.snapshot

    def step(self):
        self.snapshot=self.simulator.step()
        return self.snapshot

    def at(self,tick):
        self.snapshot=self.simulator.get_snapshot_at(tick)
        return self.snapshot

    def archive_run(self):
        if self.simulator is not None and self.simulator.current_tick:
            self.completed_runs.append((self.path, self.simulator))

    def session_runs(self):
        runs = self.completed_runs.copy()
        if self.simulator is not None and self.simulator.current_tick:
            runs.append((self.path, self.simulator))
        return runs

    def scenario_runs(self):
        """Devuelve la corrida más reciente de cada escenario de la red activa."""
        runs = {}
        for _, sim in reversed(self.session_runs()):
            if sim.graph is self.graph:
                runs.setdefault(sim.scenario, sim)
        return runs

    def scenario_snapshots_at(self, elapsed_seconds, runs=None):
        results = {}
        for scenario, sim in (self.scenario_runs() if runs is None else runs).items():
            tick = elapsed_seconds / sim.DELTA_T_SECONDS
            if tick.is_integer() and tick <= sim.current_tick:
                results[scenario] = sim.get_snapshot_at(int(tick))
        return results
