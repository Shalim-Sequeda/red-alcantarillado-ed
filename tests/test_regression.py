"""Regresiones de caudal, tránsito, balance y lectura de datos."""
import copy
import csv
import unittest

from openpyxl import load_workbook

from core.model.loader import load_graph
from core.model.node import Node
from core.model.pipe import Pipe
from core.simulation.comparison import compare_scenarios
from core.simulation.simulator import Simulator
from core.structures.graph import DirectedGraph


def small_graph():
    graph = DirectedGraph()
    graph.sources, graph.sink = ['1'], '31'
    graph.runoff_coefficient, graph.drainage_area = 1.0, 1.0
    graph.scenarios = {1: {'intensity_mmh': 1000}}
    graph.add_node(Node('1', is_source=True))
    graph.add_node(Node('31', is_sink=True))
    graph.add_pipe(Pipe('P1', '1', '31', 0.3, 1, q_max=1.0))
    return graph


class SimulationRegression(unittest.TestCase):
    def test_comparison_uses_selected_tick(self):
        graph = load_graph('DataSetBicentenario.xlsx')
        at_start = compare_scenarios(graph, 120, 60, target_tick=0)
        at_minute_20 = compare_scenarios(graph, 120, 60, target_tick=20)
        at_minute_35 = compare_scenarios(graph, 120, 60, target_tick=35)
        self.assertTrue(all(r.sink_volume == r.overflow_volume == 0 for r in at_start))
        self.assertEqual(at_minute_20, compare_scenarios(graph, 20, 60))
        self.assertGreater(at_minute_35[2].overflow_volume, at_minute_20[2].overflow_volume)

    def test_all_pipe_identifiers_and_directed_endpoints(self):
        workbook = load_workbook('DataSetBicentenario.xlsx', read_only=True, data_only=True)
        try:
            excel = [(str(row[8]), str(row[0]), str(row[1]))
                     for row in workbook['Pipe(s)'].iter_rows(min_row=2, values_only=True)
                     if row[8] is not None]
        finally:
            workbook.close()
        with open('DataSetBicentenario.csv', encoding='utf-8-sig', newline='') as source:
            csv_rows = [(row['PIPE'], row['From(i)'], row['To(i)'])
                        for row in csv.DictReader(source) if row['PIPE']]
        self.assertEqual(len(excel), 59)
        self.assertEqual(len({pipe_id for pipe_id, _, _ in excel}), 59)
        self.assertCountEqual(excel, csv_rows)
        for path in ('DataSetBicentenario.xlsx', 'DataSetBicentenario.csv'):
            graph = load_graph(path)
            self.assertCountEqual(excel, [(p.pipe_id, p.from_node, p.to_node) for p in graph.all_pipes()])

    def test_excel_and_csv_capacity(self):
        for path in ('DataSetBicentenario.xlsx', 'DataSetBicentenario.csv'):
            pipe = load_graph(path).get_pipe('P57')
            self.assertAlmostEqual(pipe.diameter, 0.3048)
            self.assertAlmostEqual(pipe.q_max, 0.08743094957123158)

    def test_one_step_overload_transit_and_balance(self):
        sim = Simulator(small_graph(), scenario=1, total_ticks=3)
        sim.reset()
        first = sim.step()
        self.assertAlmostEqual(first.total_inflow, 0.00278 * 1000 * 60)
        self.assertEqual(first.total_outflow, 0)
        self.assertAlmostEqual(first.pipe_states['P1'][0], 1.0)
        self.assertAlmostEqual(first.pipe_states['P1'][1], 278.0)
        self.assertEqual(sim.graph.get_pipe('P1').transport_utilization(first.pipe_states['P1'][0]), 100)
        self.assertEqual(first.overloaded_pipes()[0][0], 'P1')
        self.assertAlmostEqual(first.transit_volume, 60.0)
        self.assertLess(first.mass_error, 1e-10)
        second = sim.step()
        self.assertAlmostEqual(second.total_outflow, 60.0)
        self.assertLess(second.mass_error, 1e-10)

    def test_timestep_and_repeatability(self):
        def run():
            sim = Simulator(small_graph(), 1, total_ticks=4, delta_t_seconds=30)
            sim.run_all()
            return [(s.total_inflow, s.total_outflow, s.mass_error) for s in sim.history]
        self.assertEqual(run(), run())
        self.assertAlmostEqual(run()[-1][0], 2.78 * 120)

    def test_comparison_copy_is_independent(self):
        graph = small_graph()
        sim = Simulator(graph, 1, 3)
        sim.reset(); sim.step()
        before = list(graph.get_pipe('P1').transit_buffer)
        other = Simulator(copy.deepcopy(graph), 1, 3)
        other.run_all()
        self.assertEqual(before, graph.get_pipe('P1').transit_buffer)
        result = compare_scenarios(graph, 3, 60)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].scenario, 1)
        self.assertEqual(before, graph.get_pipe('P1').transit_buffer)

    def test_invalid_time(self):
        with self.assertRaises(ValueError):
            Simulator(small_graph(), 1, 0)
        with self.assertRaises(ValueError):
            Simulator(small_graph(), 1, 1, 0)

    def test_convergence_and_divergence(self):
        graph = DirectedGraph()
        graph.sources, graph.sink = ['1', '2'], '31'
        graph.runoff_coefficient, graph.drainage_area = 1, 2
        graph.scenarios = {1: {'intensity_mmh': 100}}
        for nid in ('1', '2', 'J', '31'):
            graph.add_node(Node(nid, is_source=nid in graph.sources, is_sink=nid == '31'))
        for pid, source, target, cap in [('P1', '1', 'J', 1), ('P2', '2', 'J', 1),
                                          ('P3', 'J', '31', 1), ('P4', 'J', '31', 3)]:
            graph.add_pipe(Pipe(pid, source, target, 0.3, 1, q_max=cap))
        sim = Simulator(graph, 1, 3)
        sim.reset()
        sim.step()
        snapshot = sim.step()
        self.assertAlmostEqual(snapshot.node_states['J'][4], 0.556)
        self.assertAlmostEqual(snapshot.pipe_states['P3'][0], 0.139)
        self.assertAlmostEqual(snapshot.pipe_states['P4'][0], 0.417)
        self.assertLess(snapshot.mass_error, 1e-10)

    def test_bfs_and_dfs_can_match_or_differ(self):
        graph = load_graph('DataSetBicentenario.xlsx')
        bfs1, _ = graph.bfs('1')
        self.assertEqual(bfs1, graph.dfs('1'))
        bfs6, _ = graph.bfs('6')
        dfs6 = graph.dfs('6')
        self.assertNotEqual(bfs6, dfs6)
        self.assertEqual(set(bfs6), set(dfs6))


if __name__ == '__main__':
    unittest.main()
