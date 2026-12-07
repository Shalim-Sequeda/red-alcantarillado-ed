"""Ejecución de la simulación desde la línea de comandos."""

import os


def run_cli_simulation(scenario: int = 3, ticks: int = 60, file_path: str | None = None):
    """
    Ejecuta la simulación hidrológica en modo headless por consola.
    Imprime métricas de transporte, tuberías críticas y balance de masa.
    """
    from core.model.loader import load_graph, validate_graph
    from core.simulation.simulator import Simulator

    if ticks <= 0:
        raise ValueError("La duración debe ser mayor que cero")
    if file_path is None:
        file_path = os.path.join(os.path.dirname(__file__), "DataSetBicentenario.xlsx")
        if not os.path.exists(file_path):
            file_path = os.path.join(os.path.dirname(__file__), "DataSetBicentenario.csv")

    print("=" * 75)
    print("SISTEMA DE CONTROL Y SIMULACIÓN HIDRÁULICA · CIUDAD DEL BICENTENARIO")
    print(f"Modo: Consola (CLI Headless) · Archivo: {os.path.basename(file_path)}")
    print("=" * 75)

    graph = load_graph(file_path)
    if not validate_graph(graph):
        raise ValueError("La red no superó la validación")

    sc_info = graph.scenarios[scenario]
    print("\n[Parámetros de Simulación]")
    print(f"  Escenario: {scenario} - {sc_info['label']}")
    print(f"  Intensidad: {sc_info['intensity_mmh']} mm/h")
    print(f"  Duración: {ticks} minutos (intervalos discretos dt = 1 min)")

    sim = Simulator(graph, scenario=scenario, total_ticks=ticks)
    sim.reset()

    print(f"\nSimulando {ticks} minutos de transporte pluvial...")
    snap = None
    for t in range(1, ticks + 1):
        snap = sim.step()
        if t % 15 == 0 or t == ticks:
            print(f"  [t = {t:3d} min] Inflow acumulado: {snap.total_inflow:8.2f} m3 | Outflow PTAR: {snap.total_outflow:8.2f} m3 | Error masa: {snap.mass_error:.4f}%")

    print("\n" + "=" * 75)
    print("RESUMEN GENERAL DE RESULTADOS HIDRÁULICOS")
    print("=" * 75)
    v_transit = sum(sum(p.transit_buffer) for p in graph.all_pipes()) * 60.0
    v_stored = sum(n.storage for n in graph.all_nodes())
    v_overflow = sum(n.overflow for n in graph.all_nodes())

    print(f"Volumen Total Ingresado (Lluvia):    {snap.total_inflow:10.2f} m3")
    print(f"Volumen Evacuado a PTAR (Pozo 31):   {snap.total_outflow:10.2f} m3")
    print(f"Volumen Retenido en Conducciones:    {v_transit:10.2f} m3")
    print(f"Volumen Amortiguado en Pozos:        {v_stored:10.2f} m3")
    print(f"Volumen Desbordado en Superficie:    {v_overflow:10.2f} m3")
    print(f"Error de Conservación de Masa:       {snap.mass_error:10.4f}%")

    print("\n[Top 5 Tuberías Críticas (Mayor Utilización)]")
    print(f"{'Tubería':<10}{'Tramo':<15}{'Diámetro':<12}{'Q Actual':<12}{'Q Max':<12}{'Utilización':<12}")
    print("-" * 75)
    crit_pipes = sim.get_critical_pipes_sorted()[:5]
    for pid, q, util, _ in crit_pipes:
        pipe = graph.get_pipe(pid)
        tramo_str = f"{pipe.from_node} -> {pipe.to_node}" if pipe else "---"
        d_str = f"{pipe.diameter:.3f} m" if pipe else "---"
        q_max_str = f"{pipe.q_max:.4f}" if pipe else "---"
        print(f"{pid:<10}{tramo_str:<15}{d_str:<12}{q:<12.4f}{q_max_str:<12}{util:<10.1f}%")

    overloaded = snap.overloaded_pipes()
    print(f"\nTotal tramos en sobrecarga (>100% capacidad): {len(overloaded)}")
    if overloaded:
        print("Tuberías sobrecargadas:", ", ".join(pid for pid, _ in overloaded))
    print("=" * 75)
