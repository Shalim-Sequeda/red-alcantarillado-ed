"""
Motor de Simulación Temporal - Discrete-Time Flow Simulation.
Orquesta la propagación del caudal a través de la red en pasos de tiempo
discretos (Δt = 1 minuto), registrando cada estado en la LinkedList histórica.

Incorpora:
  1. Motor de eventos discretos con Cola de Prioridad (Min-Heap propio).
  2. Amortiguamiento y retención física en cámaras de inspección (Pozos).
  3. Verificación exacta de balance de conservación de masa.

Asignatura: Estructuras de Datos - Ciudad Bicentenario
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import math

from core.model.hydrology import all_inflows, rational_method
from core.structures.graph import DirectedGraph
from core.structures.linked_list import DoublyLinkedList
from core.structures.priority_queue import PriorityQueue


class SimulationSnapshot:
    """
    Instantánea del estado completo de la red en un tick de tiempo.
    Se almacena en cada nodo de la LinkedList histórica.
    """

    def __init__(self, tick: int, pipe_states: dict, node_states: dict,
                 total_inflow: float, total_outflow: float, mass_error: float,
                 pending_events: int = 0, transit_volume: float = 0.0, elapsed_seconds: float = 0.0):
        self.tick = tick                          # Número de minuto
        self.pipe_states = pipe_states            # {pipe_id: (q, utilization, color)}
        self.node_states = node_states            # {node_id: (storage, overflow, level, fill_pct, in_rate, out_rate)}
        self.total_inflow = total_inflow          # Volumen total inyectado acumulado (m³)
        self.total_outflow = total_outflow        # Volumen total evacuado acumulado en PTAR (m³)
        self.mass_error = mass_error              # Error de conservación de masa (%)
        self.pending_events = pending_events      # Paquetes en tránsito en la Cola de Prioridad
        self.transit_volume = transit_volume
        self.elapsed_seconds = elapsed_seconds

    def critical_pipes(self, threshold=75.0):
        """
        Retorna lista de (pipe_id, utilization) con utilización > threshold.
        Ordenada de mayor a menor.
        """
        critical = [
            (pid, state[1])
            for pid, state in self.pipe_states.items()
            if state[1] > threshold
        ]
        critical.sort(key=lambda x: x[1], reverse=True)
        return critical

    def overloaded_pipes(self):
        """Retorna tuberías con utilización > 100%."""
        return self.critical_pipes(threshold=100.0)

    def __repr__(self):
        return (
            f"Snapshot(t={self.tick}min, "
            f"V_in={self.total_inflow:.2f}m³, "
            f"V_out={self.total_outflow:.2f}m³, "
            f"eventos_cola={self.pending_events}, "
            f"err={self.mass_error:.4f}%)"
        )


class Simulator:
    """
    Motor de simulación paso a paso de la red de alcantarillado.

    Implementa el Algoritmo de Simulación Temporal Discreta:
      1. Gestión de eventos discretos de arribo mediante Cola de Prioridad (Min-Heap).
      2. Inyección hidrológica en fuentes según el escenario de lluvia (Método Racional).
      3. Dinámica física de cámaras en pozos (almacenamiento útil y amortiguamiento).
      4. Distribución proporcional ponderada en bifurcaciones.
      5. Detección y contabilidad de sobrecargas/desbordes a rasante.
      6. Registro histórico cronológico en DoublyLinkedList.
    """

    DELTA_T_SECONDS = 60.0  # 1 minuto por tick (60 segundos)

    def __init__(self, graph: DirectedGraph, scenario: int = 1,
                 total_ticks: int = 120, delta_t_seconds: float = 60.0):
        if total_ticks < 1 or not math.isfinite(delta_t_seconds) or delta_t_seconds <= 0:
            raise ValueError("La duración y el intervalo deben ser positivos")
        self.graph = graph
        self.scenario = scenario
        self.total_ticks = total_ticks
        self.DELTA_T_SECONDS = float(delta_t_seconds)
        for pipe in graph.all_pipes():
            pipe.transit_steps = max(1, math.ceil(pipe.length / (pipe.velocity * self.DELTA_T_SECONDS)))
            pipe.reset_state()
        self.current_tick = 0
        self.is_running = False
        self.is_finished = False

        # Historial de estados: DoublyLinkedList de SimulationSnapshot
        self.history: DoublyLinkedList = DoublyLinkedList()

        # Motor de eventos discretos: Cola de Prioridad (Min-Heap propio)
        # Elementos: (tiempo_llegada_tick, (pipe_id, to_node_id, caudal_m3s))
        self.event_queue: PriorityQueue = PriorityQueue()

        # Caudal de entrada por nodo fuente en este escenario
        self._inflows = self._scenario_inflows(scenario)

        # Orden topológico para procesar nodos en secuencia de flujo hidráulico
        self._topo_order = graph.topological_sort()

        # Acumuladores de balance de masa volumétrico estricto (m³)
        self._total_volume_in = 0.0
        self._total_volume_out = 0.0

    # Control de simulación

    def _scenario_inflows(self, scenario):
        if not hasattr(self.graph, 'scenarios'):
            return all_inflows(scenario)
        if scenario not in self.graph.scenarios:
            raise ValueError(f"Escenario {scenario} no válido")
        sources = self.graph.sources
        q = rational_method(self.graph.runoff_coefficient, self.graph.scenarios[scenario]['intensity_mmh'], self.graph.drainage_area / len(sources))
        return {source: q for source in sources}

    def reset(self, scenario: int | None = None):
        """Reinicia la simulación al estado inicial (tick 0)."""
        if scenario is not None:
            self.scenario = scenario
            self._inflows = self._scenario_inflows(scenario)
        self.current_tick = 0
        self.is_running = False
        self.is_finished = False
        self.history.clear()
        self.event_queue = PriorityQueue()
        self._total_volume_in = 0.0
        self._total_volume_out = 0.0
        self.graph.reset_all_states()
        # Guardar snapshot inicial (estado en reposo)
        self.history.append(self._take_snapshot())

    def step(self):
        """
        Ejecuta UN tick de simulación (1 minuto).
        Retorna el SimulationSnapshot del tick actual.
        """
        if self.is_finished:
            return self.history.tail_data()

        self.current_tick += 1

        # 1. Procesar eventos de llegada en la Cola de Prioridad (Min-Heap)
        # Extraer todos los paquetes de agua agendados para este tick o anteriores
        arrivals = {}   # {node_id: caudal_que_llega_m3s}
        while not self.event_queue.is_empty() and self.event_queue.peek()[0] <= self.current_tick:
            _arr_tick, (_pipe_id, to_node, q_packet) = self.event_queue.pop()
            arrivals[to_node] = arrivals.get(to_node, 0.0) + q_packet

        # Sincronizar el avance en el buffer visual de cada tubería
        for pipe in self.graph.all_pipes():
            pipe.advance_tick()

        # 2. Procesar pozos de inspección en orden topológico (DAG)
        outflow_to_sink = 0.0
        for node_id in self._topo_order:
            node = self.graph.get_node(node_id)
            if node is None:
                continue

            # Caudal entrante proveniente de tuberías que llegaron
            q_incoming_pipes = arrivals.get(node_id, 0.0)

            # Caudal de lluvia si es nodo fuente
            q_rain = 0.0
            if node.is_source and node_id in self._inflows:
                q_rain = self._inflows[node_id]
                self._total_volume_in += q_rain * self.DELTA_T_SECONDS  # m³ acumulados

            # Caudal instantáneo total recibido
            total_inflow_rate = q_incoming_pipes + q_rain
            node.inflow_current = total_inflow_rate

            # Volumen total disponible en el pozo este tick:
            # Volumen que ingresó en este minuto + volumen ya represado en la cámara
            vol_available = (total_inflow_rate * self.DELTA_T_SECONDS) + node.storage
            q_available = vol_available / self.DELTA_T_SECONDS

            # Si es el sumidero final (PTAR de Punta Canoa)
            if node.is_sink:
                self._total_volume_out += vol_available
                outflow_to_sink += q_available
                node.outflow_current = q_available
                node.storage = 0.0
                node.instant_overflow = 0.0
                continue

            # Si es un nodo sin tuberías salientes (hoja anómala)
            if not node.adj_out:
                if vol_available <= node.max_storage:
                    node.storage = vol_available
                    node.instant_overflow = 0.0
                else:
                    spill = vol_available - node.max_storage
                    node.storage = node.max_storage
                    node.overflow += spill
                    node.instant_overflow = spill / self.DELTA_T_SECONDS
                node.outflow_current = 0.0
                continue

            # Capacidad total de evacuación saliente (suma de Q_max de tuberías)
            total_capacity = sum(p.q_max for p in node.adj_out)

            distributed_flow = 0.0
            for pipe in node.adj_out:
                # Fracción proporcional a la capacidad de cada tubería
                fraction = (pipe.q_max / total_capacity) if total_capacity > 0 else 0.0
                q_to_pipe = q_available * fraction
                accepted = pipe.inject(q_to_pipe)
                distributed_flow += accepted

                # Programar evento de llegada futura en la Cola de Prioridad (Min-Heap)
                if accepted > 0:
                    arr_time = self.current_tick + pipe.transit_steps
                    self.event_queue.push(arr_time, (pipe.pipe_id, pipe.to_node, accepted))

            node.outflow_current = distributed_flow
            vol_discharged = distributed_flow * self.DELTA_T_SECONDS

            # Volumen que no pudo ser evacuado por las tuberías este tick
            vol_remaining = max(0.0, vol_available - vol_discharged)

            # Dinámica física del Pozo: Almacenamiento en cámara útil vs Desborde a calle
            if vol_remaining <= node.max_storage:
                node.storage = vol_remaining
                node.instant_overflow = 0.0
            else:
                spill = vol_remaining - node.max_storage
                node.storage = node.max_storage
                node.overflow += spill
                node.instant_overflow = spill / self.DELTA_T_SECONDS

        # 3. Balance de masa y snapshot
        snapshot = self._take_snapshot(outflow_to_sink)
        self.history.append(snapshot)

        if self.current_tick >= self.total_ticks:
            self.is_finished = True

        return snapshot

    def run_all(self, on_tick_callback=None):
        """
        Ejecuta todos los ticks hasta total_ticks.
        Si se proporciona on_tick_callback, lo llama con cada snapshot.
        """
        self.reset()
        for _ in range(self.total_ticks):
            snap = self.step()
            if on_tick_callback:
                on_tick_callback(snap)
        return self.history

    # Snapshot y Conservación de Masa

    def _take_snapshot(self, outflow_this_tick: float = 0.0) -> SimulationSnapshot:
        """
        Captura el estado actual de todas las tuberías y nodos con balance volumétrico estricto.
        """
        pipe_states = {}
        for pipe in self.graph.all_pipes():
            pipe_states[pipe.pipe_id] = (
                pipe.q_current,
                pipe.utilization,
                pipe.color(),
            )

        node_states = {}
        for node in self.graph.all_nodes():
            node_states[node.node_id] = (
                node.storage,
                node.overflow,
                node.water_level(),
                node.fill_percentage(),
                node.inflow_current,
                node.outflow_current,
            )

        # Calcular balance estricto de conservación de masa (m³)
        total_in_transit = sum(
            sum(p.transit_buffer) for p in self.graph.all_pipes()
        ) * self.DELTA_T_SECONDS

        total_stored = sum(
            node.storage for node in self.graph.all_nodes()
        )

        total_overflow = sum(
            node.overflow for node in self.graph.all_nodes()
        )

        expected_balance = self._total_volume_in
        actual_balance = self._total_volume_out + total_in_transit + total_stored + total_overflow
        mass_error = 0.0
        if expected_balance > 0:
            mass_error = abs(expected_balance - actual_balance) / expected_balance * 100.0

        return SimulationSnapshot(
            tick=self.current_tick,
            pipe_states=pipe_states,
            node_states=node_states,
            total_inflow=self._total_volume_in,
            total_outflow=self._total_volume_out,
            mass_error=mass_error,
            pending_events=self.event_queue.size(),
            transit_volume=total_in_transit,
            elapsed_seconds=self.current_tick * self.DELTA_T_SECONDS,
        )

    # Navegación en el historial (DoublyLinkedList)

    def get_snapshot_at(self, tick: int) -> SimulationSnapshot:
        """Retorna el snapshot del tick solicitado (0-based). O(n)."""
        if tick < 0 or tick >= self.history.size():
            raise IndexError(f"Tick {tick} fuera del rango registrado.")
        return self.history.get_at(tick)

    def apply_snapshot(self, snapshot: SimulationSnapshot):
        """
        Aplica un snapshot histórico al grafo para visualizarlo.
        """
        for pipe in self.graph.all_pipes():
            if pipe.pipe_id in snapshot.pipe_states:
                q, util, _ = snapshot.pipe_states[pipe.pipe_id]
                pipe.q_current = q
                pipe.utilization = util

        for node in self.graph.all_nodes():
            if node.node_id in snapshot.node_states:
                st, ov, _lvl, _fill, inf, outf = snapshot.node_states[node.node_id]
                node.storage = st
                node.overflow = ov
                node.inflow_current = inf
                node.outflow_current = outf

    # Resumen de resultados (MergeSort propio)

    def get_critical_pipes_sorted(self, tick: int | None = None) -> list:
        """
        Retorna lista de tuberías ordenadas de mayor a menor utilización,
        usando el snapshot del tick indicado (o el último).
        """
        if tick is None:
            snapshot = self.history.tail_data()
        else:
            snapshot = self.get_snapshot_at(tick)

        if snapshot is None:
            return []

        pipes_data = [
            (pid, state[0], state[1], state[2])
            for pid, state in snapshot.pipe_states.items()
        ]

        class _FakePipe:
            def __init__(self, pid, q, util, color):
                self.pipe_id = pid
                self.q_current = q
                self.utilization = util
                self._color = color

        fake_pipes = [_FakePipe(*d) for d in pipes_data]
        sorted_pipes = DirectedGraph.merge_sort_pipes(
            fake_pipes, key=lambda p: p.utilization, reverse=True
        )
        return [(p.pipe_id, p.q_current, p.utilization, p._color) for p in sorted_pipes]

    def __repr__(self):
        return (
            f"Simulator(escenario={self.scenario}, tick={self.current_tick}/{self.total_ticks}, "
            f"eventos_cola={self.event_queue.size()}, "
            f"snapshots={self.history.size()})"
        )
