# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""
Estructura de Datos: Pila (Stack) - Implementación propia desde cero.
Usada en: DFS iterativo, reconstrucción de rutas, deshacer/rehacer estados.
"""


class _StackNode:
    """Nodo interno de la pila, implementado como lista enlazada."""

    def __init__(self, data):
        self.data = data
        self.next = None  # Apunta al nodo debajo de este en la pila


class Stack:
    """
    Pila (LIFO - Last In, First Out) implementada con lista enlazada propia.
    Complejidad temporal: push O(1) | pop O(1) | peek O(1)
    Complejidad espacial: O(n)
    """

    def __init__(self):
        self._top = None       # Nodo en la cima de la pila
        self._size = 0         # Número de elementos

    # Operaciones principales

    def push(self, item):
        """Inserta un elemento en la cima de la pila. O(1)."""
        new_node = _StackNode(item)
        new_node.next = self._top
        self._top = new_node
        self._size += 1

    def pop(self):
        """
        Extrae y retorna el elemento de la cima.
        Lanza IndexError si la pila está vacía. O(1).
        """
        if self.is_empty():
            raise IndexError("pop() sobre una pila vacía")
        data = self._top.data
        self._top = self._top.next
        self._size -= 1
        return data

    def peek(self):
        """
        Retorna el elemento de la cima sin extraerlo. O(1).
        Lanza IndexError si la pila está vacía.
        """
        if self.is_empty():
            raise IndexError("peek() sobre una pila vacía")
        return self._top.data

    def is_empty(self):
        """Retorna True si la pila no tiene elementos. O(1)."""
        return self._top is None

    def size(self):
        """Retorna el número de elementos en la pila. O(1)."""
        return self._size

    def clear(self):
        """Vacía la pila completamente. O(1)."""
        self._top = None
        self._size = 0

    # Representación

    def __len__(self):
        return self._size

    def __repr__(self):
        elements = []
        current = self._top
        while current:
            elements.append(repr(current.data))
            current = current.next
        return f"Stack(top->[{', '.join(elements)}]<-base, size={self._size})"
