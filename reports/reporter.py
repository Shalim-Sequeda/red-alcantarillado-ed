"""
Generador de Reportes Técnicos.
Exporta análisis de la simulación a CSV.
Asignatura: Estructuras de Datos - Ciudad Bicentenario
"""

import csv
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core.model.hydrology import PRECIPITATION_SCENARIOS
from core.simulation.simulator import Simulator


def export_pipes_report(simulator: Simulator, output_path: str, tick: int | None = None):
    """
    Exporta un reporte CSV con el estado de todas las tuberías en un tick.
    """
    snapshot = (
        simulator.get_snapshot_at(tick)
        if tick is not None
        else simulator.history.tail_data()
    )
    if snapshot is None:
        print("[Reporte] No hay datos de simulación para exportar.")
        return

    scenario_info = getattr(simulator.graph, 'scenarios', PRECIPITATION_SCENARIOS).get(simulator.scenario, {})
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)

        # Encabezado del reporte
        writer.writerow(["# REPORTE DE SIMULACIÓN - RED DE ALCANTARILLADO CIUDAD BICENTENARIO"])
        writer.writerow(["# Generado:", timestamp])
        writer.writerow(["# Escenario:", simulator.scenario,
                          scenario_info.get("label", ""), scenario_info.get("condition", "")])
        writer.writerow(["# Tiempo (minutos):", snapshot.elapsed_seconds / 60])
        writer.writerow(["# Volumen total lluvia inyectado (acum.):", f"{snapshot.total_inflow:.2f} m³"])
        writer.writerow(["# Volumen total descargado en PTAR (acum.):", f"{snapshot.total_outflow:.2f} m³"])
        writer.writerow(["# Error conservación de masa:", f"{snapshot.mass_error:.4f}%"])
        writer.writerow(["# Eventos activos en Cola de Prioridad:", snapshot.pending_events])
        writer.writerow([])

        # Tabla de tuberías ordenadas por utilización
        sorted_pipes = simulator.get_critical_pipes_sorted(tick)
        writer.writerow(["TUBERÍA", "Q transportado (m³/s)", "Utilización (%)", "Demanda/capacidad (%)", "Estado de demanda", "Color de demanda", "Tramo", "Diámetro", "Longitud", "Capacidad"])
        for pipe_id, q, util, color in sorted_pipes:
            pipe_obj = simulator.graph.get_pipe(pipe_id)
            if pipe_obj:
                from_to = f"{pipe_obj.from_node}->{pipe_obj.to_node}"
                q_max = pipe_obj.q_max
                diam = pipe_obj.diameter * 100  # a cm
                length = pipe_obj.length
            else:
                from_to = "?"
                q_max = 0
                diam = 0
                length = 0

            if util <= 25:
                estado = "Baja utilización"
            elif util <= 50:
                estado = "Utilización moderada"
            elif util <= 75:
                estado = "Utilización alta"
            elif util <= 100:
                estado = "Cercana al límite"
            else:
                estado = "SOBRECARGA"

            utilization = pipe_obj.transport_utilization(q) if pipe_obj else 0.0
            writer.writerow([
                pipe_id, f"{q:.6f}", f"{utilization:.2f}", f"{util:.2f}", estado, color,
                from_to, f"D={diam:.1f}cm", f"L={length:.1f}m", f"Q_max={q_max:.4f}"
            ])

    print(f"[Reporte] Exportado a: {output_path}")


def export_full_history(simulator: Simulator, output_path: str):
    """
    Exporta el historial completo de la simulación (todos los ticks) a CSV.
    """
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Tiempo (min)", "Vol_in_acum (m³)", "Vol_out_acum (m³)",
                          "Error Masa (%)", "Tuberías Sobrecargadas", "Eventos Cola"])

        for snapshot in simulator.history:
            overloaded = len(snapshot.overloaded_pipes())
            writer.writerow([
                snapshot.elapsed_seconds / 60,
                f"{snapshot.total_inflow:.2f}",
                f"{snapshot.total_outflow:.2f}",
                f"{snapshot.mass_error:.4f}",
                overloaded,
                snapshot.pending_events,
            ])

    print(f"[Reporte] Historial completo exportado a: {output_path}")


def print_summary(simulator: Simulator):
    """Imprime un resumen en consola del estado actual de la simulación."""
    snap = simulator.history.tail_data()
    if snap is None:
        print("Sin datos de simulación.")
        return

    scenario_info = PRECIPITATION_SCENARIOS.get(simulator.scenario, {})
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
