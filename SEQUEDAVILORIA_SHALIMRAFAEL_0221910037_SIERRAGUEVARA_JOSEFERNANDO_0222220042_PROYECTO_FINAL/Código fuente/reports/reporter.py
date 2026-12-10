# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""Informes tabulares de la simulación para Excel y CSV."""

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from core.simulation.simulator import Simulator


def csv_value(value):
    if isinstance(value, float):
        return format(value, '.12g').replace('.', ',')
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r', '\n')):
        return "'" + value
    return value


def write_report(output_path, sheet_name, headers, rows, widths):
    if Path(output_path).suffix.lower() != '.xlsx':
        with open(output_path, 'w', newline='', encoding='utf-8-sig') as file:
            # Excel reconoce esta línea como configuración del separador.
            file.write('sep=;\r\n')
            writer = csv.writer(file, delimiter=';')
            writer.writerow(headers)
            writer.writerows([csv_value(value) for value in row] for row in rows)
        return

    book = Workbook()
    sheet = book.active
    sheet.title = sheet_name
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = 's'
            elif isinstance(cell.value, float):
                cell.number_format = '#,##0.00##'
    for column, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    for cell in sheet[1]:
        cell.alignment = Alignment(vertical='center', wrap_text=True)
    sheet.row_dimensions[1].height = 30
    sheet.freeze_panes = 'A2'
    sheet.sheet_view.showGridLines = False
    table = Table(displayName='Resultados', ref=sheet.dimensions)
    table.tableStyleInfo = TableStyleInfo(name='TableStyleMedium2', showRowStripes=True)
    sheet.add_table(table)
    book.save(output_path)


def scenario_label(simulator):
    scenarios = simulator.graph.scenarios
    return scenarios.get(simulator.scenario, {}).get('label', str(simulator.scenario))


def export_pipes_report(simulator: Simulator, output_path: str, tick: int | None = None):
    snapshot = simulator.history.tail_data() if tick is None else simulator.get_snapshot_at(tick)
    scenario = scenario_label(simulator)

    def rows():
        for pipe_id, flow, demand, _ in simulator.get_critical_pipes_sorted(snapshot.tick):
            pipe = simulator.graph.get_pipe(pipe_id)
            yield (scenario, snapshot.elapsed_seconds / 60, pipe_id, pipe.from_node, pipe.to_node,
                   flow, pipe.q_max, pipe.transport_utilization(flow), demand,
                   'Sobrecarga' if demand > 100 else 'En servicio', pipe.diameter, pipe.length)

    write_report(output_path, 'Tuberías', (
        'Escenario', 'Tiempo (min)', 'Tubería', 'Origen', 'Destino',
        'Caudal (m³/s)', 'Capacidad (m³/s)', 'Utilización (%)', 'Demanda / capacidad (%)',
        'Estado', 'Diámetro (m)', 'Longitud (m)',
    ), rows(), (24, 13, 12, 10, 10, 16, 17, 16, 21, 17, 15, 15))


def export_full_history(simulator: Simulator, output_path: str):
    scenario = scenario_label(simulator)
    rows = (
        (scenario, snap.elapsed_seconds / 60, snap.total_inflow, snap.total_outflow,
         sum(state[1] for state in snap.node_states.values()), snap.transit_volume,
         snap.mass_error, len(snap.overloaded_pipes()), snap.pending_events)
        for snap in simulator.history
    )
    write_report(output_path, 'Historial', (
        'Escenario', 'Tiempo (min)', 'Lluvia acumulada (m³)', 'Descarga PTAR (m³)',
        'Desborde acumulado (m³)', 'Volumen en tuberías (m³)', 'Error de balance (%)',
        'Tuberías sobrecargadas', 'Eventos en tránsito',
    ), rows, (24, 13, 23, 21, 23, 23, 21, 23, 21))


def export_session_history(runs, output_path):
    rows = (
        (number, Path(path).name, scenario_label(simulator), snap.elapsed_seconds / 60,
         snap.total_inflow, snap.total_outflow, sum(state[1] for state in snap.node_states.values()),
         snap.transit_volume, snap.mass_error, len(snap.overloaded_pipes()), snap.pending_events)
        for number, (path, simulator) in enumerate(runs, 1)
        for snap in simulator.history
    )
    write_report(output_path, 'Sesión', (
        'Corrida', 'Red', 'Escenario', 'Tiempo (min)', 'Lluvia acumulada (m³)',
        'Descarga PTAR (m³)', 'Desborde acumulado (m³)', 'Volumen en tuberías (m³)',
        'Error de balance (%)', 'Tuberías sobrecargadas', 'Eventos en tránsito',
    ), rows, (11, 26, 23, 13, 23, 21, 23, 23, 21, 23, 21))


def print_summary(simulator: Simulator):
    """Imprime un resumen en consola del estado actual de la simulación."""
    snap = simulator.history.tail_data()
    if snap is None:
        print("Sin datos de simulación.")
        return

    scenario_info = simulator.graph.scenarios.get(simulator.scenario, {})
    print("\n" + "=" * 60)
    print(f"  RESUMEN SIMULACIÓN - {scenario_info.get('label', '').upper()}")
    print("=" * 60)
    print(f"  Escenario  : {simulator.scenario} - {scenario_info.get('condition', '')}")
    print(f"  Tick actual: {snap.tick} minutos")
    print(f"  Q entrante : {snap.total_inflow:.6f} m³/s (acumulado)")
    print(f"  Q sumidero : {snap.total_outflow:.6f} m³/s (acumulado)")
    print(f"  Error masa : {snap.mass_error:.4f}%")
    print()

    critical = snap.critical_pipes(threshold=50.0)
    if critical:
        print(f"  Tuberías en alerta (>{50}%):")
        for pid, util in critical[:10]:
            bar = int(util / 5) * "█"
            status = "SOBRECARGA" if util > 100 else ("ROJO" if util > 75 else "NARANJA")
            print(f"    {pid:>5} [{bar:<20}] {util:6.1f}% [{status}]")
    else:
        print("  Sin tuberías en alerta.")
    print("=" * 60 + "\n")
