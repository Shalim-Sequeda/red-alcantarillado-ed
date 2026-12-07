"""Adaptador entre la interfaz Qt y el motor académico existente."""
import copy
from pathlib import Path

from core.model.loader import load_graph, validate_graph
from core.simulation.simulator import Simulator


class SimulationController:
    def __init__(self):
        self.graph = None
        self.simulator = None
        self.snapshot = None
        self.path = None

    def load(self, path):
        graph=load_graph(str(path))
        if not validate_graph(graph):
            raise ValueError('La red no supera la validación de conectividad y ciclos.')
        sim=Simulator(graph,scenario=3,total_ticks=120,delta_t_seconds=60)
        sim.reset()
        self.graph,self.simulator,self.snapshot,self.path=graph,sim,sim.history.tail_data(),str(path)

    def load_default(self):
        root=Path(__file__).resolve().parents[2]
        self.load(root/'DataSetBicentenario.xlsx')

    def reset(self,scenario,duration,interval):
        if duration<=0 or interval<=0 or duration*60%interval:
            raise ValueError('La duración debe ser positiva y divisible por el intervalo.')
        sim=Simulator(self.graph, scenario=scenario,total_ticks=duration*60//interval,delta_t_seconds=interval)
        sim.reset(); self.simulator=sim; self.snapshot=sim.history.tail_data()
        return self.snapshot

    def step(self):
        self.snapshot=self.simulator.step()
        return self.snapshot

    def at(self,tick):
        self.snapshot=self.simulator.get_snapshot_at(tick)
        return self.snapshot

    def comparison_graph(self):
        return copy.deepcopy(self.graph)
