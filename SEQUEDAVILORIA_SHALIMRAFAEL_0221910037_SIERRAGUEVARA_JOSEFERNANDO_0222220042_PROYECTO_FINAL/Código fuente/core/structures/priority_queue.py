# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""
Estructura de Datos: Cola de Prioridad / Min-Heap - Implementación propia.
Usada en: Simulación por eventos discretos (Discrete-Event Simulation),
          Algoritmo de Dijkstra para ruta crítica.
"""


class PriorityQueue:
    """
    Cola de Prioridad implementada como Min-Heap binario sobre un arreglo.
    El elemento con MENOR prioridad (valor numérico) es extraído primero.
    Complejidad: push O(log n) | pop O(log n) | peek O(1)
    """

    def __init__(self):
        self._heap = []  # Lista Python que actúa como arreglo del heap

    # Propiedades del heap binario (índices basados en 0)

    @staticmethod
    def _parent(i):
        return (i - 1) // 2

    @staticmethod
    def _left(i):
        return 2 * i + 1

    @staticmethod
    def _right(i):
        return 2 * i + 2

    def _swap(self, i, j):
        self._heap[i], self._heap[j] = self._heap[j], self._heap[i]

    # Operaciones principales

    def push(self, priority, item):
        """
        Inserta (priority, item) en el heap.
        La comparación se hace por priority (número menor = mayor prioridad).
        O(log n).
        """
        self._heap.append((priority, item))
        self._sift_up(len(self._heap) - 1)

    def pop(self):
        """
        Extrae y retorna (priority, item) con menor prioridad.
        Lanza IndexError si está vacío. O(log n).
        """
        if self.is_empty():
            raise IndexError("pop() sobre una cola de prioridad vacía")
        # Intercambiar raíz con el último elemento y reducir heap
        self._swap(0, len(self._heap) - 1)
        priority, item = self._heap.pop()
        if not self.is_empty():
            self._sift_down(0)
        return priority, item

    def peek(self):
        """Retorna (priority, item) del mínimo sin extraerlo. O(1)."""
        if self.is_empty():
            raise IndexError("peek() sobre una cola de prioridad vacía")
        return self._heap[0]

    def is_empty(self):
        """Retorna True si no hay elementos."""
        return len(self._heap) == 0

    def size(self):
        """Retorna el número de elementos."""
        return len(self._heap)

    # Operaciones internas del heap

    def _sift_up(self, i):
        """Flota el elemento en la posición i hacia arriba hasta su lugar correcto."""
        while i > 0:
            p = self._parent(i)
            if self._heap[i][0] < self._heap[p][0]:
                self._swap(i, p)
                i = p
            else:
                break

    def _sift_down(self, i):
        """Hunde el elemento en la posición i hacia abajo hasta su lugar correcto."""
        n = len(self._heap)
        while True:
            smallest = i
            left = self._left(i)
            right = self._right(i)

            if left < n and self._heap[left][0] < self._heap[smallest][0]:
                smallest = left
            if right < n and self._heap[right][0] < self._heap[smallest][0]:
                smallest = right

            if smallest != i:
                self._swap(i, smallest)
                i = smallest
            else:
                break

    def __len__(self):
        return len(self._heap)

    def __repr__(self):
        return f"PriorityQueue(size={len(self._heap)}, min={self._heap[0] if self._heap else None})"
