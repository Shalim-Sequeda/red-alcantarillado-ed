# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""Pruebas de integración de la presentación Qt con el motor existente."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')

from PySide6.QtWidgets import QApplication, QPushButton

from gui.qt.window import HydroWindow


class QtIntegrationTests(unittest.TestCase):
    def test_critical_views_rank_usage_and_overload_separately(self):
        w = self.window
        for _ in range(30):
            w.advance()
        for tick in (30, 12, 0, 30):
            w.slider.setValue(tick)
            snapshot = w.controller.snapshot
            graph = w.controller.graph
            for criterion in ('utilization', 'overload'):
                w.critical_mode.setCurrentIndex(w.critical_mode.findData(criterion))
                scores = {}
                for pipe_id, (flow, demand, _) in snapshot.pipe_states.items():
                    usage = graph.get_pipe(pipe_id).transport_utilization(flow)
                    if criterion == 'utilization' and usage > 75:
                        scores[pipe_id] = usage
                    if criterion == 'overload' and demand > 100:
                        scores[pipe_id] = demand
                ids = [w.crit_table.item(row, 0).text() for row in range(w.crit_table.rowCount())]
                self.assertCountEqual(ids, scores.keys())
                self.assertEqual([scores[pipe_id] for pipe_id in ids], sorted(scores.values(), reverse=True))

    def test_comparison_follows_history_without_reactivation(self):
        w = self.window
        w.scenario.setCurrentIndex(0)
        for _ in range(12):
            w.advance()
        w.compare_button.click()
        self.assertEqual(w.comparison.item(1, 1).toolTip(), 'Escenario sin ejecutar')
        self.assertEqual(self.comparison_values(w)[1][1:], ('0.0', '0', '0.0'))
        w.scenario.setCurrentIndex(1)
        for _ in range(12):
            w.advance()
        self.assertFalse(w.compare_button.isEnabled())
        self.assertEqual(len(w.controller.session_runs()), 2)
        w.slider.setValue(9)
        results_at_nine = self.comparison_values(w)
        w.slider.setValue(12)
        self.assertNotEqual(self.comparison_values(w), results_at_nine)
        w.slider.setValue(9)
        self.assertEqual(self.comparison_values(w), results_at_nine)
        self.assertEqual(w.controller.simulator.current_tick, 12)

    def test_comparison_respects_runs_recorded_before_opening_analysis(self):
        w = self.window
        w.scenario.setCurrentIndex(1)
        for _ in range(12):
            w.advance()
        w.scenario.setCurrentIndex(2)
        for _ in range(30):
            w.advance()
        w.select_page('analysis')
        w.compare_button.click()
        self.assertEqual(self.comparison_values(w)[1][1:], ('—', '—', '—'))
        self.assertIn('12 min', w.comparison.item(1, 1).toolTip())
        self.assertNotEqual(self.comparison_values(w)[2][1], '—')
        w.slider.setValue(12)
        at_twelve = self.comparison_values(w)
        self.assertEqual(at_twelve[1][1], '6.5')
        for tick in (30, 2, 15, 12):
            w.slider.setValue(tick)
        self.assertEqual(self.comparison_values(w), at_twelve)

    @staticmethod
    def comparison_values(window):
        table = window.comparison
        return tuple(tuple(table.item(i, j).text() for j in range(4)) for i in range(table.rowCount()))

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = HydroWindow()
        self.assertIsNone(self.window.controller.graph)
        with patch('gui.qt.window.QFileDialog.getOpenFileName',
                   return_value=(str(Path(__file__).resolve().parents[2] / 'Documentación' / 'DataSetBicentenario.xlsx'), 'Red')):
            self.window.load_dialog()
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.app.processEvents()

    def test_navigation_selection_and_walks(self):
        w = self.window
        w.choose('node', '6')
        self.assertEqual(w.origin.currentText(), '6')
        w.select_page('topology')
        w.start_walk('BFS')
        breadth = list(w.walk)
        w.start_walk('DFS')
        depth = list(w.walk)
        self.assertNotEqual(breadth, depth)
        self.assertEqual(set(breadth), set(depth))
        w.clear_walk()
        w.route()
        self.assertTrue(w.canvas.route_pipes)

    def test_rainfall_indicator_follows_recorded_time(self):
        window = self.window
        window.scenario.setCurrentIndex(window.scenario.count() - 1)
        self.assertEqual(window.metrics['rain'].text(), '0.000 m³/s')
        self.assertEqual(window.metrics['mass'].text(), '—')
        window.advance()
        self.assertGreater(float(window.metrics['rain'].text().split()[0]), 0)
        self.assertNotEqual(window.metrics['mass'].text(), '—')
        window.history_step(-1)
        self.assertEqual(window.metrics['rain'].text(), '0.000 m³/s')
        self.assertEqual(window.metrics['mass'].text(), '—')

    def test_time_controls_and_loaded_values(self):
        w = self.window
        self.assertAlmostEqual(w.controller.graph.get_pipe('P57').diameter, 0.3048)
        w.duration.setValue(10)
        w.interval.setValue(30)
        self.assertTrue(w.reset())
        self.assertEqual(w.controller.simulator.total_ticks, 20)
        w.advance()
        self.assertEqual(w.controller.snapshot.tick, 1)
        w.history_step(-1)
        self.assertEqual(w.controller.snapshot.tick, 0)
        w.search.setText('P57')
        w.search_item()
        self.assertEqual(w.selected, ('pipe', 'P57'))

    def test_panel_and_window_sizes(self):
        w = self.window
        for width, height in ((1366, 768), (1920, 1080)):
            w.resize(width, height)
            self.app.processEvents()
            self.assertGreater(w.canvas.width(), 300)
            self.assertGreater(w.canvas.height(), 250)
        w.toggle_context()
        self.assertTrue(w.context.isHidden())
        w.toggle_context()
        self.assertFalse(w.context.isHidden())

    def test_map_tools_keep_space_and_work(self):
        w = self.window
        w.resize(1318, 768)
        self.app.processEvents()
        self.assertGreater(w.canvas.height(), 430)
        controls = {item.accessibleName(): item for item in w.map_tools.findChildren(QPushButton)}
        self.assertEqual(len(controls), 6)
        controls['Acercar el plano'].click()
        self.assertGreater(w.canvas.zoom, 1)
        controls['Ajustar red completa'].click()
        self.assertEqual(w.canvas.zoom, 1)
        controls['Mostrar u ocultar panel lateral'].click()
        self.assertTrue(w.context.isHidden())
        controls['Mostrar u ocultar panel lateral'].click()
        self.assertFalse(w.context.isHidden())

    def test_original_graph_geometry_and_connections(self):
        w = self.window
        w.resize(1318, 768)
        self.app.processEvents()
        w.canvas.grab()
        self.assertEqual(len(w.canvas._lines), 59)
        self.assertEqual(len(w.canvas._nodes), 46)
        self.assertCountEqual(
            w.canvas.visual_graph.edges(keys=True),
            [(p.from_node, p.to_node, p.pipe_id) for p in w.controller.graph.all_pipes()],
        )
        self.assertGreater(len(w.canvas._label_positions), 0)
        self.assertLessEqual(len(w.canvas._label_positions), 59)
        w.canvas.show_pipe_ids = False
        w.canvas.selected_item = ('pipe', 'P57')
        w.canvas.grab()
        self.assertEqual(set(w.canvas._label_positions), {'P57'})
        self.assertEqual(len(w.canvas._lines), 59)
        start = w.canvas._point((465, 455))
        horizontal = w.canvas._point((565, 455))
        vertical = w.canvas._point((465, 555))
        self.assertGreater(horizontal.x(), start.x())
        self.assertGreater(vertical.y(), start.y())

    def test_views_controls_and_csv_exports(self):
        w = self.window
        for page in ('simulation', 'topology', 'analysis', 'reports', 'settings'):
            w.select_page(page)
            self.assertEqual(w.pages.currentIndex(), w.page_index[page])
        self.assertTrue(w.canvas.show_pipe_ids)
        self.assertTrue(w.pipe_labels.isChecked())
        w.pipe_labels.click()
        self.assertFalse(w.canvas.show_pipe_ids)
        w.pipe_labels.click()
        self.assertTrue(w.canvas.show_pipe_ids)
        w.duration.setValue(10)
        w.interval.setValue(60)
        w.run_from_setup()
        self.assertTrue(w.timer.isActive())
        w.advance()
        w.pause_sim()
        self.assertEqual(w.controller.snapshot.tick, 1)
        with tempfile.TemporaryDirectory() as temp:
            for history in (False, True):
                path = Path(temp) / ('history.csv' if history else 'instant.csv')
                with patch('gui.qt.window.QFileDialog.getSaveFileName', return_value=(str(path), 'CSV')), \
                     patch('gui.qt.window.QMessageBox.information'):
                    w.export(history)
                self.assertTrue(path.is_file())
                self.assertGreater(path.stat().st_size, 0)


if __name__ == '__main__':
    unittest.main()
