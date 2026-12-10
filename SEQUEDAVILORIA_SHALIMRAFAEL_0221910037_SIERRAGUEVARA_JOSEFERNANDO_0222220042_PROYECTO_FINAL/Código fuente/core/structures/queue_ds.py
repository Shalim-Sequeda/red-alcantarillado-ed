# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""
Estructura de Datos: Cola (Queue) - Implementación propia desde cero.
Usada en: BFS, propagación de eventos temporales por orden de llegada.
"""


class _QueueNode:
    """Nodo interno de la cola, implementado como lista enlazada."""

    def __init__(self, data):
        self.data = data
        self.next = None  # Apunta al siguiente nodo hacia el final


class Queue:
    """
    Cola (FIFO - First In, First Out) implementada con lista enlazada propia.
    Enqueue por el final, dequeue por el frente.
    Complejidad temporal: enqueue O(1) | dequeue O(1) | peek O(1)
    Complejidad espacial: O(n)
    """

    def __init__(self):
        self._front = None     # Primer nodo (siguiente en salir)
        self._rear = None      # Último nodo (recién insertado)
        self._size = 0

    # Operaciones principales

    def enqueue(self, item):
        """Agrega un elemento al final de la cola. O(1)."""
        new_node = _QueueNode(item)
        if self._rear is None:
            # Cola estaba vacía: front y rear apuntan al mismo nodo
            self._front = new_node
            self._rear = new_node
        else:
            self._rear.next = new_node
            self._rear = new_node
        self._size += 1

    def dequeue(self):
        """
        Extrae y retorna el elemento del frente.
        Lanza IndexError si la cola está vacía. O(1).
        """
        if self.is_empty():
            raise IndexError("dequeue() sobre una cola vacía")
        data = self._front.data
        self._front = self._front.next
        if self._front is None:
            # La cola quedó vacía: actualizar rear también
            self._rear = None
        self._size -= 1
        return data

    def peek(self):
        """
        Retorna el elemento del frente sin extraerlo. O(1).
        Lanza IndexError si la cola está vacía.
        """
        if self.is_empty():
            raise IndexError("peek() sobre una cola vacía")
        return self._front.data

    def is_empty(self):
        """Retorna True si la cola no tiene elementos. O(1)."""
        return self._front is None

    def size(self):
        """Retorna el número de elementos en la cola. O(1)."""
        return self._size

    def clear(self):
        """Vacía la cola completamente. O(1)."""
        self._front = None
        self._rear = None
        self._size = 0

    # Representación

    def __len__(self):
        return self._size

    def __repr__(self):
        elements = []
        current = self._front
        while current:
            elements.append(repr(current.data))
            current = current.next
        return f"Queue(front->[{', '.join(elements)}]<-rear, size={self._size})"
