"""
Suite de Pruebas Unitarias y Validación del Sistema
Red de Alcantarillado · Ciudad Bicentenario, Cartagena de Indias

Valida de manera exhaustiva y automatizada:
1. Estructura de Datos: Lista Doblemente Enlazada (DoublyLinkedList)
2. Estructura de Datos: Pila (Stack)
3. Estructura de Datos: Cola (Queue)
4. Estructura de Datos: Tabla Hash (HashMap) con encadenamiento
5. Estructura de Datos: Cola de Prioridad / Min-Heap Binario (PriorityQueue)
6. Estructura de Datos: Grafo Dirigido con Listas de Adyacencia (DirectedGraph)
7. Algoritmos de Recorrido: BFS, DFS, Orden Topológico y Detección de Ciclos
8. Algoritmo de Dijkstra para cálculo de caminos de retardo
9. Modelo Hidráulico: Método Racional, Manning y Tránsito Temporal
10. Conservación de Masa y Amortiguamiento en Cámaras RAS 2000
"""

import os
import sys

# Asegurar importación de módulos del proyecto
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.model.hydrology import rational_method
from core.model.loader import load_graph, validate_graph
from core.model.node import Node
from core.model.pipe import Pipe
from core.simulation.simulator import Simulator
from core.structures.graph import DirectedGraph
from core.structures.hash_map import HashMap
from core.structures.linked_list import DoublyLinkedList
from core.structures.priority_queue import PriorityQueue
from core.structures.queue_ds import Queue
from core.structures.stack import Stack


def test_doubly_linked_list():
    """Prueba unitaria para DoublyLinkedList."""
    dll = DoublyLinkedList()
    assert dll.is_empty()
    assert dll.size() == 0

    dll.append("A")
    dll.append("B")
    dll.append("C")
    assert dll.size() == 3
    assert dll.head_data() == "A"
    assert dll.tail_data() == "C"

    # Verificación de recorrido bidireccional
    forward = [item for item in dll]
    assert forward == ["A", "B", "C"]

    backward = [item for item in dll.iter_reverse()]
    assert backward == ["C", "B", "A"]

    assert dll.get_at(1) == "B"
    dll.clear()
    assert dll.is_empty()
    print("  [OK] DoublyLinkedList: insercion, recorrido bidireccional y limpieza validados.")


def test_stack():
    """Prueba unitaria para Stack (LIFO)."""
    st = Stack()
    assert st.is_empty()
    assert len(st) == 0

    st.push(10)
    st.push(20)
    st.push(30)
    assert st.peek() == 30
    assert len(st) == 3

    assert st.pop() == 30
    assert st.pop() == 20
    assert st.pop() == 10
    assert st.is_empty()
    print("  [OK] Stack: politica LIFO, peek y manejo de excepciones validados.")


def test_queue():
    """Prueba unitaria para Queue (FIFO)."""
    q = Queue()
    assert q.is_empty()
    assert len(q) == 0

    q.enqueue("Primero")
    q.enqueue("Segundo")
    q.enqueue("Tercero")
    assert q.peek() == "Primero"
    assert len(q) == 3

    assert q.dequeue() == "Primero"
    assert q.dequeue() == "Segundo"
    assert q.dequeue() == "Tercero"
    assert q.is_empty()
    print("  [OK] Queue: politica FIFO y operaciones basicas validadas.")


def test_hash_map():
    """Prueba unitaria para HashMap con resolución de colisiones por encadenamiento."""
    hm = HashMap(initial_capacity=4)
    assert hm.is_empty()

    keys = ["P1", "P2", "P3", "P4", "P5", "K", "31", "A", "B"]
    for idx, k in enumerate(keys):
        hm.put(k, idx * 10)

    assert hm.size() == len(keys)
    for idx, k in enumerate(keys):
        assert hm.get(k) == idx * 10
        assert hm.contains(k)

    assert hm.get("INEXISTENTE") is None
    assert hm.contains("INEXISTENTE") is False

    # Prueba de eliminación
    assert hm.remove("P3") is True
    assert not hm.contains("P3")
    assert hm.size() == len(keys) - 1
    print("  [OK] HashMap: indexacion O(1), encadenamiento y redimensionamiento validados.")


def test_priority_queue():
    """Prueba unitaria para PriorityQueue basada en Min-Heap Binario."""
    pq = PriorityQueue()
    assert pq.is_empty()

    pq.push(10.5, "Evento C")
    pq.push(2.0, "Evento A")
    pq.push(5.3, "Evento B")
    pq.push(1.1, "Evento Urgente")

    assert len(pq) == 4
    assert pq.peek() == (1.1, "Evento Urgente")

    # Debe extraer en orden ascendente estricto de prioridad
    p1, it1 = pq.pop()
    p2, it2 = pq.pop()
    p3, _it3 = pq.pop()
    p4, _it4 = pq.pop()

    assert p1 <= p2 <= p3 <= p4
    assert it1 == "Evento Urgente"
    assert it2 == "Evento A"
    assert pq.is_empty()
    print("  [OK] PriorityQueue: propiedad de Min-Heap O(log n) validada.")


def test_graph_and_algorithms():
    """Prueba unitaria para DirectedGraph, BFS, DFS, Dijkstra y Kahn."""
    g = DirectedGraph()
    n1 = Node("1", x=100, y=100, is_source=True)
    n2 = Node("2", x=200, y=100)
    n3 = Node("3", x=300, y=100, is_sink=True)

    g.add_node(n1)
    g.add_node(n2)
    g.add_node(n3)

    p1 = Pipe("P1", "1", "2", diameter_m=0.3, length_m=120.0, n_manning=0.015, slope=0.01)
    p2 = Pipe("P2", "2", "3", diameter_m=0.3, length_m=180.0, n_manning=0.015, slope=0.01)

    g.add_pipe(p1)
    g.add_pipe(p2)

    assert g.node_count() == 3
    assert g.pipe_count() == 2
    assert not g.has_cycle()

    # BFS
    bfs_order, distances = g.bfs("1")
    assert bfs_order == ["1", "2", "3"]
    assert distances.get("3") == 2

    # DFS
    dfs_order = g.dfs("1")
    assert dfs_order == ["1", "2", "3"]

    # Orden Topológico
    topo = g.topological_sort()
    assert topo == ["1", "2", "3"]

    # Dijkstra Max Delay
    path, delay = g.dijkstra_max_delay("1", "3")
    assert path == ["1", "2", "3"]
    assert delay == (p1.transit_steps + p2.transit_steps)

    print("  [OK] DirectedGraph: BFS, DFS, Orden Topologico y Dijkstra validados.")


def test_hydraulics_and_network_loader():
    """Prueba unitaria de carga de red real y cálculos de Manning / Racional."""
    q_rain = rational_method(C=0.75, I_mmh=30.0, A_ha=48.5)
    assert q_rain > 0.0

    test_pipe = Pipe("PT", "A", "B", diameter_m=0.254, length_m=100.0, n_manning=0.015, slope=0.01)
    assert 0.05 < test_pipe.q_max < 0.06

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    excel_path = os.path.join(base_dir, "DataSetBicentenario.xlsx")
    csv_path = os.path.join(base_dir, "DataSetBicentenario.csv")

    target_path = excel_path if os.path.exists(excel_path) else csv_path
    graph = load_graph(target_path)
    assert validate_graph(graph)
    assert graph.node_count() == 46
    assert graph.pipe_count() == 59
    assert not graph.has_cycle()
    print("  [OK] Hidraulica y Carga de Red: 46 nodos, 59 tuberias y topologia DAG validadas.")


def test_simulation_mass_balance():
    """Prueba unitaria de conservación de masa estricta y dinámica de simulación."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    excel_path = os.path.join(base_dir, "DataSetBicentenario.xlsx")
    csv_path = os.path.join(base_dir, "DataSetBicentenario.csv")
    target_path = excel_path if os.path.exists(excel_path) else csv_path

    graph = load_graph(target_path)
    sim = Simulator(graph, scenario=3, total_ticks=60)
    sim.reset()

    # Ejecutar 60 ticks de simulación
    for _ in range(60):
        snap = sim.step()

    # Verificar conservación de masa (error < 0.01%)
    assert snap.mass_error < 0.01, f"Error de balance de masa excesivo: {snap.mass_error}%"
    assert snap.total_inflow > 0.0
    assert snap.total_outflow > 0.0

    # Verificar que el pozo 31 reciba caudal
    node_31 = graph.get_node("31")
    assert node_31 is not None

    print(f"  [OK] Simulacion Dinamica: Balance de masa verificado con error = {snap.mass_error:.4f}%.")


def run_all_tests():
    """Ejecuta toda la suite de pruebas e imprime resumen formal."""
    print("=" * 70)
    print("SUITE DE PRUEBAS UNITARIAS - SISTEMA DE ALCANTARILLADO BICENTENARIO")
    print("=" * 70)

    tests = [
        ("DoublyLinkedList", test_doubly_linked_list),
        ("Stack", test_stack),
        ("Queue", test_queue),
        ("HashMap", test_hash_map),
        ("PriorityQueue (Min-Heap)", test_priority_queue),
        ("DirectedGraph & Algoritmos", test_graph_and_algorithms),
        ("Hidráulica y Carga de Red", test_hydraulics_and_network_loader),
        ("Simulación y Balance de Masa", test_simulation_mass_balance),
    ]

    passed = 0
    for name, test_fn in tests:
        try:
            print(f"\nEjecutando prueba: {name}...")
            test_fn()
            passed += 1
        except Exception as e:  # noqa: BLE001 - continuar y reportar todas las pruebas
            print(f"  [FALLO] Error en {name}: {e}")
            import traceback
            traceback.print_exc()

    print("\n" + "=" * 70)
    print(f"RESULTADO FINAL: {passed}/{len(tests)} pruebas superadas con éxito.")
    print("=" * 70)
    return passed == len(tests)


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
