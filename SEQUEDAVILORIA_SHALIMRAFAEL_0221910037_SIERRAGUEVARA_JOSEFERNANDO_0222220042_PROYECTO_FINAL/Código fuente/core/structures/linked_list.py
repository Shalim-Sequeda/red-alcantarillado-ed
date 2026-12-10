# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""
Estructura de Datos: Lista Doblemente Enlazada (DoublyLinkedList).
Implementación propia desde cero.

Usada en: Registro cronológico de snapshots de la simulación.
Permite avanzar y retroceder en el tiempo sin recalcular el estado.

Estructura de cada nodo:
   prev <- [data | next] -> [data | next] -> ... -> None
   None <- [data | prev] <- [data | prev] <- ...

"""


class _ListNode:
    """Nodo de la lista doblemente enlazada."""

    def __init__(self, data):
        self.data = data
        self.prev = None   # Nodo anterior (hacia el pasado)
        self.next = None   # Nodo siguiente (hacia el futuro)

    def __repr__(self):
        return f"ListNode({self.data!r})"


class DoublyLinkedList:
    """
    Lista Doblemente Enlazada genérica con operaciones de inserción,
    eliminación y recorrido bidireccional.

    Complejidad: append/prepend O(1) | get_at O(n) | remove O(1) si se tiene el nodo.
    """

    def __init__(self):
        self._head = None       # Primer nodo (instante más antiguo)
        self._tail = None       # Último nodo (instante más reciente)
        self._size = 0
        self._cursor = None     # Nodo actualmente apuntado (para navegación)

    # Inserción

    def append(self, data):
        """
        Agrega un nodo al FINAL de la lista (hacia el futuro).
        Retorna el nodo creado. O(1).
        """
        new_node = _ListNode(data)
        if self._tail is None:
            # Lista vacía
            self._head = new_node
            self._tail = new_node
            self._cursor = new_node
        else:
            new_node.prev = self._tail
            self._tail.next = new_node
            self._tail = new_node
        self._size += 1
        return new_node

    def prepend(self, data):
        """
        Agrega un nodo al INICIO de la lista. Retorna el nodo creado. O(1).
        """
        new_node = _ListNode(data)
        if self._head is None:
            self._head = new_node
            self._tail = new_node
            self._cursor = new_node
        else:
            new_node.next = self._head
            self._head.prev = new_node
            self._head = new_node
        self._size += 1
        return new_node

    def truncate_after_cursor(self):
        """
        Elimina todos los nodos DESPUÉS del cursor actual.
        Útil al insertar un nuevo estado desde un punto de reproducción
        hacia el pasado (evita ramas de tiempo inconsistentes).
        O(k) donde k es el número de nodos eliminados.
        """
        if self._cursor is None:
            return
        self._cursor.next = None
        self._tail = self._cursor
        # Recontamos desde head (alternativa: mantener contador incremental)
        count = 0
        node = self._head
        while node is not None:
            count += 1
            node = node.next
        self._size = count

    # Acceso y navegación temporal

    def cursor_data(self):
        """Retorna el dato del nodo en el cursor, o None si lista vacía."""
        return self._cursor.data if self._cursor else None

    def cursor_forward(self):
        """
        Mueve el cursor un paso hacia el futuro (siguiente estado).
        Retorna True si se pudo avanzar, False si ya está en el último nodo.
        """
        if self._cursor and self._cursor.next:
            self._cursor = self._cursor.next
            return True
        return False

    def cursor_backward(self):
        """
        Mueve el cursor un paso hacia el pasado (estado anterior).
        Retorna True si se pudo retroceder, False si ya está en el primer nodo.
        """
        if self._cursor and self._cursor.prev:
            self._cursor = self._cursor.prev
            return True
        return False

    def cursor_to_head(self):
        """Mueve el cursor al primer nodo (inicio de la simulación)."""
        self._cursor = self._head

    def cursor_to_tail(self):
        """Mueve el cursor al último nodo (estado más reciente)."""
        self._cursor = self._tail

    def cursor_to_index(self, index):
        """
        Mueve el cursor al nodo en la posición `index` (0-based).
        Retorna True si exitoso. O(n).
        """
        if index < 0 or index >= self._size:
            return False
        node = self._head
        for _ in range(index):
            node = node.next
        self._cursor = node
        return True

    def get_at(self, index):
        """
        Retorna el dato del nodo en la posición `index` (0-based). O(n).
        """
        if index < 0 or index >= self._size:
            raise IndexError(f"Índice {index} fuera de rango (size={self._size})")
        node = self._head
        for _ in range(index):
            node = node.next
        return node.data

    # Propiedades

    def size(self):
        """Retorna el número de nodos en la lista."""
        return self._size

    def is_empty(self):
        """Retorna True si la lista está vacía."""
        return self._head is None

    def head_data(self):
        """Retorna el dato del primer nodo, o None."""
        return self._head.data if self._head else None

    def tail_data(self):
        """Retorna el dato del último nodo, o None."""
        return self._tail.data if self._tail else None

    def clear(self):
        """Vacía la lista completa. O(1)."""
        self._head = None
        self._tail = None
        self._cursor = None
        self._size = 0

    # Iteración

    def __iter__(self):
        """Iteración de head a tail (del pasado al futuro)."""
        current = self._head
        while current:
            yield current.data
            current = current.next

    def iter_reverse(self):
        """Iteración de tail a head (del futuro al pasado)."""
        current = self._tail
        while current:
            yield current.data
            current = current.prev

    def __len__(self):
        return self._size

    def __repr__(self):
        elements = list(self)
        return f"DoublyLinkedList([{', '.join(repr(e) for e in elements)}], size={self._size})"
