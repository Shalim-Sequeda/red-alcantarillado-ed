# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""Comprobaciones con el archivo de red suministrado."""

import unittest
from pathlib import Path

from openpyxl import load_workbook

from core.model.loader import load_graph, validate_graph
from core.simulation.simulator import Simulator

DATASET = Path(__file__).resolve().parents[2] / "Documentación" / "DataSetBicentenario.xlsx"


class SimulationRegression(unittest.TestCase):
    def test_pipe_connections_match_excel(self):
        workbook = load_workbook(DATASET, read_only=True, data_only=True)
        try:
            rows = [
                (str(row[8]), str(row[0]), str(row[1]))
                for row in workbook["Pipe(s)"].iter_rows(min_row=2, values_only=True)
                if isinstance(row[8], str) and row[8].startswith("P") and row[8][1:].isdigit()
            ]
        finally:
            workbook.close()
        graph = load_graph(str(DATASET))
        self.assertEqual(len(rows), len({pipe_id for pipe_id, _, _ in rows}))
        self.assertCountEqual(rows, [(p.pipe_id, p.from_node, p.to_node) for p in graph.all_pipes()])
        self.assertTrue(validate_graph(graph))

    def test_bfs_and_dfs_reach_same_nodes(self):
        graph = load_graph(str(DATASET))
        for source in graph.sources:
            bfs, _ = graph.bfs(source)
            dfs = graph.dfs(source)
            self.assertEqual(set(bfs), set(dfs))

    def test_scenario_repeats_and_conserves_mass(self):
        def run():
            graph = load_graph(str(DATASET))
            simulator = Simulator(graph, scenario=3, total_ticks=60)
            simulator.reset()
            results = [simulator.step() for _ in range(60)]
            return [(state.total_inflow, state.total_outflow, state.mass_error) for state in results]

        first = run()
        second = run()
        self.assertEqual(first, second)
        self.assertTrue(all(abs(error) < 1e-8 for _, _, error in first))
        self.assertGreater(first[-1][1], 0)


if __name__ == "__main__":
    unittest.main()
