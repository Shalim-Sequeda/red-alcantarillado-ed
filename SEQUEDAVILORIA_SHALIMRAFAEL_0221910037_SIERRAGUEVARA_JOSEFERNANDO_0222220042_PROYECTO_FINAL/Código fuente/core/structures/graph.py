# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""
Grafo Dirigido con Listas de Adyacencia - Implementación propia.
Núcleo estructural del sistema de simulación de la red de alcantarillado.

Contiene:
  - Clase DirectedGraph : Grafo con nodos y aristas dirigidas.
  - Registros de nodos y tuberías en HashMap propio.
  - Verificación de conectividad, ciclos y orden topológico.

"""

import os
import sys

# Asegurar importaciones relativas desde cualquier punto de ejecución
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from core.model.node import Node
from core.model.pipe import Pipe
from core.structures.hash_map import HashMap
from core.structures.priority_queue import PriorityQueue
from core.structures.queue_ds import Queue
from core.structures.stack import Stack


class DirectedGraph:
    """
    Grafo Dirigido implementado con Listas de Adyacencia propias.

    Cada nodo mantiene:
        adj_out : Lista de Pipe salientes (aristas dirigidas hacia adelante).
        adj_in  : Lista de Pipe entrantes (para cálculos de balance de masa).

    Los nodos y tuberías se indexan en HashMaps propios para acceso O(1).
    """

    def __init__(self):
        # HashMap[node_id -> Node]
        self._nodes: HashMap = HashMap()
        # HashMap[pipe_id -> Pipe]
        self._pipes: HashMap = HashMap()

    # Construcción del grafo

    def add_node(self, node: Node):
        """Agrega un nodo al grafo. Si ya existe, lo reemplaza. O(1)."""
        self._nodes.put(node.node_id, node)

    def add_pipe(self, pipe: Pipe):
        """
        Agrega una tubería (arista dirigida) al grafo.
        Actualiza las listas adj_out del nodo origen y adj_in del nodo destino.
        Lanza KeyError si alguno de los nodos no existe. O(1).
        """
        from_node = self._nodes.get(pipe.from_node)
        to_node = self._nodes.get(pipe.to_node)

        if from_node is None:
            raise KeyError(f"Nodo origen '{pipe.from_node}' no existe en el grafo.")
        if to_node is None:
            raise KeyError(f"Nodo destino '{pipe.to_node}' no existe en el grafo.")

        from_node.adj_out.append(pipe)
        to_node.adj_in.append(pipe)
        self._pipes.put(pipe.pipe_id, pipe)

    def get_node(self, node_id) -> Node:
        """Retorna el nodo por su ID, o None si no existe. O(1)."""
        return self._nodes.get(str(node_id))

    def get_pipe(self, pipe_id) -> Pipe:
        """Retorna la tubería por su ID, o None si no existe. O(1)."""
        return self._pipes.get(pipe_id)

    def all_nodes(self):
        """Genera todos los nodos del grafo. O(n)."""
        return self._nodes.values()

    def all_pipes(self):
        """Genera todas las tuberías del grafo. O(m)."""
        return self._pipes.values()

    def node_count(self):
        """Número total de nodos."""
        return self._nodes.size()

    def pipe_count(self):
        """Número total de tuberías."""
        return self._pipes.size()

    # BFS: búsqueda en amplitud con cola propia

    def bfs(self, start_id):
        """
        Recorrido BFS desde el nodo start_id usando Cola propia.
        Retorna una lista de node_id en orden de visita.
        También calcula distancias topológicas desde el origen.

        Retorna:
            visited_order : Lista de node_id visitados.
            distances     : Diccionario {node_id: distancia (nº de aristas)}.
        """
        start_node = self.get_node(start_id)
        if start_node is None:
            raise KeyError(f"Nodo inicio '{start_id}' no existe en el grafo.")

        visited = HashMap()         # HashMap como conjunto de visitados
        visited.put(str(start_id), True)
        distances = HashMap()
        distances.put(str(start_id), 0)

        queue = Queue()
        queue.enqueue(str(start_id))

        visited_order = []

        while not queue.is_empty():
            current_id = queue.dequeue()
            visited_order.append(current_id)
            current_node = self.get_node(current_id)
            current_dist = distances.get(current_id, 0)

            for pipe in current_node.adj_out:
                neighbor_id = pipe.to_node
                if not visited.contains(neighbor_id):
                    visited.put(neighbor_id, True)
                    distances.put(neighbor_id, current_dist + 1)
                    queue.enqueue(neighbor_id)

        return visited_order, distances

    # DFS: búsqueda en profundidad con pila propia

    def dfs(self, start_id):
        """
        Recorrido DFS iterativo desde el nodo start_id usando Pila propia.
        Retorna una lista de node_id en orden de visita (pre-orden).
        """
        start_node = self.get_node(start_id)
        if start_node is None:
            raise KeyError(f"Nodo inicio '{start_id}' no existe en el grafo.")

        visited = HashMap()
        stack = Stack()
        stack.push(str(start_id))
        visited_order = []

        while not stack.is_empty():
            current_id = stack.pop()
            if visited.contains(current_id):
                continue
            visited.put(current_id, True)
            visited_order.append(current_id)

            current_node = self.get_node(current_id)
            # Iterar vecinos en orden inverso para mantener consistencia de visita
            for pipe in reversed(current_node.adj_out):
                if not visited.contains(pipe.to_node):
                    stack.push(pipe.to_node)

        return visited_order

    # Detección de ciclos mediante DFS

    def has_cycle(self):
        """
        Detecta si el grafo dirigido contiene algún ciclo.
        Usa DFS con tres estados: BLANCO (no visitado), GRIS (en pila),
        NEGRO (completamente procesado).
        Retorna True si hay ciclo, False si es un DAG.
        """
        WHITE, GRAY, BLACK = 0, 1, 2
        color = HashMap()
        for node_id in self._nodes:
            color.put(node_id, WHITE)

        def dfs_cycle(nid):
            color.put(nid, GRAY)
            node = self.get_node(nid)
            for pipe in node.adj_out:
                nb = pipe.to_node
                if color.get(nb) == GRAY:
                    return True       # Ciclo encontrado
                if color.get(nb) == WHITE and dfs_cycle(nb):
                    return True
            color.put(nid, BLACK)
            return False

        for node_id in list(self._nodes.keys()):
            if color.get(node_id) == WHITE and dfs_cycle(node_id):
                return True
        return False

    # Orden topológico mediante el algoritmo de Kahn

    def topological_sort(self):
        """
        Calcula el orden topológico del DAG usando el Algoritmo de Kahn.
        Basado en grados de entrada (in-degree).

        Retorna:
            Lista de node_id en orden topológico (de fuentes a sumidero).
            Lanza ValueError si se detecta un ciclo.
        """
        in_degree = HashMap()
        for node_id in self._nodes:
            in_degree.put(node_id, 0)

        for pipe in self._pipes.values():
            prev = in_degree.get(pipe.to_node, 0)
            in_degree.put(pipe.to_node, prev + 1)

        queue = Queue()
        for node_id in self._nodes:
            if in_degree.get(node_id, 0) == 0:
                queue.enqueue(node_id)

        topo_order = []
        while not queue.is_empty():
            nid = queue.dequeue()
            topo_order.append(nid)
            node = self.get_node(nid)
            for pipe in node.adj_out:
                new_degree = in_degree.get(pipe.to_node, 0) - 1
                in_degree.put(pipe.to_node, new_degree)
                if new_degree == 0:
                    queue.enqueue(pipe.to_node)

        if len(topo_order) != self._nodes.size():
            raise ValueError("El grafo contiene ciclos; el orden topológico no es posible.")

        return topo_order

    # Dijkstra - Ruta de mayor retardo temporal (usa PriorityQueue propia)

    def dijkstra_max_delay(self, start_id, end_id):
        """
        Encuentra la ruta con MAYOR tiempo de tránsito acumulado
        desde start_id hasta end_id usando una PriorityQueue propia (negando
        distancias para simular un max-heap con un min-heap).

        Retorna:
            path   : Lista de node_id desde start hasta end.
            delay  : Tiempo total de tránsito (en ticks de 1 minuto).
        """
        # Inicializar distancias con -infinito (buscamos máximo)
        dist = HashMap()
        prev = HashMap()
        for nid in self._nodes:
            dist.put(nid, float('-inf'))
        dist.put(str(start_id), 0.0)

        pq = PriorityQueue()
        pq.push(0.0, str(start_id))  # (prioridad negada, node_id)

        while not pq.is_empty():
            neg_d, uid = pq.pop()
            d = -neg_d
            if d < dist.get(uid, float('-inf')):
                continue
            node = self.get_node(uid)
            if node is None:
                continue
            for pipe in node.adj_out:
                vid = pipe.to_node
                new_dist = d + pipe.transit_steps
                if new_dist > dist.get(vid, float('-inf')):
                    dist.put(vid, new_dist)
                    prev.put(vid, uid)
                    pq.push(-new_dist, vid)

        # Reconstruir ruta
        path = []
        current = str(end_id)
        while prev.contains(current):
            path.append(current)
            current = prev.get(current)
        path.append(str(start_id))
        path.reverse()

        total_delay = dist.get(str(end_id), 0)
        return path, total_delay

    # MergeSort propio para ordenar tuberías críticas

    @staticmethod
    def merge_sort_pipes(pipes_list, key=lambda p: p.utilization, reverse=True):
        """
        Ordena una lista de tuberías usando MergeSort propio. O(n log n).
        Por defecto ordena de mayor a menor utilización.

        Parámetros:
            pipes_list : Lista de objetos Pipe.
            key        : Función de clave de comparación.
            reverse    : True para orden descendente.
        """
        if len(pipes_list) <= 1:
            return pipes_list[:]

        mid = len(pipes_list) // 2
        left = DirectedGraph.merge_sort_pipes(pipes_list[:mid], key, reverse)
        right = DirectedGraph.merge_sort_pipes(pipes_list[mid:], key, reverse)

        return DirectedGraph._merge(left, right, key, reverse)

    @staticmethod
    def _merge(left, right, key, reverse):
        result = []
        i = j = 0
        while i < len(left) and j < len(right):
            lv = key(left[i])
            rv = key(right[j])
            if (lv >= rv) if reverse else (lv <= rv):
                result.append(left[i])
                i += 1
            else:
                result.append(right[j])
                j += 1
        result.extend(left[i:])
        result.extend(right[j:])
        return result

    # Buscar rutas desde fuentes hasta sumidero

    def find_all_paths(self, source_id, sink_id):
        """
        Encuentra TODAS las rutas posibles del source_id al sink_id.
        Usa DFS con backtracking. Retorna lista de listas de node_id.
        """
        all_paths = []
        current_path = []

        def dfs_paths(node_id):
            current_path.append(node_id)
            if node_id == str(sink_id):
                all_paths.append(current_path[:])
            else:
                node = self.get_node(node_id)
                if node:
                    for pipe in node.adj_out:
                        if pipe.to_node not in current_path:  # Evitar ciclos
                            dfs_paths(pipe.to_node)
            current_path.pop()

        dfs_paths(str(source_id))
        return all_paths

    # Verificación de conectividad

    def is_connected_to_sink(self, source_id, sink_id):
        """
        Verifica si existe al menos un camino desde source_id hasta sink_id.
        Usa BFS. Retorna True si existe camino.
        """
        visited_order, _ = self.bfs(source_id)
        return str(sink_id) in visited_order

    # Reset del estado dinámico

    def reset_all_states(self):
        """Reinicia el estado dinámico de todos los nodos y tuberías."""
        for node in self._nodes.values():
            node.reset_state()
        for pipe in self._pipes.values():
            pipe.reset_state()

    # Representación

    def __repr__(self):
        return (
            f"DirectedGraph("
            f"nodos={self._nodes.size()}, "
            f"tuberías={self._pipes.size()})"
        )
